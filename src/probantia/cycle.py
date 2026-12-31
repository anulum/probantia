# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the cycle of steps
"""Decide from recorded events where a discovery cycle stands and what may come next.

:func:`cycle_state` is a pure function. It reads no clock and no file, it starts nothing and it
remembers nothing, so the same events and the same time always give the same answer. It checks who
acted, with which authority, in which order and on which frame. It does not check who wrote an
event, and it does not look into the records: their digests are opaque to it.

The steps themselves stand in :data:`probantia.steps.STEPS`.

Examples
--------
An empty history waits for its first step.

>>> state = cycle_state((), "2026-01-05T09:00:00Z")
>>> state.current_step, [(act.act, act.authority) for act in state.next_acts]
(1, [('propose_hypothesis', 'agent')])
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from datetime import datetime

from probantia._closed_object import utc_second
from probantia._judgement import RETROSPECTIVE, judge, look_up
from probantia._recording import lapsed, overdue_states, record
from probantia._standing import RIGHTS_STEP, Standing, moment, relation
from probantia.event_json import history_sha256, read_events, write_events
from probantia.events import Event, EventError, Party
from probantia.state import (
    BOUNDS,
    Blocker,
    Bound,
    Count,
    CycleState,
    Failure,
    NextAct,
    Refusal,
    Relation,
)
from probantia.steps import (
    ACTS,
    FIXED_ROLES,
    PROGRAM_ACTS,
    STEPS,
    Act,
    FailureState,
    Role,
    Way,
)

__all__ = ["cycle_state"]

_BOUND_BY: Mapping[Bound, frozenset[FailureState]] = {
    "chronology_capped": frozenset({"registration_late"}),
    "retrospective_only": RETROSPECTIVE,
}


def cycle_state(events: Iterable[Event], now: str) -> CycleState | Refusal:
    """Return where a cycle stands after its events, or the first event that is refused.

    Parameters
    ----------
    events : Iterable[Event]
        The events of one cycle in the order in which the caller recorded them.
    now : str
        The time for which the answer holds, in whole seconds of UTC. It decides only which
        windows have passed since the last event.

    Returns
    -------
    CycleState | Refusal
        The state, or the refusal with every reason that applies to the first event that may not
        follow the ones before it.

    Raises
    ------
    EventError
        When an event made by hand has no strict JSON form, when ``now`` is no time, or with
        ``time_before_last_event`` when it lies before the last event.
    """
    at = utc_second(now, "now")
    history = read_events(write_events(events))
    standing = Standing()
    for event in history:
        case = look_up(standing, event)
        refusal = judge(case)
        if refusal is not None:
            return refusal
        record(case)
    if at < standing.last_utc:
        raise EventError("time_before_last_event", "now lies before the last event")
    return _view(standing, now, history_sha256(history))


def _view(standing: Standing, now: str, digest: str) -> CycleState:
    """Return what the record says at the given time."""
    at = moment(now)
    failures = _failures(standing, at)
    custodian = _relation_to_author(standing, "custodian")
    waiting = [act.step for act in standing.awaited()]
    return CycleState(
        cycle=standing.cycle,
        now=now,
        history_sha256=digest,
        current_step=min(waiting) if waiting else _last_step(standing),
        completed_steps=tuple(
            step.number
            for step in STEPS
            if step.done and all(fact in standing.facts for fact in step.done)
        ),
        next_acts=tuple(_next_acts(standing)),
        overdue=tuple(
            name
            for name, wait in standing.waits.items()
            if wait.due is not None and wait.due < at and name not in standing.raised
        ),
        blockers=tuple(
            Blocker(
                name, ACTS[name].step, raised.sequence, raised.reached, standing.next_stop(name)
            )
            for name, raised in standing.raised.items()
        ),
        refusals=tuple(standing.refusals.values()),
        failures=failures,
        bounds=_bounds(failures, custodian),
        vouched=tuple(name for name in PROGRAM_ACTS if name in standing.programs),
        ceiling=standing.ceiling if "admission" in standing.facts else None,
        frame_sha256=standing.frame,
        frozen_sha256=standing.frozen,
        evaluator_relation=_relation_to_author(standing, "evaluator"),
        custodian_relation=custodian,
        meanings=tuple(standing.meanings),
        counts=_counts(standing),
    )


def _last_step(standing: Standing) -> int:
    """Return the step of the last event that did something in one."""
    return next(
        meaning.step
        for meaning in reversed(standing.meanings)
        if meaning.step and meaning.effect != "ignored"
    )


def _relation_to_author(standing: Standing, role: Role) -> Relation | None:
    holder = standing.holders.get(role)
    return None if holder is None else relation(standing.holders["author"], holder)


def _failures(standing: Standing, at: datetime) -> tuple[Failure, ...]:
    """Return the failure states on record, then those of windows that ended since the last event."""
    told = tuple(
        Failure(state, meaning.sequence)
        for meaning in standing.meanings
        for state in meaning.failures
    )
    since = overdue_states(lapsed(standing, at))
    return told + tuple(Failure(state, None) for state in since)


def _bounds(failures: tuple[Failure, ...], custodian: Relation | None) -> tuple[Bound, ...]:
    """Return what the cycle can no longer claim, in the order of the published list."""
    states = {failure.state for failure in failures}
    reached = {bound for bound, causes in _BOUND_BY.items() if not causes.isdisjoint(states)}
    if custodian == "same_party":
        reached.add("development_comparison_at_most")
    return tuple(bound for bound in BOUNDS if bound in reached)


def _next_acts(standing: Standing) -> Iterator[NextAct]:
    """Yield who may take which act, in the order of the steps."""
    awaited = {act.name for act in standing.awaited()}
    for step in STEPS:
        for act in step.acts:
            wait = standing.waits.get(act.name)
            for way in standing.offered(act):
                if act.step != RIGHTS_STEP or _holds_rights(standing, way):
                    yield NextAct(
                        act=act.name,
                        step=act.step,
                        role=way.role,
                        party=_holder(standing, act, way),
                        authority=way.authority,
                        awaited=act.name in awaited,
                        since=None if wait is None else _text(wait.since),
                        due=None if wait is None or wait.due is None else _text(wait.due),
                    )


def _holds_rights(standing: Standing, way: Way) -> bool:
    return standing.rights is not None and standing.rights.role == way.role


def _holder(standing: Standing, act: Act, way: Way) -> Party | None:
    """Return the only party that may act in the role, if there is one already."""
    if act.step == RIGHTS_STEP and standing.rights is not None:
        return standing.rights.party
    return standing.holders.get(way.role) if way.role in FIXED_ROLES else None


def _text(at: datetime) -> str:
    return at.strftime("%Y-%m-%dT%H:%M:%SZ")


def _counts(standing: Standing) -> tuple[Count, ...]:
    """Count the events of every act and outcome; the numbers add up to the number of events."""
    found = Counter((meaning.act, meaning.outcome) for meaning in standing.meanings)
    return tuple(
        Count(act.name, outcome.name, found[act.name, outcome.name])
        for act in ACTS.values()
        for outcome in act.outcomes
    )
