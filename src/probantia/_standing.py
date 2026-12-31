# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — what stands on record in a cycle
"""Hold what the events of a cycle have left on record, and answer what it allows.

One :class:`Standing` belongs to one reading of one history. Nothing else keeps it.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from probantia.events import Ceiling, Event, Party, RightsAuthority
from probantia.state import Meaning, OpenRefusal, Relation
from probantia.steps import (
    ACTS,
    PLACES,
    ROUTE,
    STEPS,
    Act,
    ActName,
    Fact,
    Place,
    Role,
    Stop,
    Way,
)

#: The step in which only the party that holds the rights can act.
RIGHTS_STEP = 13


@dataclass(frozen=True, slots=True)
class Wait:
    """The waiting for one act.

    ``begun`` is the place of the event with which it began. ``since`` can be older, when the
    window of the step goes on from the act before. ``told`` says that the end of the window is on
    record already.
    """

    begun: int
    since: datetime
    due: datetime | None
    told: bool = False


@dataclass(frozen=True, slots=True)
class Raised:
    """An open blocker: the event that raised it, the waiting that it is about and its stops."""

    sequence: int
    wait: int
    reached: tuple[Stop, ...]


@dataclass(frozen=True, slots=True)
class Answer:
    """What a program decided: the facts that its act leaves, and the event that states the rest."""

    facts: tuple[Fact, ...]
    event: Event


def default_windows() -> dict[int, int | None]:
    """Return the hours of every step that hold as long as a freeze declares no others."""
    return {step.number: step.window.hours for step in STEPS}


@dataclass(slots=True)
class Standing:
    """What stands on record after the events read so far.

    ``programs`` holds the acts whose program is vouched for, with the digest of the program.
    ``answers`` holds what a program decided and no peer has confirmed, whether it is in force or not.
    """

    cycle: str | None = None
    last_utc: str = ""
    facts: dict[Fact, int] = field(default_factory=dict[Fact, int])
    holders: dict[Role, Party] = field(default_factory=dict[Role, Party])
    agents: set[str] = field(default_factory=set[str])
    used: set[str] = field(default_factory=set[str])
    frame: str | None = None
    frozen: str | None = None
    windows: dict[int, int | None] = field(default_factory=default_windows)
    ceiling: Ceiling | None = None
    rights: RightsAuthority | None = None
    receipt: str | None = None
    report: str | None = None
    waits: dict[ActName, Wait] = field(default_factory=dict[ActName, Wait])
    raised: dict[ActName, Raised] = field(default_factory=dict[ActName, Raised])
    programs: dict[ActName, str] = field(default_factory=dict[ActName, str])
    answers: dict[ActName, Answer] = field(default_factory=dict[ActName, Answer])
    refusals: dict[int, OpenRefusal] = field(default_factory=dict[int, OpenRefusal])
    meanings: list[Meaning] = field(default_factory=list[Meaning])

    def place(self) -> Place | None:
        """Return where the requested execution takes place."""
        return next((place for place in PLACES if place in self.facts), None)

    def open_ways(self, act: Act) -> tuple[Way, ...]:
        """Return the ways in which the act can be taken now."""
        if any(bar in self.facts for bar in act.bars):
            return ()
        return tuple(way for way in act.ways if all(need in self.facts for need in way.needs))

    def offered(self, act: Act) -> tuple[Way, ...]:
        """Return the open ways, but none for an act that would come too early."""
        early = any(
            outcome.without is not None and outcome.without[0] not in self.facts
            for outcome in act.outcomes
        )
        return () if early else self.open_ways(act)

    def awaited(self) -> Iterator[Act]:
        """Yield the acts for which the cycle waits.

        Nobody is made to repeat what was refused for good, so an act that would repair a refusal
        is awaited only when the matter was put off.
        """
        at_rest = {name for refusal in self._final_refusals() for name in refusal.repaired_by}
        for step in STEPS:
            for act in step.acts:
                if act.awaited and act.until not in self.facts and act.name not in at_rest:
                    if self.offered(act):
                        yield act

    def _final_refusals(self) -> Iterator[OpenRefusal]:
        for refusal in self.refusals.values():
            outcomes = ACTS[refusal.act].outcomes
            if not any(found.put_off for found in outcomes if found.name == refusal.outcome):
                yield refusal

    def due(self, act: Act, since: datetime) -> datetime | None:
        """Return when the window of an act ends that began at the given time."""
        hours = self.windows[act.step] if act.hours is None else act.hours
        return None if hours is None else since + timedelta(hours=hours)

    def next_stop(self, name: ActName) -> Stop | None:
        """Return whom a blocker for an awaited act has to reach next; ``None`` after the last.

        The owner is on the route of a step that is the owner's, and there alone, and at the end
        of the route of a named peer's step.
        """
        act = ACTS[name]
        rights = self.rights
        authority = next(
            way.authority
            for way in self.open_ways(act)
            if act.step != RIGHTS_STEP or (rights is not None and way.role == rights.role)
        )
        first, last = {"owner": (3, 4), "named_peer": (0, 4)}.get(authority, (0, 3))
        raised = self.raised.get(name)
        at = first if raised is None else first + len(raised.reached)
        return ROUTE[at] if at < last else None


def moment(text: str) -> datetime:
    """Return the time that a text in whole seconds of UTC states."""
    return datetime.fromisoformat(text)


def relation(one: Party, other: Party) -> Relation:
    """Say how far one party stands from another; an unknown vendor is not another vendor."""
    if one.name == other.name:
        return "same_party"
    if one.vendor is None or other.vendor is None or one.vendor == other.vendor:
        return "distinct_party_same_vendor"
    return "distinct_vendor"
