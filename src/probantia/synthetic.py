# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — made-up events for a dry cycle
"""Make up the event that would come next in a cycle.

A made-up event has the right form, the right party and the right links, so that it follows the
ones before it whenever the table allows its act at all. Its digests belong to no record. It serves
the dry cycle, tests and examples, and it proves nothing about any study.

Examples
--------
>>> from datetime import datetime, timedelta, UTC
>>> start = datetime(2026, 1, 5, 9, tzinfo=UTC)
>>> first = synthetic_event((), "propose_hypothesis", "recorded", start)
>>> first.sequence, first.actor.role, first.recorded_utc
(1, 'agent', '2026-01-05T09:00:00Z')
>>> second = synthetic_event((first,), "draft_frame", "recorded", start + timedelta(hours=1))
>>> second.frame_sha256 == second.records[0].sha256
True
"""

from __future__ import annotations

import hashlib
from collections.abc import Collection, Sequence
from datetime import datetime

from probantia.cycle import cycle_state
from probantia.events import (
    Actor,
    AdmissionTerms,
    BlockerTerms,
    Ceiling,
    Challenge,
    ChallengeOutcome,
    ChallengeTerms,
    Citation,
    DeclaredWindow,
    Event,
    EventTerms,
    ExecutionTerms,
    FreezeTerms,
    OwnerWord,
    Party,
    Program,
    ReportTerms,
    RightsAuthority,
)
from probantia.state import CycleState, NextAct, Refusal
from probantia.steps import (
    ACTS,
    PROGRAM_ACTS,
    ActName,
    Evidence,
    FrameBinding,
    OutcomeName,
    Role,
    Terms,
)

__all__ = ["synthetic_event", "synthetic_freeze", "synthetic_party", "synthetic_programs"]

_CYCLE = "synthetic-cycle"
_CEILING = Ceiling(reference="simulator", strength="development_comparison")
_RUN_HOURS = 24


def synthetic_party(role: Role) -> Party:
    """Return the made-up party that fills a role.

    Parameters
    ----------
    role : Role
        The role.

    Returns
    -------
    Party
        A party of its own for every role. The reviewer of the second vendor has another vendor
        than all others.
    """
    vendor = "vendor-b" if role == "second_vendor_reviewer" else "vendor-a"
    return Party(name=role.replace("_", "-"), vendor=vendor)


def synthetic_programs(
    vouched: Collection[ActName] = PROGRAM_ACTS, outcome: ChallengeOutcome = "held"
) -> tuple[Program, ...]:
    """Return a made-up program for each act that a program decides.

    Parameters
    ----------
    vouched : Collection[ActName]
        The acts whose program has a challenge. The others have none.
    outcome : ChallengeOutcome
        What these challenges showed. Only ``held`` vouches for a program.

    Returns
    -------
    tuple[Program, ...]
        One program for each act, all of them different.
    """
    return tuple(
        Program(
            act,
            distribution_sha256=_digest(0, act),
            challenge=Challenge(_digest(0, f"score of {act}"), _digest(0, act), outcome, True)
            if act in vouched
            else None,
        )
        for act in PROGRAM_ACTS
    )


def synthetic_freeze(
    custodian: Role = "custodian", programs: tuple[Program, ...] | None = None
) -> FreezeTerms:
    """Return what a made-up freeze fixes.

    Parameters
    ----------
    custodian : Role
        The role whose party keeps the outcomes. ``author`` makes the author the custodian.
    programs : tuple[Program, ...] | None
        The programs; those of :func:`synthetic_programs` when omitted, each with a held challenge.

    Returns
    -------
    FreezeTerms
        One software digest, the five roles, a window of 24 hours for the execution and the programs.
    """
    return FreezeTerms(
        software_sha256s=(_digest(0, "software"),),
        author=synthetic_party("author"),
        domain_owner=synthetic_party("domain_owner"),
        executor=synthetic_party("executor"),
        custodian=synthetic_party(custodian),
        evaluator=synthetic_party("evaluator"),
        windows=(DeclaredWindow(step=8, hours=_RUN_HOURS),),
        programs=synthetic_programs() if programs is None else programs,
    )


