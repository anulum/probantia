# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — why an event is refused
"""Hold one event against what stands on record and collect every reason to refuse it.

One small function decides each reason, and each looks at the event for itself. The order of the
reasons is the order of :data:`probantia.state.REASONS`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass

from probantia._standing import RIGHTS_STEP, Standing, moment, relation
from probantia.events import (
    STRENGTHS,
    AdmissionTerms,
    BlockerTerms,
    ChallengeTerms,
    Event,
    FreezeTerms,
    Party,
    ReportTerms,
)
from probantia.state import REASONS, Reason, Refusal
from probantia.steps import (
    ACTS,
    FIXED_ROLES,
    REPEATED_EVIDENCE,
    Act,
    Fact,
    FailureState,
    Outcome,
    Role,
    Way,
)

#: After one of these failure states a cycle has foretold nothing.
RETROSPECTIVE: frozenset[FailureState] = frozenset(
    {"opening_missing", "opened_before_registration"}
)
_RUN_STEP = 8


@dataclass(frozen=True, slots=True)
class Case:
    """One event beside the record that it is held against, and its rows in the table.

    ``ways`` are those of the event's role, and all of them when the role has none. ``foreign``
    marks a withdrawal or restoration by a party that is not the rights authority.
    """

    standing: Standing
    event: Event
    act: Act
    outcome: Outcome
    ways: tuple[Way, ...]
    foreign: bool


def look_up(standing: Standing, event: Event) -> Case:
    """Find the rows of the table for one event."""
    act = ACTS[event.act]
    ways = tuple(way for way in act.ways if way.role == event.actor.role)
    rights = standing.rights
    foreign = act.step == RIGHTS_STEP and (
        rights is None or (rights.role, rights.party) != (event.actor.role, event.actor.party)
    )
    return Case(
        standing=standing,
        event=event,
        act=act,
        outcome=next(outcome for outcome in act.outcomes if outcome.name == event.outcome),
        ways=ways or act.ways,
        foreign=foreign,
    )


def judge(case: Case) -> Refusal | None:
    """Return the refusal of an event, or ``None`` when it may follow."""
    reasons: tuple[Reason, ...] = tuple(reason for reason in REASONS if _CHECKS[reason](case))
    if not reasons:
        return None
    return Refusal(
        sequence=len(case.standing.meanings) + 1,
        act=case.event.act,
        reasons=reasons,
        missing=_missing(case),
        in_the_way=tuple(bar for bar in case.act.bars if bar in case.standing.facts),
    )


def expected_repairs(case: Case) -> tuple[int, ...]:
    """Return the places of the refusals that this act repairs; it has to name them all."""
    if case.foreign:
        return ()
    refusals = case.standing.refusals.values()
    return tuple(found.sequence for found in refusals if case.act.name in found.repaired_by)


def _other_cycle(case: Case) -> bool:
    return case.standing.cycle not in (None, case.event.cycle)


def _out_of_order(case: Case) -> bool:
    return case.event.sequence != len(case.standing.meanings) + 1


def _time_runs_back(case: Case) -> bool:
    return case.event.recorded_utc < case.standing.last_utc


def _wrong_role(case: Case) -> bool:
    return case.event.actor.role not in {way.role for way in case.act.ways}


def _wrong_authority(case: Case) -> bool:
    return case.event.actor.authority not in {way.authority for way in case.ways}


def _named_parties(case: Case) -> Iterator[tuple[Role, Party]]:
    """Yield the roles of the event and the parties that it puts into them.

    Another party in the place of the rights authority is not refused but ignored, so the actor of
    a withdrawal or restoration is not among them.
    """
    if case.act.step != RIGHTS_STEP:
        yield case.event.actor.role, case.event.actor.party
    terms = case.event.terms
    if isinstance(terms, FreezeTerms):
        yield "author", terms.author
        yield "domain_owner", terms.domain_owner
    if isinstance(terms, AdmissionTerms):
        yield terms.rights_authority.role, terms.rights_authority.party


def _role_substituted(case: Case) -> bool:
    holders = case.standing.holders
    return any(
        role in FIXED_ROLES and holders.get(role, party) != party
        for role, party in _named_parties(case)
    )


def _not_independent(case: Case) -> bool:
    party = case.event.actor.party
    holders = case.standing.holders
    apart = [holders[role].name for role in case.act.apart_from if role in holders]
    other = case.act.other_vendor_than
    same_vendor = (
        other is not None
        and other in holders
        and relation(holders[other], party) != "distinct_vendor"
    )
    return party.name in apart or same_vendor


def _agent_outside_digital_run(case: Case) -> bool:
    """Report an agent that runs a domain's system, or that has a hand in a physical run at all.

    Whoever has acted as an agent in this cycle stays one, whatever role the event claims.
    """
    place = case.standing.place()
    if case.act.step != _RUN_STEP or case.act.word is not None or place in (None, "own_compute"):
        return False
    known_agent = case.event.actor.party.name in case.standing.agents
    return case.event.actor.authority == "agent" or (known_agent and place == "physical_facility")


def _expected_frame(case: Case) -> str | None:
    """Return the digest that the event has to name; empty when it brings a frame but cites none."""
    binding = case.act.frame
    if isinstance(case.event.terms, BlockerTerms):
        binding = ACTS[case.event.terms.awaited].frame
    if binding == "new":
        return next((cited.sha256 for cited in case.event.records if cited.kind == "frame"), "")
    return {"none": None, "drafted": case.standing.frame}.get(binding, case.standing.frozen)


def _other_frame(case: Case) -> bool:
    return case.event.frame_sha256 != _expected_frame(case)


def _missing(case: Case) -> tuple[Fact, ...]:
    """Return what the act lacks: of the ways that the role has, the one that lacks least."""
    facts = case.standing.facts
    ways: list[tuple[Fact, ...]] = [
        tuple(need for need in (*way.needs, *case.outcome.needs) if need not in facts)
        for way in case.ways
    ]
    return min(ways, key=len)


def _record_missing(case: Case) -> bool:
    return bool(_missing(case))


def _already_recorded(case: Case) -> bool:
    return any(bar in case.standing.facts for bar in case.act.bars)


def _wrong_records(case: Case) -> bool:
    cited = Counter(record.kind for record in case.event.records)
    repeated = any(times > 1 and kind not in REPEATED_EVIDENCE for kind, times in cited.items())
    return repeated or set(cited) != set(case.outcome.cites)


def _record_used_before(case: Case) -> bool:
    cited = [record.sha256 for record in case.event.records]
    return len(set(cited)) != len(cited) or not case.standing.used.isdisjoint(cited)


def _needs_word(case: Case) -> bool:
    return all(way.authority == "owner" for way in case.ways)


def _owner_word_missing(case: Case) -> bool:
    return case.event.word is None and _needs_word(case)


def _owner_word_for_another_act(case: Case) -> bool:
    word = case.event.word
    if word is None:
        return False
    standing = case.standing
    subjects = {"receipt": standing.receipt, "report": standing.report}
    subject = subjects.get(case.act.word or "", _expected_frame(case))
    return not _needs_word(case) or (word.act, word.subject_sha256) != (case.act.name, subject)


def _owner_word_used_before(case: Case) -> bool:
    word = case.event.word
    if word is None:
        return False
    cited = {record.sha256 for record in case.event.records}
    return word.record_sha256 in case.standing.used | cited


def _ceiling_above_bound(case: Case) -> bool:
    """Report an admission above a comparison when the cycle can claim no more than one.

    That is so when the author kept the outcomes, and when they were not opened after the forecasts.
    """
    terms = case.event.terms
    most = STRENGTHS.index("development_comparison")
    if not isinstance(terms, AdmissionTerms) or STRENGTHS.index(terms.ceiling.strength) <= most:
        return False
    holders = case.standing.holders
    kept_by_author = (
        holders.keys() >= {"author", "custodian"}
        and relation(holders["author"], holders["custodian"]) == "same_party"
    )
    return kept_by_author or any(
        not RETROSPECTIVE.isdisjoint(meaning.failures) for meaning in case.standing.meanings
    )


def _ceiling_not_from_admission(case: Case) -> bool:
    terms = case.event.terms
    return isinstance(terms, ReportTerms) and terms.ceiling != case.standing.ceiling


def _wrong_repair_link(case: Case) -> bool:
    return case.event.repairs != expected_repairs(case)


def _window_still_open(case: Case) -> bool:
    terms = case.event.terms
    if not isinstance(terms, BlockerTerms):
        return False
    wait = case.standing.waits.get(terms.awaited)
    at = moment(case.event.recorded_utc)
    return wait is None or wait.due is None or at <= wait.due


def _blocker_off_route(case: Case) -> bool:
    """Report a stop that is not the next one, or a second first message about one wait."""
    terms = case.event.terms
    if not isinstance(terms, BlockerTerms) or terms.awaited not in case.standing.waits:
        return False
    raised = terms.awaited in case.standing.raised
    wrong_act = raised != (case.act.name == "hand_on_blocker")
    deadlock = raised and terms.to == "owner"
    wrong_outcome = deadlock != (case.outcome.name == "deadlock")
    return wrong_act or wrong_outcome or terms.to != case.standing.next_stop(terms.awaited)


def _program_not_relied_on(case: Case) -> bool:
    """Report a failed challenge of a program that is not vouched for in this cycle."""
    terms = case.event.terms
    programs = case.standing.programs.values()
    return isinstance(terms, ChallengeTerms) and terms.subject_sha256 not in programs


_CHECKS: Mapping[Reason, Callable[[Case], bool]] = {
    "other_cycle": _other_cycle,
    "out_of_order": _out_of_order,
    "time_runs_back": _time_runs_back,
    "wrong_role": _wrong_role,
    "wrong_authority": _wrong_authority,
    "role_substituted": _role_substituted,
    "not_independent": _not_independent,
    "agent_outside_digital_run": _agent_outside_digital_run,
    "other_frame": _other_frame,
    "record_missing": _record_missing,
    "already_recorded": _already_recorded,
    "wrong_records": _wrong_records,
    "record_used_before": _record_used_before,
    "owner_word_missing": _owner_word_missing,
    "owner_word_for_another_act": _owner_word_for_another_act,
    "owner_word_used_before": _owner_word_used_before,
    "ceiling_above_bound": _ceiling_above_bound,
    "ceiling_not_from_admission": _ceiling_not_from_admission,
    "wrong_repair_link": _wrong_repair_link,
    "window_still_open": _window_still_open,
    "blocker_off_route": _blocker_off_route,
    "program_not_relied_on": _program_not_relied_on,
}
