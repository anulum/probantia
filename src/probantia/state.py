# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the state of a discovery cycle
"""Say where a discovery cycle stands, or why an event was refused.

These classes are what :func:`probantia.cycle.cycle_state` returns. They hold no more than follows
from the events and from the time that the caller named.

Examples
--------
>>> REASONS[0], REASONS[-1]
('other_cycle', 'program_not_relied_on')
>>> BOUNDS
('chronology_capped', 'retrospective_only', 'development_comparison_at_most')
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from probantia.events import Ceiling, Party
from probantia.steps import ActName, Authority, Fact, FailureState, OutcomeName, Role, Stop

__all__ = [
    "BOUNDS",
    "REASONS",
    "Blocker",
    "Count",
    "CycleState",
    "Failure",
    "Meaning",
    "NextAct",
    "OpenRefusal",
    "Refusal",
]

type Reason = Literal[
    "other_cycle",
    "out_of_order",
    "time_runs_back",
    "wrong_role",
    "wrong_authority",
    "role_substituted",
    "not_independent",
    "agent_outside_digital_run",
    "other_frame",
    "record_missing",
    "already_recorded",
    "wrong_records",
    "record_used_before",
    "owner_word_missing",
    "owner_word_for_another_act",
    "owner_word_used_before",
    "ceiling_above_bound",
    "ceiling_not_from_admission",
    "wrong_repair_link",
    "window_still_open",
    "blocker_off_route",
    "program_not_relied_on",
]
type Bound = Literal["chronology_capped", "retrospective_only", "development_comparison_at_most"]
type Relation = Literal["same_party", "distinct_party_same_vendor", "distinct_vendor"]
type Effect = Literal["taken", "refused", "failed", "told", "ignored"]

#: Why an event can be refused, in the order in which the reasons are given.
REASONS: tuple[Reason, ...] = (
    "other_cycle",
    "out_of_order",
    "time_runs_back",
    "wrong_role",
    "wrong_authority",
    "role_substituted",
    "not_independent",
    "agent_outside_digital_run",
    "other_frame",
    "record_missing",
    "already_recorded",
    "wrong_records",
    "record_used_before",
    "owner_word_missing",
    "owner_word_for_another_act",
    "owner_word_used_before",
    "ceiling_above_bound",
    "ceiling_not_from_admission",
    "wrong_repair_link",
    "window_still_open",
    "blocker_off_route",
    "program_not_relied_on",
)
#: What a cycle can no longer claim.
BOUNDS: tuple[Bound, ...] = (
    "chronology_capped",
    "retrospective_only",
    "development_comparison_at_most",
)


@dataclass(frozen=True, slots=True)
class Failure:
    """One failure state that the cycle has reached.

    ``sequence`` is the place of the event from which on it counts. For a window that has passed,
    this is the first event after its end, and ``None`` while there is no such event yet.
    """

    state: FailureState
    sequence: int | None


@dataclass(frozen=True, slots=True)
class Meaning:
    """What one event did to the cycle. Later events never change it.

    ``effect`` is ``ignored`` for a withdrawal or restoration by a party that has no right to it.
    Such an event stays on record and is counted, and it changes nothing else.
    """

    sequence: int
    step: int
    act: ActName
    outcome: OutcomeName
    effect: Effect
    failures: tuple[FailureState, ...]
    repairs: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class NextAct:
    """One act that may come next, and who may take it.

    Attributes
    ----------
    act : ActName
        The act.
    step : int
        Its step.
    role : Role
        The role that may take it.
    party : Party | None
        The party that holds the role, when it is fixed already.
    authority : Authority
        The authority that it needs.
    awaited : bool
        Whether the cycle waits for it. An act that is not awaited may be taken or left.
    since : str | None
        Since when the cycle waits.
    due : str | None
        When its window ends; ``None`` for a wait without a window.
    """

    act: ActName
    step: int
    role: Role
    party: Party | None
    authority: Authority
    awaited: bool
    since: str | None
    due: str | None


@dataclass(frozen=True, slots=True)
class Blocker:
    """One open blocker: the act that is overdue, whom it reached and who comes next.

    ``sequence`` is the place of the event that raised it. ``next_stop`` is ``None`` at the end of
    the route. The owner follows a named peer's step only when a deadlock is on record.
    """

    act: ActName
    step: int
    sequence: int
    reached: tuple[Stop, ...]
    next_stop: Stop | None


@dataclass(frozen=True, slots=True)
class OpenRefusal:
    """A refusal or failure that no later event has repaired, and the acts that can repair it."""

    sequence: int
    step: int
    act: ActName
    outcome: OutcomeName
    repaired_by: tuple[ActName, ...]


@dataclass(frozen=True, slots=True)
class Count:
    """How many events took one act with one outcome."""

    act: ActName
    outcome: OutcomeName
    events: int


@dataclass(frozen=True, slots=True)
class CycleState:
    """Where a cycle stands after its events, at the time that the caller named.

    Attributes
    ----------
    cycle : str | None
        The name of the cycle; ``None`` before its first event.
    now : str
        The time that the caller named.
    history_sha256 : str
        The digest of the events, which identifies this history.
    current_step : int
        The lowest step for which the cycle waits. When it waits for none, the step of the last
        event that belongs to one.
    completed_steps : tuple[int, ...]
        The steps whose results stand.
    next_acts : tuple[NextAct, ...]
        What may come next, in the order of the steps.
    overdue : tuple[ActName, ...]
        The acts whose window has passed and for which no blocker is open yet.
    blockers : tuple[Blocker, ...]
        The open blockers.
    refusals : tuple[OpenRefusal, ...]
        What was refused or failed and is not repaired.
    failures : tuple[Failure, ...]
        Every failure state that was reached, repaired or not.
    bounds : tuple[Bound, ...]
        What the cycle can no longer claim.
    vouched : tuple[ActName, ...]
        The acts whose program the freeze vouches for and that has not failed a challenge since.
        What another program decides is provisional until a named peer confirms it.
    ceiling : Ceiling | None
        The ceiling of the admission that stands; ``None`` without one.
    frame_sha256 : str | None
        The newest version of the frame.
    frozen_sha256 : str | None
        The frozen version.
    evaluator_relation : Relation | None
        How far the evaluator stands from the author; ``None`` before the freeze.
    custodian_relation : Relation | None
        How far the custodian stands from the author; ``None`` before the freeze.
    meanings : tuple[Meaning, ...]
        What each event did, in the order of the events.
    counts : tuple[Count, ...]
        The number of events for every act and outcome, those that never occurred included.
    """

    cycle: str | None
    now: str
    history_sha256: str
    current_step: int
    completed_steps: tuple[int, ...]
    next_acts: tuple[NextAct, ...]
    overdue: tuple[ActName, ...]
    blockers: tuple[Blocker, ...]
    refusals: tuple[OpenRefusal, ...]
    failures: tuple[Failure, ...]
    bounds: tuple[Bound, ...]
    vouched: tuple[ActName, ...]
    ceiling: Ceiling | None
    frame_sha256: str | None
    frozen_sha256: str | None
    evaluator_relation: Relation | None
    custodian_relation: Relation | None
    meanings: tuple[Meaning, ...]
    counts: tuple[Count, ...]


@dataclass(frozen=True, slots=True)
class Refusal:
    """The first event of a history that may not follow the ones before it.

    Attributes
    ----------
    sequence : int
        The place of the event, counted from 1.
    act : ActName
        The act that it states.
    reasons : tuple[Reason, ...]
        Every reason that applies, in the order of :data:`REASONS`.
    missing : tuple[Fact, ...]
        What the act needs and what does not stand on record.
    in_the_way : tuple[Fact, ...]
        What stands on record and may not.
    """

    sequence: int
    act: ActName
    reasons: tuple[Reason, ...]
    missing: tuple[Fact, ...]
    in_the_way: tuple[Fact, ...]