def synthetic_event(
    history: Sequence[Event], act: ActName, outcome: OutcomeName, at: datetime
) -> Event:
    """Make up one event after a history.

    Parameters
    ----------
    history : Sequence[Event]
        The events so far.
    act : ActName
        The act of the new event.
    outcome : OutcomeName
        One of the outcomes of the act.
    at : datetime
        When the event is recorded, in UTC. It must not lie before the last event.

    Returns
    -------
    Event
        The event. Where the table does not allow its act yet, it has the form of an event all the
        same, and :func:`probantia.cycle.cycle_state` refuses it.

    Raises
    ------
    ValueError
        When the history is itself refused, so that nothing can follow it, or when the act does not
        have the outcome.
    """
    now = at.strftime("%Y-%m-%dT%H:%M:%SZ")
    state = cycle_state(history, now)
    if isinstance(state, Refusal):
        raise ValueError(f"event {state.sequence} of the history is refused")
    row = next((found for found in ACTS[act].outcomes if found.name == outcome), None)
    if row is None:
        raise ValueError(f"{act} does not have the outcome {outcome}")
    place = len(history) + 1
    made_up: dict[Evidence, str] = {kind: _digest(place, kind) for kind in row.cites}
    terms = None if row.terms is None else _terms(row.terms, state)
    binding = ACTS[terms.awaited if isinstance(terms, BlockerTerms) else act].frame
    frame = _frame(binding, state, made_up)
    actor = _actor(act, state)
    return Event(
        cycle=state.cycle or _CYCLE,
        sequence=place,
        recorded_utc=now,
        act=act,
        outcome=outcome,
        actor=actor,
        frame_sha256=frame,
        records=tuple(Citation(kind, sha256) for kind, sha256 in sorted(made_up.items())),
        repairs=tuple(found.sequence for found in state.refusals if act in found.repaired_by),
        word=_word(act, history, frame) if actor.authority == "owner" else None,
        terms=terms,
    )


def _digest(place: int, name: str) -> str:
    return hashlib.sha256(f"made up: event {place}, {name}".encode()).hexdigest()


def _actor(act: ActName, state: CycleState) -> Actor:
    """Return who may take the act now, or who could when it is not possible yet."""
    way: NextAct | None = next((found for found in state.next_acts if found.act == act), None)
    if way is None:
        first = ACTS[act].ways[0]
        return Actor(synthetic_party(first.role), first.role, first.authority)
    return Actor(way.party or synthetic_party(way.role), way.role, way.authority)


def _frame(binding: FrameBinding, state: CycleState, made_up: dict[Evidence, str]) -> str | None:
    if binding == "new":
        return made_up["frame"]
    return {"none": None, "drafted": state.frame_sha256}.get(binding, state.frozen_sha256)


def _word(act: ActName, history: Sequence[Event], frame: str | None) -> OwnerWord:
    """Return a word of the owner on what the act is about."""
    place = len(history) + 1
    kinds: dict[str | None, tuple[Evidence, OutcomeName]] = {
        "receipt": ("admission_receipt", "admitted"),
        "report": ("report", "recorded"),
    }
    kind, outcome = kinds.get(ACTS[act].word, (None, None))
    cited = (
        record.sha256
        for event in reversed(history)
        if event.outcome == outcome
        for record in event.records
        if record.kind == kind
    )
    subject = next(cited, frame) or _digest(place, "subject")
    return OwnerWord(act=act, subject_sha256=subject, record_sha256=_digest(place, "word"))


def _terms(kind: Terms, state: CycleState) -> EventTerms:
    """Return what the outcome states besides."""
    match kind:
        case "freeze":
            return synthetic_freeze()
        case "execution":
            return ExecutionTerms(place="own_compute")
        case "admission":
            return AdmissionTerms(
                ceiling=_CEILING,
                rights_authority=RightsAuthority("domain_owner", synthetic_party("domain_owner")),
            )
        case "report":
            return ReportTerms(ceiling=state.ceiling or _CEILING)
        case "challenge":
            return ChallengeTerms(subject_sha256=_digest(0, next(iter(state.vouched), "nothing")))
        case _:  # a blocker
            return _next_message(state)


def _next_message(state: CycleState) -> BlockerTerms:
    """Return the first message about an act that is overdue, or the next one about a blocker."""
    if state.overdue:
        name = state.overdue[0]
        owned = any(way.act == name and way.authority == "owner" for way in state.next_acts)
        return BlockerTerms(awaited=name, to="owner" if owned else "awaited_party")
    for blocker in state.blockers:
        if blocker.next_stop is not None:
            return BlockerTerms(awaited=blocker.act, to=blocker.next_stop)
    return BlockerTerms(awaited="register_forecasts", to="awaited_party")
