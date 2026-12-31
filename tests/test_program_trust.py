# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the trust in the programs of a cycle
"""Rest a cycle on programs that have shown what they notice, and on others that have not."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta

import pytest

from cycle_documents import (
    ADMITTED,
    COMPARED,
    CONFIRMED_ADMITTED,
    CONFIRMED_COMPARED,
    OPENED,
    REGISTERED,
    REPORTED,
    RUN,
    attempt,
    grow,
    legal,
    refused,
    text,
    time_of,
)
from probantia.events import (
    AdmissionTerms,
    BlockerTerms,
    Challenge,
    ChallengeTerms,
    Event,
    Party,
    Program,
    RightsAuthority,
)
from probantia.state import CycleState
from probantia.steps import PROGRAM_ACTS, PROVISIONAL, ActName, OutcomeName, Stop
from probantia.synthetic import synthetic_event, synthetic_party, synthetic_programs

JUDGED = (*REGISTERED, *RUN, *OPENED)
UNPROVEN = synthetic_programs(vouched=())
CONFIRMING: dict[ActName, ActName] = {
    "check_custody": "confirm_custody",
    "compare_replay": "confirm_comparison",
    "decide_admission": "confirm_admission",
    "decide_report": "confirm_report",
}
#: The moves up to each act that a program decides, when a peer confirms every answer before it.
BEFORE: dict[ActName, tuple[tuple[ActName, OutcomeName], ...]] = {
    "check_custody": JUDGED,
    "compare_replay": CONFIRMED_COMPARED[:-2],
    "decide_admission": CONFIRMED_COMPARED,
    "decide_report": (*CONFIRMED_ADMITTED, ("assemble_report", "recorded")),
}
RESULT: dict[ActName, OutcomeName] = {
    "check_custody": "recorded",
    "compare_replay": "reproduced",
    "decide_admission": "admitted",
    "decide_report": "admissible",
}
AFTER: dict[ActName, ActName] = {
    "check_custody": "replay_run",
    "compare_replay": "decide_admission",
    "decide_admission": "assemble_report",
    "decide_report": "decide_release",
}


def _awaited(state: CycleState) -> set[str]:
    return {act.act for act in state.next_acts if act.awaited}


def _offered(state: CycleState) -> set[str]:
    return {act.act for act in state.next_acts}


def _failed(history: tuple[Event, ...], act: ActName) -> tuple[Event, ...]:
    """Report that the made-up program of an act missed planted defects."""
    subject = next(program for program in synthetic_programs() if program.act == act)
    terms = ChallengeTerms(subject.distribution_sha256)
    return attempt(
        history, "report_failed_challenge", change=lambda event: replace(event, terms=terms)
    )


@pytest.mark.parametrize("act", PROGRAM_ACTS)
def test_an_answer_waits_for_its_confirmation(act: ActName) -> None:
    """Hold back what a program decided, let a peer put it in force, and go on only then."""
    decided = grow((), *BEFORE[act], (act, RESULT[act]), programs=UNPROVEN)
    state = legal(decided)
    assert state.vouched == ()
    assert _awaited(state) >= {CONFIRMING[act]}
    assert AFTER[act] not in _offered(state)
    assert act not in _offered(state)
    waited = next(found for found in state.next_acts if found.act == CONFIRMING[act])
    assert waited.due == text(time_of(decided[-1]) + timedelta(hours=48))
    confirmed = legal(grow(decided, (CONFIRMING[act], "confirmed")))
    assert AFTER[act] in _offered(confirmed)
    assert CONFIRMING[act] not in _offered(confirmed)


@pytest.mark.parametrize("act", PROGRAM_ACTS)
def test_a_refused_answer_is_given_again(act: ActName) -> None:
    """Fail with a state of its own when the peer refuses, and wait for the act once more."""
    decided = grow((), *BEFORE[act], (act, RESULT[act]), programs=UNPROVEN)
    turned_down = grow(decided, (CONFIRMING[act], "refused"))
    state = legal(turned_down)
    states = {
        "check_custody": "custody_not_confirmed",
        "compare_replay": "comparison_not_confirmed",
        "decide_admission": "admission_not_confirmed",
        "decide_report": "report_not_confirmed",
    }
    assert state.failures[-1].state == states[act]
    assert [found.repaired_by for found in state.refusals] == [(act,)]
    assert AFTER[act] not in _offered(state)
    again = legal(grow(turned_down, (act, RESULT[act]), (CONFIRMING[act], "confirmed")))
    assert again.refusals == ()
    assert AFTER[act] in _offered(again)


def test_a_vouched_program_needs_nobody() -> None:
    """Go through the cycle without a confirmation when every program has a challenge that held."""
    state = legal(grow((), *REPORTED))
    assert state.vouched == PROGRAM_ACTS
    assert not {event.act for event in state.meanings} & {*CONFIRMING.values()}


def _shown(change: Callable[[Challenge], Challenge]) -> tuple[Program, ...]:
    """Return the programs with challenges that are changed in one way."""
    return tuple(
        replace(program, challenge=change(program.challenge))
        for program in synthetic_programs()
        if program.challenge is not None
    )


@pytest.mark.parametrize(
    "programs",
    [
        synthetic_programs(outcome="failed"),
        synthetic_programs(outcome="undecided"),
        _shown(lambda shown: replace(shown, separate_runner=False)),
        _shown(lambda shown: replace(shown, subject_sha256="0" * 64)),
    ],
    ids=["failed", "undecided", "run by the planter", "of another program"],
)
def test_a_challenge_that_does_not_count_changes_nothing(programs: tuple[Program, ...]) -> None:
    """Follow the same states as without a challenge, event by event."""
    moves = (*CONFIRMED_ADMITTED, ("assemble_report", "recorded"), ("decide_report", "admissible"))
    counted = [grow((), *moves, programs=found) for found in (programs, UNPROVEN)]
    for length in range(1, len(moves) + 1):
        with_challenge, without = (legal(history[:length]) for history in counted)
        assert replace(with_challenge, history_sha256="") == replace(without, history_sha256="")


def test_only_the_program_of_the_act_is_vouched_for() -> None:
    """Ask for a confirmation of the one answer whose program has no challenge."""
    others = tuple(act for act in PROGRAM_ACTS if act != "compare_replay")
    history = grow((), *COMPARED, programs=synthetic_programs(others))
    state = legal(history)
    assert state.vouched == others
    assert _awaited(state) == {"confirm_comparison"}
    assert legal(grow(history, ("confirm_comparison", "confirmed"))).completed_steps[-1] == 11


def test_a_program_that_fails_before_the_admission_is_not_believed_any_more() -> None:
    """Make its answer provisional again, bar the admission, and keep what another program said."""
    compared = grow((), *COMPARED)
    failed = _failed(compared, "check_custody")
    state = legal(failed)
    assert state.vouched == PROGRAM_ACTS[1:]
    assert _awaited(state) == {"confirm_custody"}
    assert refused(attempt(failed, "decide_admission", "admitted")).in_the_way == (
        "unconfirmed_custody_check",
    )
    confirmed = legal(grow(failed, ("confirm_custody", "confirmed")))
    assert _awaited(confirmed) == {"decide_admission"}
    turned_down = legal(grow(failed, ("confirm_custody", "refused")))
    assert _offered(turned_down) == {"check_custody"}


@pytest.mark.parametrize("below", ["check_custody", "compare_replay"])
def test_an_admission_falls_with_the_answer_it_rests_on(below: ActName) -> None:
    """End a provisional admission when the check or the comparison below it is refused."""
    judged = grow((), *COMPARED, programs=synthetic_programs(PROGRAM_ACTS[:2]))
    admitted = _failed(grow(judged, ("decide_admission", "admitted")), below)
    state = legal(admitted)
    assert _awaited(state) == {CONFIRMING[below]}
    assert refused(attempt(admitted, "confirm_admission", "confirmed")).in_the_way == (
        PROVISIONAL[below],
    )
    after = legal(grow(admitted, (CONFIRMING[below], "refused")))
    assert _offered(after) == {below}
    assert after.ceiling is None


def test_what_a_peer_confirmed_stays_when_the_program_fails() -> None:
    """Take nothing back that does not rest on the program alone."""
    history = grow((), *COMPARED)
    history = grow(_failed(history, "check_custody"), ("confirm_custody", "confirmed"))
    history = _failed(history, "compare_replay")
    assert _awaited(legal(history)) == {"confirm_comparison"}
    history = grow(history, ("confirm_comparison", "confirmed"))
    history = _failed(history, "decide_admission")
    state = legal(history)
    assert _awaited(state) == {"decide_admission"}
    assert state.vouched == ("decide_report",)


@pytest.mark.parametrize("act", PROGRAM_ACTS)
def test_after_the_admission_only_the_rights_authority_answers(act: ActName) -> None:
    """Leave the record as it is, put a doubt beside it and wait for the party with the rights."""
    history = grow((), *REPORTED)
    ceiling = legal(history).ceiling
    doubted = _failed(history, act)
    state = legal(doubted)
    assert (state.ceiling, state.completed_steps[-1]) == (ceiling, 14)
    [asked] = [found for found in state.next_acts if found.act == "keep_record"]
    assert (asked.party, asked.awaited) == (synthetic_party("domain_owner"), True)
    assert asked.due == text(time_of(doubted[-1]) + timedelta(hours=48))
    kept = legal(grow(doubted, ("keep_record", "recorded")))
    assert "keep_record" not in _offered(kept) and kept.ceiling == ceiling
    withdrawn = legal(grow(doubted, ("withdraw_record", "recorded")))
    assert "keep_record" not in _offered(withdrawn) and withdrawn.ceiling is None


@pytest.mark.parametrize("answered", [True, False], ids=["kept first", "withdrawn at once"])
def test_a_restored_record_does_not_rest_on_a_program_that_failed(answered: bool) -> None:
    """Confirm what the program had decided before the record is admitted once more."""
    history = _failed(grow((), *ADMITTED), "check_custody")
    if answered:
        history = grow(history, ("keep_record", "recorded"))
    history = grow(history, ("withdraw_record", "recorded"))
    assert _offered(legal(history)) == {"restore_record"}
    restored = grow(history, ("restore_record", "restored"))
    assert _awaited(legal(restored)) == {"confirm_custody"}
    assert refused(attempt(restored, "decide_admission", "admitted")).in_the_way == (
        "unconfirmed_custody_check",
    )
    confirmed = legal(grow(restored, ("confirm_custody", "confirmed")))
    assert _awaited(confirmed) == {"decide_admission"}


def test_a_program_that_fails_while_the_record_is_withdrawn_leaves_no_doubt() -> None:
    """Wait for the restoration, and for the confirmation after it."""
    withdrawn = grow((), *ADMITTED, ("withdraw_record", "recorded"))
    failed = _failed(withdrawn, "compare_replay")
    assert _offered(legal(failed)) == {"restore_record"}
    state = legal(grow(failed, ("restore_record", "restored")))
    assert _awaited(state) == {"confirm_comparison"}


def test_a_program_that_decided_nothing_leaves_no_doubt() -> None:
    """Record that the report gate failed before there is a report, and ask nobody about it."""
    state = legal(_failed(grow((), *ADMITTED), "decide_report"))
    assert "keep_record" not in _offered(state)
    assert _awaited(state) == {"assemble_report"}
    assert state.vouched == PROGRAM_ACTS[:3]


def test_a_doubt_goes_to_the_owner_when_the_owner_holds_the_rights() -> None:
    """Send the first message about an unanswered doubt to the party that can answer it."""
    owner = Party("the-owner", None)

    def held_by_owner(event: Event) -> Event:
        assert isinstance(event.terms, AdmissionTerms)
        return replace(
            event, terms=replace(event.terms, rights_authority=RightsAuthority("owner", owner))
        )

    judged = grow((), *COMPARED)
    judged = tuple(
        replace(event, actor=replace(event.actor, party=owner))
        if event.actor.role == "owner"
        else event
        for event in judged
    )
    history = _failed(
        attempt(judged, "decide_admission", "admitted", held_by_owner), "check_custody"
    )
    now = text(time_of(history[-1]) + timedelta(hours=49))
    state = legal(history, now)
    assert state.overdue == ("keep_record", "assemble_report")
    [asked] = [found for found in state.next_acts if found.act == "keep_record"]
    assert (asked.party, asked.authority) == (owner, "owner")

    def told(stop: Stop) -> tuple[Event, ...]:
        late = time_of(history[-1]) + timedelta(hours=49)
        event = synthetic_event(history, "raise_blocker", "recorded", late)
        return (*history, replace(event, terms=BlockerTerms("keep_record", stop)))

    assert refused(told("awaited_party")).reasons == ("blocker_off_route",)
    assert [found.reached for found in legal(told("owner")).blockers] == [("owner",)]


def test_a_failed_challenge_names_a_program_that_is_relied_on() -> None:
    """Refuse one of a program that nothing vouches for, for a second time or from the beginning."""
    history = _failed(grow((), *COMPARED), "compare_replay")
    for before in (history, grow((), *JUDGED, programs=UNPROVEN)):
        answer = refused(_failed(before, "compare_replay"))
        assert answer.reasons == ("program_not_relied_on",)


def test_a_new_freeze_names_the_programs_anew() -> None:
    """Forget the programs of the freeze before it."""
    frozen = grow((), *REGISTERED, programs=UNPROVEN)
    assert legal(frozen).vouched == ()
    assert legal(grow(frozen, ("freeze_protocol", "given"))).vouched == PROGRAM_ACTS


@pytest.mark.parametrize(
    ("act", "role"),
    [
        ("check_custody", "author"),
        ("check_custody", "executor"),
        ("check_custody", "custodian"),
        ("compare_replay", "replayer"),
        ("compare_replay", "comparator"),
        ("decide_admission", "domain_owner"),
        ("decide_admission", "admission_engine"),
        ("decide_report", "report_gate"),
    ],
)
def test_nobody_confirms_an_answer_of_the_own_work(act: ActName, role: str) -> None:
    """Keep the peer apart from everybody who had a part in what is confirmed."""
    decided = grow((), *BEFORE[act], (act, RESULT[act]), programs=UNPROVEN)
    party = next(event.actor.party for event in decided if event.actor.role == role)
    party = replace(party, vendor="vendor-b")
    answer = refused(
        attempt(
            decided,
            CONFIRMING[act],
            "confirmed",
            lambda event: replace(event, actor=replace(event.actor, party=party)),
        )
    )
    assert answer.reasons == ("not_independent",)


@pytest.mark.parametrize("act", ["decide_admission", "decide_report"])
@pytest.mark.parametrize("vendor", ["vendor-a", None])
def test_an_admission_and_a_report_need_another_vendor(act: ActName, vendor: str | None) -> None:
    """Refuse a confirmation from the vendor of the author, or from one that nobody knows."""
    decided = grow((), *BEFORE[act], (act, RESULT[act]), programs=UNPROVEN)
    party = Party("another-reader", vendor)
    answer = refused(
        attempt(
            decided,
            CONFIRMING[act],
            "confirmed",
            lambda event: replace(event, actor=replace(event.actor, party=party)),
        )
    )
    assert answer.reasons == ("not_independent",)
