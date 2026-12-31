# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the dry cycle
"""Go through synthetic cycles until everything that the table of steps knows has been reached.

The dry cycle asks :func:`probantia.cycle.cycle_state` about every event of every scenario and
notes what the answers contain. It is complete when each step was current, each step that can be
completed was, each outcome was recorded, each failure state, reason of refusal and bound was seen,
each refusal that can be repaired was repaired by every act that can repair it, each stop of the
route was reached and each place of execution was used.

It starts no experiment and touches no record. All events are made up.

Examples
--------
>>> result = dry_cycle()
>>> result.complete, result.missing
(True, ())
>>> partial = dry_cycle(["early opening"])
>>> partial.complete, "step 16" in partial.missing
(False, True)
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from probantia._scenarios import SCENARIOS, Move
from probantia.cycle import cycle_state
from probantia.events import BlockerTerms, Event, ExecutionTerms
from probantia.state import BOUNDS, REASONS, CycleState, Refusal
from probantia.steps import (
    ACTS,
    CHALLENGE_ACT,
    FAILURE_STATES,
    PLACES,
    PROGRAM_ACTS,
    ROUTE,
    STEPS,
    ActName,
)
from probantia.synthetic import synthetic_event

__all__ = ["DRY_SCENARIOS", "DryCycle", "dry_cycle"]

#: The names of the scenarios, in the order in which they run.
DRY_SCENARIOS: tuple[str, ...] = tuple(SCENARIOS)

_START = datetime(2026, 1, 5, 9, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class DryCycle:
    """What a dry cycle has reached.

    Attributes
    ----------
    cycles : int
        The number of synthetic cycles.
    events : int
        The number of events that were taken into a history.
    refused : int
        The number of events that were refused.
    reached : int
        How many of the expected things were reached.
    missing : tuple[str, ...]
        The expected things that were not reached, in the order of the table.
    """

    cycles: int
    events: int
    refused: int
    reached: int
    missing: tuple[str, ...]

    @property
    def complete(self) -> bool:
        """Whether nothing is missing."""
        return not self.missing


def dry_cycle(scenarios: Iterable[str] = DRY_SCENARIOS) -> DryCycle:
    """Run synthetic cycles and say what they did not reach.

    A name that is no scenario ends in a :class:`KeyError`.

    Parameters
    ----------
    scenarios : Iterable[str]
        The names of the scenarios to run, by default all.

    Returns
    -------
    DryCycle
        The numbers, and everything that no scenario reached.
    """
    seen: set[str] = set()
    cycles = events = refused = 0
    for name in scenarios:
        taken, turned_away = _run(SCENARIOS[name], seen)
        cycles += 1
        events += taken
        refused += turned_away
    expected = tuple(_expected())
    missing = tuple(item for item in expected if item not in seen)
    return DryCycle(cycles, events, refused, len(expected) - len(missing), missing)


def _run(moves: tuple[Move, ...], seen: set[str]) -> tuple[int, int]:
    """Go through one scenario, note what it reaches and count its events and refusals."""
    history: list[Event] = []
    refused = 0
    at = _START
    seen.update(_told(cycle_state(history, _text(at))))
    vouched: tuple[ActName, ...] = ()
    for move in moves:
        at += timedelta(hours=move.hours)
        event = synthetic_event(history, move.act, move.outcome, at)
        if move.change is not None:
            event = move.change(event, history)
        answer = cycle_state([*history, event], _text(at))
        seen.update(_told(answer))
        if isinstance(answer, Refusal):
            refused += 1
        else:
            history.append(event)
            seen.update(_done(answer, event))
            distrusted = {*vouched} - {*answer.vouched}
            seen.update(f"{event.act}: program of {act}" for act in distrusted)
            vouched = answer.vouched
    return len(history), refused


def _text(at: datetime) -> str:
    return at.strftime("%Y-%m-%dT%H:%M:%SZ")


def _told(answer: CycleState | Refusal) -> Iterator[str]:
    """Yield what an answer says about a cycle as a whole."""
    if isinstance(answer, Refusal):
        yield from (f"refusal {reason}" for reason in answer.reasons)
        return
    yield f"step {answer.current_step}"
    yield from (f"step {step} completed" for step in answer.completed_steps)
    yield from (f"failure {failure.state}" for failure in answer.failures)
    yield from (f"bound {bound}" for bound in answer.bounds)


def _done(state: CycleState, event: Event) -> Iterator[str]:
    """Yield what the last event of a legal history has done."""
    yield f"{event.act}: {event.outcome}"
    meaning = state.meanings[-1]
    for place in meaning.repairs:
        repaired = state.meanings[place - 1]
        yield f"{repaired.act}: {repaired.outcome} repaired by {meaning.act}"
    if isinstance(event.terms, BlockerTerms):
        yield f"blocker at {event.terms.to}"
    if isinstance(event.terms, ExecutionTerms):
        yield f"execution at {event.terms.place}"


def _expected() -> Iterator[str]:
    """Yield everything that the table knows."""
    yield from (f"step {step.number}" for step in STEPS)
    yield from (f"step {step.number} completed" for step in STEPS if step.done)
    for act in ACTS.values():
        for outcome in act.outcomes:
            yield f"{act.name}: {outcome.name}"
            for repair in outcome.repaired_by:
                yield f"{act.name}: {outcome.name} repaired by {repair}"
    yield from (f"{CHALLENGE_ACT.name}: program of {act}" for act in PROGRAM_ACTS)
    yield from (f"failure {state}" for state in FAILURE_STATES)
    yield from (f"refusal {reason}" for reason in REASONS)
    yield from (f"bound {bound}" for bound in BOUNDS)
    yield from (f"blocker at {stop}" for stop in ROUTE)
    yield from (f"execution at {place}" for place in PLACES)
