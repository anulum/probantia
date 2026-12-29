# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — what an event leaves on record
"""Enter one event that was not refused, with everything that follows from it.

The order matters. What has lapsed until the event is counted first, then the event does what its
row of the table says, and last the waiting for the next acts begins or goes on.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import datetime

from probantia._judgement import Case, expected_repairs
from probantia._standing import Raised, Standing, Wait, default_windows, moment
from probantia.events import (
    AdmissionTerms,
    BlockerTerms,
    Event,
    ExecutionTerms,
    FreezeTerms,
    ReportTerms,
)
from probantia.state import Meaning, OpenRefusal
from probantia.steps import ACTS, Act, ActName, Fact, FailureState


def lapsed(standing: Standing, at: datetime) -> tuple[ActName, ...]:
    """Return the awaited acts whose window ended before the given time and is not told yet."""
    return tuple(
        name
        for name, wait in standing.waits.items()
        if wait.due is not None and wait.due < at and not wait.told
    )


def overdue_states(names: Iterable[ActName]) -> tuple[FailureState, ...]:
    """Return the failure states of acts whose window has ended; some acts have none."""
    states: list[FailureState] = []
    for name in names:
        state = ACTS[name].overdue
        if state is not None:
            states.append(state)
    return tuple(states)


def record(case: Case) -> None:
    """Enter one event into the standing of its case."""
    standing, event = case.standing, case.event
    place = len(standing.meanings) + 1
    overdue = _tell_lapsed(standing, moment(event.recorded_utc))
    repairs = expected_repairs(case)
    standing.meanings.append(
        Meaning(
            sequence=place,
            step=case.act.step,
            act=event.act,
            outcome=event.outcome,
            effect="ignored" if case.foreign else case.outcome.effect,
            failures=overdue + _own_failures(case),
            repairs=repairs,
        )
    )
    standing.cycle = event.cycle
    standing.last_utc = event.recorded_utc
    standing.used.update(cited.sha256 for cited in event.records)
    if event.word is not None:
        standing.used.add(event.word.record_sha256)
    if not case.foreign:
        _take_effect(case, place, repairs)


def _tell_lapsed(standing: Standing, at: datetime) -> tuple[FailureState, ...]:
    """Mark the windows that have ended and return their failure states."""
    names = lapsed(standing, at)
    for name in names:
        standing.waits[name] = replace(standing.waits[name], told=True)
    return overdue_states(names)


def _own_failures(case: Case) -> tuple[FailureState, ...]:
    """Return the failure states that the event itself is."""
    if case.foreign:
        return ("foreign_authority_ignored",)
    outcome = case.outcome
    states: list[FailureState] = [] if outcome.failure is None else [outcome.failure]
    if outcome.without is not None and outcome.without[0] not in case.standing.facts:
        states.append(outcome.without[1])
    return tuple(states)


def _take_effect(case: Case, place: int, repairs: tuple[int, ...]) -> None:
    standing, event, outcome = case.standing, case.event, case.outcome
    for ended in outcome.ends:
        standing.facts.pop(ended, None)
    standing.facts.update(dict.fromkeys(outcome.leaves, place))
    standing.holders[event.actor.role] = event.actor.party
    if event.actor.authority == "agent":
        standing.agents.add(event.actor.party.name)
    _fix_terms(standing, event, place)
    if case.act.frame == "new":
        standing.frame = event.frame_sha256
    for repaired in repairs:
        del standing.refusals[repaired]
    if outcome.repaired_by:
        standing.refusals[place] = OpenRefusal(
            sequence=place,
            step=case.act.step,
            act=event.act,
            outcome=event.outcome,
            repaired_by=outcome.repaired_by,
        )
    _renew_waits(standing, case.act, place, moment(event.recorded_utc))


def _fix_terms(standing: Standing, event: Event, place: int) -> None:
    """Enter what the event states besides its outcome."""
    match event.terms:
        case FreezeTerms() as terms:
            standing.frozen = event.frame_sha256
            standing.holders.update(
                {
                    "executor": terms.executor,
                    "custodian": terms.custodian,
                    "evaluator": terms.evaluator,
                }
            )
            standing.windows = default_windows()  # nothing holds on from an earlier freeze
            standing.windows.update({window.step: window.hours for window in terms.windows})
        case ExecutionTerms() as terms:
            standing.facts[terms.place] = place
        case AdmissionTerms() as terms:
            standing.ceiling = terms.ceiling
            standing.rights = terms.rights_authority
            standing.receipt = event.records[0].sha256
        case ReportTerms():
            standing.report = event.records[0].sha256
        case BlockerTerms() as terms:
            _reach(standing, terms, place)
        case _:  # an outcome that states nothing besides
            pass


def _reach(standing: Standing, terms: BlockerTerms, place: int) -> None:
    """Enter whom a blocker has reached."""
    begun = standing.waits[terms.awaited].begun
    before = standing.raised.get(terms.awaited, Raised(place, begun, ()))
    standing.raised[terms.awaited] = replace(before, reached=(*before.reached, terms.to))


def _renew_waits(standing: Standing, taken: Act, place: int, at: datetime) -> None:
    """Begin, keep or end the waiting for each act, and close the blockers of ended waits."""
    before = standing.waits
    standing.waits = {
        act.name: _wait(standing, act, taken, before, place, at) for act in standing.awaited()
    }
    standing.raised = {
        name: raised
        for name, raised in standing.raised.items()
        if name in standing.waits and standing.waits[name].begun == raised.wait
    }


def _wait(
    standing: Standing,
    act: Act,
    taken: Act,
    before: Mapping[ActName, Wait],
    place: int,
    at: datetime,
) -> Wait:
    """Return the waiting for one act after an event.

    It goes on as it was when the event left nothing anew that the act needs. Within a step whose
    window covers several acts, the next one takes over the window. Otherwise a new one begins.
    """
    needs: set[Fact] = {need for way in standing.open_ways(act) for need in way.needs}
    if act.name in before and all(standing.facts[need] != place for need in needs):
        return before[act.name]
    if taken.clock_runs_on and taken.step == act.step and taken.name in before:
        return replace(before[taken.name], begun=place)
    return Wait(begun=place, since=at, due=standing.due(act.step, at))
