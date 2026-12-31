# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — who acts without a person
"""Read who may act in a cycle without a person: programs, the order of the run and a messenger.

A roster belongs to one cycle and one machine. It is written by hand, and any layout of its JSON
is taken. It can name a program only for an act that the table leaves to an agent or a program. The
owner's word, the answer of a named peer and every confirmation stay with those who have to give
them.

Examples
--------
>>> parse_roster(b"{}")
Traceback (most recent call last):
...
probantia.events.EventError: missing_field: roster lacks schema_id
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from probantia._closed_object import Members, array, matching
from probantia._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia.event_json import OPAQUE_NAME, read_party
from probantia.events import EventError, Party
from probantia.steps import ACTS, ActName, Authority, Role

__all__ = ["Messenger", "OrderedRun", "Performer", "Roster", "covered_acts", "parse_roster"]

#: The name of the form of a roster.
ROSTER_SCHEMA_ID = "probantia.cycle_roster.v1"
#: The most bytes that a roster may have.
MAX_ROSTER_BYTES = 1024 * 1024
#: The most seconds that a program may have for one act: a day.
MAX_ACT_SECONDS = 86_400
#: The most hours between two messages about one act: a year.
MAX_WAIT_HOURS = 8_784
_UNATTENDED: tuple[Authority, ...] = ("agent", "machine")
#: The acts of the launcher, which starts the program of a run and closes it.
RUN_ACTS: tuple[ActName, ...] = ("start_run", "finish_run")
#: The acts of the stall rule belong to the messenger of a roster.
_WITHOUT_A_STEP = tuple(name for name, act in ACTS.items() if act.step == 0)


def covered_acts() -> dict[ActName, tuple[Role, Authority]]:
    """Return each act for which a roster can name a program, with the role in which it acts.

    Returns
    -------
    dict[ActName, tuple[Role, Authority]]
        The acts in the order of the steps, without the two of the launcher.
    """
    return {
        name: (way.role, way.authority)
        for name, act in ACTS.items()
        for way in act.ways
        if way.authority in _UNATTENDED and name not in (*RUN_ACTS, *_WITHOUT_A_STEP)
    }


@dataclass(frozen=True, slots=True)
class Performer:
    """Who takes one act: the program by its name, the party for which it acts, and its time."""

    act: ActName
    program: str
    party: Party
    seconds: int


@dataclass(frozen=True, slots=True)
class OrderedRun:
    """What the launcher needs: the path of the order, and the party for which it acts."""

    order: Path
    executor: Party


@dataclass(frozen=True, slots=True)
class Messenger:
    """Who tells a party that its window has passed.

    ``hours`` is how long the cycle waits after one message before it tells the next stop.
    """

    program: str
    party: Party
    seconds: int
    hours: int


@dataclass(frozen=True, slots=True)
class Roster:
    """Everybody who acts in a cycle without a person.

    ``run`` is None when nobody starts one, and ``messenger`` when nobody is to be told anything.
    """

    performers: tuple[Performer, ...]
    run: OrderedRun | None
    messenger: Messenger | None

    def performer(self, act: ActName) -> Performer | None:
        """Return who takes an act, or None."""
        return next((one for one in self.performers if one.act == act), None)

    def covers(self, act: ActName) -> bool:
        """Say whether an act can be taken without a person."""
        return self.run is not None if act in RUN_ACTS else self.performer(act) is not None


def _performer(value: JsonValue, where: str) -> Performer:
    entry = Members(value, where)
    performer = Performer(
        act=entry.choice("act", tuple(covered_acts())),
        program=entry.part("program", lambda name, at: matching(name, at, OPAQUE_NAME)),
        party=entry.part("party", read_party),
        seconds=entry.number("seconds", 1, MAX_ACT_SECONDS),
    )
    entry.close()
    return performer


def _run(value: JsonValue, where: str) -> OrderedRun:
    entry = Members(value, where)
    run = OrderedRun(entry.part("order", _path), entry.part("executor", read_party))
    entry.close()
    return run


def _messenger(value: JsonValue, where: str) -> Messenger:
    entry = Members(value, where)
    messenger = Messenger(
        program=entry.part("program", lambda name, at: matching(name, at, OPAQUE_NAME)),
        party=entry.part("party", read_party),
        seconds=entry.number("seconds", 1, MAX_ACT_SECONDS),
        hours=entry.number("hours", 1, MAX_WAIT_HOURS),
    )
    entry.close()
    return messenger


def _path(value: JsonValue, where: str) -> Path:
    if not isinstance(value, str) or not value.startswith("/") or "\0" in value:
        raise EventError("invalid_value", f"{where} is no absolute path")
    return Path(value)


def parse_roster(data: bytes) -> Roster:
    """Read a roster.

    Parameters
    ----------
    data : bytes
        One JSON object with at most 1 MiB.

    Returns
    -------
    Roster
        The programs in the order of the document, the order of the run and the messenger.

    Raises
    ------
    EventError
        When the document has not the strict form, ``wrong_schema`` when it is another one, and
        ``duplicate_member`` when it names two programs for one act.
    """
    try:
        value = parse_strict(data, max_bytes=MAX_ROSTER_BYTES)
    except StrictJsonError as error:
        raise EventError(error.code, error.detail) from None
    entry = Members(value, "roster")
    if entry.part("schema_id", lambda member, _: member) != ROSTER_SCHEMA_ID:
        raise EventError("wrong_schema", f"roster.schema_id is not {ROSTER_SCHEMA_ID}")
    listed = entry.part("programs", array)
    performers = tuple(_performer(one, f"roster.programs[{at}]") for at, one in enumerate(listed))
    run = entry.maybe("run", _run)
    messenger = entry.maybe("messenger", _messenger)
    entry.close()
    if len({one.act for one in performers}) != len(performers):
        raise EventError("duplicate_member", "roster.programs names an act twice")
    return Roster(performers, run, messenger)
