# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the state of a cycle
"""Follow one whole cycle, its windows, its blockers and its repairs."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from cycle_documents import (
    ACCEPTED,
    ADMITTED,
    ALLOWED,
    COMPARED,
    FRAME,
    FROZEN,
    OPENED,
    PLACES,
    REGISTERED,
    REPLAYED,
    REPORTED,
    REVIEWED,
    RUN,
    START,
    WHOLE,
    Move,
    attempt,
    changed,
    digest,
    events,
    grow,
    legal,
    party,
    refused,
    request_at,
    text,
    time_of,
    until,
)
from probantia.cycle import cycle_state
from probantia.event_json import history_sha256
from probantia.events import BlockerTerms, DeclaredWindow, Event, EventError, Party
from probantia.state import REASONS, Refusal
from probantia.steps import ActName, OutcomeName, Stop
from probantia.synthetic import synthetic_event, synthetic_freeze, synthetic_party

SECOND = timedelta(seconds=1)

#: After each event of the whole cycle: the current step and whom the cycle waits for.
FOLLOWED: list[tuple[int, list[tuple[str, str]]]] = [
    (2, [("draft_frame", "agent")]),
    (3, [("domain_review", "named_peer"), ("second_vendor_review", "named_peer")]),
    (3, [("second_vendor_review", "named_peer")]),
    (4, [("freeze_protocol", "owner")]),
    (5, [("register_forecasts", "agent"), ("request_execution", "agent")]),
    (6, [("request_execution", "agent")]),
    (6, [("decide_request", "named_peer")]),
    (7, [("request_compute", "agent")]),
    (7, [("grant_compute", "owner")]),
    (8, [("start_run", "agent")]),
    (8, [("finish_run", "agent")]),
    (9, [("open_outcomes", "agent")]),
    (10, [("give_verdict", "named_peer")]),
    (11, [("check_custody", "agent")]),
    (11, [("replay_run", "agent")]),
    (11, [("compare_replay", "machine")]),
    (12, [("decide_admission", "machine")]),
    (14, [("assemble_report", "agent")]),
    (14, [("decide_report", "machine")]),
    (14, []),
    (15, [("decide_model_update", "named_peer")]),
    (15, []),
    (16, [("publish", "owner")]),
    (16, []),
]


def test_the_whole_cycle_is_followed() -> None:
    """Know after each event in which step the cycle is and whom it waits for."""
    whole = events(list(WHOLE))
    for place, (step, waiting) in enumerate(FOLLOWED, start=1):
        state = legal(whole[:place])
        assert state.current_step == step, whole[place - 1].act
        awaited = [(act.act, act.authority) for act in state.next_acts if act.awaited]
        assert awaited == waiting, whole[place - 1].act
    state = legal(whole)
    assert state.completed_steps == (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16)
    assert (state.failures, state.bounds, state.refusals, state.blockers) == ((), (), (), ())
    assert (state.cycle, state.frame_sha256, state.frozen_sha256) == ("example-cycle", FRAME, FRAME)
    assert state.history_sha256 == history_sha256(whole)
    assert [meaning.step for meaning in state.meanings] == [
        *(1, 2, 3, 3, 4, 5, 6, 6, 7, 7, 8, 8, 9, 10, 11, 11, 11, 12, 14, 14, 15, 15, 16, 16)
    ]
    assert {meaning.effect for meaning in state.meanings} == {"taken"}


def test_a_cycle_begins_without_an_event() -> None:
    """Wait for a hypothesis from any agent when nothing has happened yet."""
    state = legal(())
    assert (state.cycle, state.current_step, state.completed_steps) == (None, 1, ())
    (first,) = state.next_acts
    assert (first.act, first.role, first.authority, first.awaited) == (
        "propose_hypothesis",
        "agent",
        "agent",
        True,
    )
    assert (first.party, first.since, first.due) == (None, None, None)
    assert all(count.events == 0 for count in state.counts)
    assert (state.evaluator_relation, state.custodian_relation) == (None, None)


def test_the_holders_of_fixed_roles_are_named() -> None:
    """Name the party that has to act next as soon as its role is fixed, and nobody else."""
    whole = events(list(WHOLE))
    named = {
        "open_outcomes": "keeper",
        "give_verdict": "domain-desk",
        "register_forecasts": "writer",
        "grant_compute": "the-owner",
        "start_run": "runner",
    }
    for act, name in named.items():
        state = legal(whole[: PLACES[act] - 1])
        (found,) = (each for each in state.next_acts if each.act == act)
        assert found.party is not None
        assert found.party.name == name
    for act in ("second_vendor_review", "replay_run", "decide_report"):
        state = legal(whole[: PLACES[act] - 1])
        assert [each.party for each in state.next_acts if each.act == act] == [None]
    rewritten = legal(grow((), *REVIEWED, ("draft_frame", "recorded")))
    parties = {each.act: each.party for each in rewritten.next_acts}
    assert parties["second_vendor_review"] is None


def test_what_may_come_beside_the_awaited_acts() -> None:
    """Offer a new version, a new freeze, a withdrawal, a proposal and a release without waiting."""
    whole = events(list(WHOLE))
    free = {
        "freeze_protocol": ["draft_frame", "freeze_protocol"],
        "start_run": ["draft_frame"],
        "finish_run": ["draft_frame", "freeze_protocol"],
        "open_outcomes": [],
        "decide_admission": ["withdraw_record"],
        "decide_report": ["withdraw_record", "propose_model_update", "decide_release"],
        "propose_model_update": ["withdraw_record"],
        "publish": ["withdraw_record", "propose_model_update", "decide_release"],
    }
    for act, offered in free.items():
        state = legal(whole[: PLACES[act]])
        assert [each.act for each in state.next_acts if not each.awaited] == offered, act
        assert all(
            each.since is None and each.due is None for each in state.next_acts if not each.awaited
        )


# The windows.

#: What has to come before an act is awaited, and the hours that it may take by default.
WINDOWS: dict[ActName, tuple[tuple[Move, ...], int | None]] = {
    "draft_frame": (REVIEWED[:1], None),
    "domain_review": (REVIEWED[:2], 48),
    "second_vendor_review": (REVIEWED[:2], 48),
    "freeze_protocol": (REVIEWED, None),
    "register_forecasts": (FROZEN, 24),
    "request_execution": (FROZEN, 48),
    "decide_request": ((*REGISTERED, ACCEPTED[0]), 48),
    "request_compute": ((*REGISTERED, *ACCEPTED), None),
    "grant_compute": ((*REGISTERED, *ALLOWED[:3]), None),
    "start_run": ((*REGISTERED, *ALLOWED), 24),
    "open_outcomes": ((*REGISTERED, *RUN), 72),
    "give_verdict": ((*REGISTERED, *RUN, OPENED[0]), 72),
    "check_custody": ((*REGISTERED, *RUN, *OPENED), 48),
    "decide_admission": (COMPARED, 0),
    "assemble_report": (ADMITTED, 24),
    "decide_model_update": ((*REPORTED, ("propose_model_update", "recorded")), 168),
    "publish": ((*REPORTED, ("decide_release", "released")), None),
}
OVERDUE = {
    "domain_review": "frame_review_overdue",
    "second_vendor_review": "frame_review_overdue",
    "register_forecasts": "registration_late",
    "decide_request": "domain_disposition_overdue",
    "open_outcomes": "opening_overdue",
    "give_verdict": "verdict_overdue",
    "assemble_report": "report_overdue",
    "decide_model_update": "decision_overdue",
}


@pytest.mark.parametrize("act", WINDOWS)
def test_each_wait_has_its_window(act: ActName) -> None:
    """End a window after its hours, not a second earlier, and name what is overdue."""
    moves, hours = WINDOWS[act]
    history = grow((), *moves)
    (found,) = (each for each in legal(history).next_acts if each.act == act)
    assert found.awaited
    if hours is None:
        assert found.due is None
        assert act not in legal(history, "2036-01-01T00:00:00Z").overdue
        return
    begin = time_of(history[-1])
    due = begin + timedelta(hours=hours)
    assert (found.since, found.due) == (text(begin), text(due))
    assert act not in legal(history, text(due)).overdue
    late = legal(history, text(due + SECOND))
    assert act in late.overdue
    states = [failure.state for failure in late.failures if failure.sequence is None]
    expected = [OVERDUE[act]] if act in OVERDUE else []
    if act in ("domain_review", "second_vendor_review"):  # which begin together
        expected *= 2
    if act == "request_execution":
        expected = ["registration_late"]
    assert states == expected
    assert late.meanings == legal(history).meanings


def test_a_freeze_declares_its_own_windows() -> None:
    """Let the freeze shorten and lengthen windows, and give one to a wait that has none."""
    declared = {5: 2, 6: 3, 7: 4, 8: 5, 9: 6, 10: 7, 11: 8, 14: 9, 15: 10, 16: 11}
    terms = replace(
        synthetic_freeze(),
        windows=tuple(DeclaredWindow(step, hours) for step, hours in declared.items()),
    )
    history = attempt(
        grow((), *REVIEWED), "freeze_protocol", "given", lambda event: replace(event, terms=terms)
    )
    moves = (
        REGISTERED[-1],
        *RUN,
        *OPENED,
        *REPLAYED,
        ("decide_admission", "admitted"),
        ("assemble_report", "recorded"),
        ("decide_report", "admissible"),
        ("propose_model_update", "recorded"),
        ("decide_model_update", "accepted"),
        ("decide_release", "released"),
    )
    seen: dict[int, int] = {}
    for move in ((), *((move,) for move in moves)):
        history = grow(history, *move)
        for found in legal(history).next_acts:
            if found.awaited and found.since and found.due and found.step not in seen:
                passed = _hours(found.since, found.due)
                seen[found.step] = passed
    assert seen == {**declared, 12: 0}


def test_a_new_freeze_keeps_no_window_of_the_old_one() -> None:
    """Return to the default hours for every step that the new freeze does not declare."""
    declared = tuple(DeclaredWindow(step, hours) for step, hours in {5: 72, 7: 3, 8: 9}.items())
    longer = replace(synthetic_freeze(), windows=declared)
    history = attempt(
        grow((), *REVIEWED), "freeze_protocol", "given", lambda event: replace(event, terms=longer)
    )
    dues: list[int] = []
    for frozen in (history, grow(history, ("freeze_protocol", "given"))):
        (found,) = (act for act in legal(frozen).next_acts if act.act == "register_forecasts")
        assert found.since and found.due
        dues.append(_hours(found.since, found.due))
    assert dues == [72, 24]
    again = grow(history, ("freeze_protocol", "given"), REGISTERED[-1], *ALLOWED[:2])
    (compute,) = (act for act in legal(again).next_acts if act.act == "request_compute")
    assert compute.due is None


def _hours(since: str, due: str) -> int:
    """Return the whole hours between two times."""
    passed = datetime.fromisoformat(due) - datetime.fromisoformat(since)
    return int(passed.total_seconds()) // 3600


def test_a_late_act_is_taken_and_stays_late() -> None:
    """Accept an act after its window, and keep the failure state with the event that showed it."""
    frozen = grow((), *FROZEN)
    at = time_of(frozen[-1]) + timedelta(hours=25)
    late = (*frozen, synthetic_event(frozen, "register_forecasts", "recorded", at))
    state = legal(late)
    assert state.meanings[-1].failures == ("registration_late",)
    assert [(found.state, found.sequence) for found in state.failures] == [("registration_late", 6)]
    assert state.bounds == ("chronology_capped",)
    again = grow(late, ("freeze_protocol", "given"), ("register_forecasts", "recorded"))
    assert legal(again).bounds == ("chronology_capped",)
    assert len(legal(again).failures) == 1
    last_second = at - timedelta(hours=1)
    in_time = synthetic_event(frozen, "register_forecasts", "recorded", last_second)
    assert legal((*frozen, in_time)).failures == ()


def test_a_passed_window_is_counted_once_by_the_next_event() -> None:
    """Tell a failure with the first event after the window, whatever that event is."""
    drafted = grow((), *REVIEWED[:2])
    at = time_of(drafted[-1]) + timedelta(hours=49)
    redrafted = (*drafted, synthetic_event(drafted, "draft_frame", "recorded", at))
    state = legal(redrafted)
    assert state.meanings[-1].failures == ("frame_review_overdue", "frame_review_overdue")
    assert (state.overdue, state.current_step) == ((), 3)
    reviewed = legal(grow(redrafted, *REVIEWED[2:]))
    assert [meaning.failures for meaning in reviewed.meanings[-2:]] == [(), ()]


def test_acts_of_one_step_share_a_window_where_the_table_says_so() -> None:
    """Run one window through the start and the end of a run, the replay and the report."""
    whole = events(list(WHOLE))
    for first, others, hours in (
        ("start_run", ("finish_run",), 12),
        ("check_custody", ("replay_run", "compare_replay"), 48),
        ("assemble_report", ("decide_report",), 24),
    ):
        begin = time_of(whole[PLACES[first] - 2])
        for act in others:
            state = legal(whole[: PLACES[act] - 1])
            (found,) = (each for each in state.next_acts if each.act == act)
            assert (found.since, found.due) == (text(begin), text(begin + timedelta(hours=hours)))


def test_a_shared_window_is_overdue_once() -> None:
    """Count a late report once, although two acts of the step come after its window."""
    admitted = grow((), *ADMITTED)
    at = time_of(admitted[-1]) + timedelta(hours=30)
    late = (*admitted, synthetic_event(admitted, "assemble_report", "recorded", at))
    state = legal(grow(late, ("decide_report", "admissible")))
    assert [failure.state for failure in state.failures] == ["report_overdue"]
    assert legal(late).overdue == ("decide_report",)
    prompt = grow(admitted, ("assemble_report", "recorded"))
    decided = (*prompt, synthetic_event(prompt, "decide_report", "admissible", at))
    assert [failure.state for failure in legal(decided).failures] == ["report_overdue"]


def test_a_new_attempt_has_a_new_window() -> None:
    """Begin a new window for the review of a new version and for the request after a deferral."""
    drafted = grow((), *REVIEWED[:2], ("domain_review", "clear"))
    again = legal(grow(drafted, ("draft_frame", "recorded")))
    assert {act.since for act in again.next_acts if act.awaited} == {again.now}
    deferred = grow((), *REGISTERED, ACCEPTED[0], ("decide_request", "deferred"))
    state = legal(deferred)
    (request,) = (act for act in state.next_acts if act.act == "request_execution")
    assert (request.awaited, request.since) == (True, deferred[-1].recorded_utc)


def test_a_repeated_step_ends_what_rested_on_it() -> None:
    """Ask both reviewers about a new version, and forget a replay with its custody check."""
    rewritten = legal(grow((), *REVIEWED, ("draft_frame", "recorded")))
    awaited = [act.act for act in rewritten.next_acts if act.awaited]
    assert awaited == ["domain_review", "second_vendor_review"]
    reviews: tuple[tuple[ActName, str], ...] = (
        ("domain_review", "second_vendor_clearance"),
        ("second_vendor_review", "domain_clearance"),
    )
    for seen, unseen in reviews:
        once = grow((), *REVIEWED, ("draft_frame", "recorded"), (seen, "clear"))
        refusal = refused(attempt(once, "freeze_protocol", "given"))
        assert (refusal.reasons, refusal.missing) == (("record_missing",), (unseen,))
    turned_down = grow((), *COMPARED, ("decide_admission", "refused"))
    differing = (*REPLAYED[:-1], ("compare_replay", "not_reproduced"))
    refusal = refused(attempt(grow(turned_down, *differing), "decide_admission", "admitted"))
    assert (refusal.reasons, refusal.missing) == (("record_missing",), ("reproduction",))


def test_an_act_on_the_frozen_version_leaves_the_draft_alone() -> None:
    """Keep the newer version while forecasts are registered for the frozen one."""
    drafted = grow((), *FROZEN, ("draft_frame", "recorded"))
    before, after = legal(drafted), legal(grow(drafted, REGISTERED[-1]))
    assert before.frame_sha256 != before.frozen_sha256
    assert (after.frame_sha256, after.frozen_sha256) == (before.frame_sha256, before.frozen_sha256)


def test_an_unrelated_event_leaves_a_window_alone() -> None:
    """Keep the window of the request while the forecasts are registered."""
    frozen = grow((), *FROZEN)
    (before,) = (act for act in legal(frozen).next_acts if act.act == "request_execution")
    (after,) = (
        act
        for act in legal(grow(frozen, REGISTERED[-1])).next_acts
        if act.act == "request_execution"
    )
    assert before == after


# The blockers.


def _message(
    history: tuple[Event, ...], act: ActName, stop: Stop, *, later: int = 0, first: bool = True
) -> tuple[Event, ...]:
    """Add a message about an overdue act to one stop of the route."""
    at = time_of(history[-1]) + timedelta(hours=later)
    name: ActName = "raise_blocker" if first else "hand_on_blocker"
    outcome: OutcomeName = "deadlock" if stop == "owner" and not first else "recorded"
    event = synthetic_event(history, name, outcome, at)
    state = legal(history)
    drafted = act in ("domain_review", "second_vendor_review", "freeze_protocol")
    frame = state.frame_sha256 if drafted else state.frozen_sha256
    return (*history, replace(event, terms=BlockerTerms(act, stop), frame_sha256=frame))


def test_a_blocker_follows_the_route_of_a_peer() -> None:
    """Reach the peer, its manager, the recorder and, with a deadlock, the owner."""
    waiting = grow((), *REGISTERED, ACCEPTED[0])
    stops: tuple[Stop, ...] = ("awaited_party", "group_manager", "recorder", "owner")
    history = waiting
    for place, stop in enumerate(stops):
        for wrong in stops:
            tried = _message(
                history, "decide_request", wrong, later=0 if place else 49, first=not place
            )
            if wrong != stop:
                assert refused(tried).reasons == ("blocker_off_route",)
        history = _message(
            history, "decide_request", stop, later=0 if place else 49, first=not place
        )
        (blocker,) = legal(history).blockers
        assert blocker.reached == stops[: place + 1]
        assert blocker.next_stop == (*stops, None)[place + 1]
        assert (blocker.act, blocker.step, blocker.sequence) == (
            "decide_request",
            6,
            len(waiting) + 1,
        )
    state = legal(history)
    assert (state.overdue, state.current_step) == ((), 6)
    assert [failure.state for failure in state.failures] == ["domain_disposition_overdue"]
    assert state.meanings[-1].effect == "told"
    answered = legal(grow(history, ("decide_request", "accepted")))
    assert (answered.blockers, len(answered.failures)) == ((), 1)


def test_the_owner_is_reached_late_only_through_a_deadlock() -> None:
    """Refuse the owner as an ordinary stop, and a deadlock at any other stop."""
    history = _message(
        grow((), *REGISTERED, ACCEPTED[0]), "decide_request", "awaited_party", later=49
    )
    deadlock = synthetic_event(history, "hand_on_blocker", "deadlock", time_of(history[-1]))
    early = replace(deadlock, terms=BlockerTerms("decide_request", "group_manager"))
    assert refused((*history, early)).reasons == ("blocker_off_route",)
    for stop in ("group_manager", "recorder"):
        history = _message(history, "decide_request", stop, first=False)
    plain = synthetic_event(history, "hand_on_blocker", "recorded", time_of(history[-1]))
    assert plain.terms == BlockerTerms("decide_request", "owner")
    assert refused((*history, plain)).reasons == ("blocker_off_route",)


@pytest.mark.parametrize("act", ["register_forecasts", "decide_admission"])
def test_a_blocker_about_an_agent_or_a_program_ends_at_the_recorder(act: ActName) -> None:
    """Never reach the owner about a step that is an agent's or a program's."""
    history = _message(grow((), *WINDOWS[act][0]), act, "awaited_party", later=25)
    for stop in ("group_manager", "recorder"):
        history = _message(history, act, stop, first=False)
    assert legal(history).blockers[0].next_stop is None
    assert refused(_message(history, act, "owner", first=False)).reasons == ("blocker_off_route",)


def test_a_blocker_about_the_owner_goes_to_the_owner_alone() -> None:
    """Send the first message about an owner's act to the owner, and no other."""
    terms = replace(synthetic_freeze(), windows=(DeclaredWindow(7, 1), DeclaredWindow(8, 24)))
    frozen = attempt(
        grow((), *REVIEWED), "freeze_protocol", "given", lambda event: replace(event, terms=terms)
    )
    asked = grow(frozen, REGISTERED[-1], *ALLOWED[:3])
    assert refused(_message(asked, "grant_compute", "awaited_party", later=2)).reasons == (
        "blocker_off_route",
    )
    told = _message(asked, "grant_compute", "owner", later=2)
    (blocker,) = legal(told).blockers
    assert (blocker.reached, blocker.next_stop) == (("owner",), None)
    assert legal(told).failures == ()
    second = refused(_message(told, "grant_compute", "owner", first=False))
    assert second.reasons == ("blocker_off_route",)


def test_no_blocker_before_the_window_has_passed() -> None:
    """Refuse a blocker at the last second, about a wait without a window and about no wait."""
    waiting = grow((), *REGISTERED, ACCEPTED[0])
    at_the_end = _message(waiting, "decide_request", "awaited_party", later=48)
    assert refused(at_the_end).reasons == ("window_still_open",)
    just_after = replace(at_the_end[-1], recorded_utc=text(time_of(at_the_end[-1]) + SECOND))
    assert legal((*waiting, just_after)).blockers[0].reached == ("awaited_party",)
    reviewed = grow((), *REVIEWED)
    owner = _message(reviewed, "freeze_protocol", "owner", later=999)
    assert refused(owner).reasons == ("window_still_open",)
    nobody = _message(reviewed, "publish", "owner", later=999)
    assert "window_still_open" in refused(nobody).reasons


def test_a_blocker_is_raised_once_and_handed_on_only_after_that() -> None:
    """Refuse a second first message, and a next message without a first one."""
    waiting = grow((), *REGISTERED, ACCEPTED[0])
    without = _message(waiting, "decide_request", "awaited_party", later=49, first=False)
    assert refused(without).reasons == ("blocker_off_route",)
    raised = _message(waiting, "decide_request", "awaited_party", later=49)
    for stop in ("awaited_party", "group_manager"):
        assert refused(_message(raised, "decide_request", stop)).reasons == ("blocker_off_route",)


def test_a_blocker_ends_with_the_wait_that_it_is_about() -> None:
    """Close the blockers of both reviews when a new version of the frame begins them anew."""
    drafted = grow((), *REVIEWED[:2])
    told = _message(drafted, "domain_review", "awaited_party", later=49)
    assert legal(told).overdue == ("second_vendor_review",)
    told = _message(told, "second_vendor_review", "awaited_party")
    assert [blocker.act for blocker in legal(told).blockers] == [
        "domain_review",
        "second_vendor_review",
    ]
    answered = legal(grow(told, ("domain_review", "clear")))
    assert [blocker.act for blocker in answered.blockers] == ["second_vendor_review"]
    redrafted = grow(told, ("draft_frame", "recorded"))
    assert legal(redrafted).blockers == ()
    early = _message(redrafted, "domain_review", "awaited_party", later=2)
    assert refused(early).reasons == ("window_still_open",)
    assert legal(_message(redrafted, "domain_review", "awaited_party", later=49)).blockers


def test_a_blocker_names_the_frame_of_its_act() -> None:
    """Bind a blocker to the version that the overdue act is about."""
    newer = grow((), *FROZEN, ("draft_frame", "recorded"))
    state = legal(newer)
    assert state.frame_sha256 != state.frozen_sha256
    acts: tuple[tuple[ActName, str | None], ...] = (
        ("domain_review", state.frozen_sha256),
        ("register_forecasts", state.frame_sha256),
    )
    for act, other in acts:
        told = _message(newer, act, "awaited_party", later=60)
        assert legal(told).blockers[0].act == act
        wrong = replace(told[-1], frame_sha256=other)
        assert refused((*newer, wrong)).reasons == ("other_frame",)


# The repairs.


def test_a_repair_names_every_refusal_that_it_answers() -> None:
    """Refuse a new version that names one of two refused reviews, none, or something else."""
    history = grow(
        (),
        *REVIEWED[:2],
        ("domain_review", "changes_requested"),
        ("second_vendor_review", "changes_requested"),
    )
    state = legal(history)
    assert [(found.sequence, found.act) for found in state.refusals] == [
        (3, "domain_review"),
        (4, "second_vendor_review"),
    ]
    assert [act.act for act in state.next_acts] == ["draft_frame"]
    assert not state.next_acts[0].awaited
    redrafted = grow(history, ("draft_frame", "recorded"))
    links: tuple[tuple[int, ...], ...] = ((), (3,), (4,), (1, 3, 4), (3, 4, 5))
    for named in links:
        tried = (*history, replace(redrafted[-1], repairs=named))
        assert refused(tried).reasons == ("wrong_repair_link",)
    repaired = legal(redrafted)
    assert (repaired.refusals, repaired.meanings[-1].repairs) == ((), (3, 4))


def test_a_refusal_stays_open_until_its_repair() -> None:
    """Keep a declined request open through a new freeze until a new request names it."""
    declined = grow((), *REGISTERED, ACCEPTED[0], ("decide_request", "declined"))
    state = legal(declined)
    assert [act.act for act in state.next_acts if act.awaited] == []
    assert state.current_step == 6
    frozen = grow(declined, ("freeze_protocol", "given"))
    assert [found.act for found in legal(frozen).refusals] == ["decide_request"]
    asked = grow(frozen, ACCEPTED[0])
    assert (legal(asked).refusals, asked[-1].repairs) == ((), (len(declined),))


def test_nobody_waits_after_a_refusal_for_good() -> None:
    """Wait for a new request after a deferral, and for nobody after the other refusals."""
    ready = grow((), *REGISTERED)
    for moves, waiting in (
        ((ACCEPTED[0], ("decide_request", "declined")), []),
        ((ACCEPTED[0], ("decide_request", "deferred")), ["request_execution"]),
        ((*ALLOWED[:3], ("grant_compute", "refused")), []),
        ((*ALLOWED, ("start_run", "recorded"), ("finish_run", "failed")), []),
        ((*ALLOWED, ("start_run", "recorded"), ("finish_run", "incomplete")), []),
    ):
        state = legal(grow(ready, *moves))
        assert [act.act for act in state.next_acts if act.awaited] == waiting


def test_a_replay_that_differs_can_only_be_refused() -> None:
    """Refuse an admission without a reproduction, then repeat the replay or the decision."""
    differing = grow((), *COMPARED[:-1], ("compare_replay", "not_reproduced"))
    state = legal(differing)
    assert state.meanings[-1].failures == ("replay_not_reproduced",)
    refusal = refused(attempt(differing, "decide_admission", "admitted"))
    assert (refusal.reasons, refusal.missing) == (("record_missing",), ("reproduction",))
    turned_down = grow(differing, ("decide_admission", "refused"))
    state = legal(turned_down)
    assert state.current_step == 12
    assert {act.act for act in state.next_acts} == {"check_custody", "decide_admission"}
    repeated = grow(turned_down, REPLAYED[0])
    assert "record_missing" in refused(attempt(repeated, "decide_admission", "refused")).reasons
    admitted = grow(repeated, *REPLAYED[1:], ("decide_admission", "admitted"))
    assert legal(admitted).refusals == ()


def test_a_release_and_a_proposal_wait_for_each_other() -> None:
    """Release nothing beside an open proposal, and propose nothing beside a release."""
    reported = grow((), *REPORTED)
    proposed = grow(reported, ("propose_model_update", "recorded"))
    refusal = refused(attempt(proposed, "decide_release", "released"))
    assert refusal.in_the_way == ("model_update_proposal",)
    released = grow(reported, ("decide_release", "released"))
    refusal = refused(attempt(released, "propose_model_update"))
    assert refusal.in_the_way == ("release",)
    published = grow(released, ("publish", "given"))
    state = legal(grow(published, ("propose_model_update", "recorded")))
    assert state.current_step == 15


# The parties.


@pytest.mark.parametrize("vendor", ["vendor-one", None])
def test_the_second_reviewer_has_a_known_other_vendor(vendor: str | None) -> None:
    """Refuse a second review by the author's vendor, and by one that is not known."""
    documents = until("second_vendor_review")
    documents[-1] = changed(documents[-1], ("actor", "party", "vendor"), vendor)
    assert refused(events(documents)).reasons == ("not_independent",)


def test_an_unknown_vendor_of_the_author_is_no_other_vendor() -> None:
    """Refuse the second review as long as nobody knows the vendor of the author."""
    documents = until("second_vendor_review")
    documents[1] = changed(documents[1], ("actor", "party", "vendor"), None)
    assert refused(events(documents)).reasons == ("not_independent",)


def test_author_domain_and_reviewer_are_three_parties() -> None:
    """Refuse a review by the author, and both reviews by one party in either order."""
    documents = until("domain_review")
    documents[-1] = changed(documents[-1], ("actor", "party"), party("writer"))
    assert refused(events(documents)).reasons == ("not_independent",)
    both = party("domain-desk", "vendor-two")
    documents = until("second_vendor_review")
    documents[-1] = changed(documents[-1], ("actor", "party"), both)
    assert refused(events(documents)).reasons == ("not_independent",)
    swapped = [
        *documents[:2],
        {**documents[3], "sequence": 3},
        {**documents[2], "sequence": 4},
    ]
    swapped[3]["recorded_utc"] = swapped[2]["recorded_utc"]
    assert refused(events(swapped)).reasons == ("not_independent",)


@pytest.mark.parametrize("name", ["writer", "domain-desk", "runner", "keeper", "scorer"])
def test_the_replayer_holds_no_other_role(name: str) -> None:
    """Refuse a replay by any party that the freeze has named."""
    documents = until("replay_run")
    documents[-1] = changed(documents[-1], ("actor", "party"), party(name, "vendor-three"))
    assert refused(events(documents)).reasons == ("not_independent",)


def test_a_role_belongs_to_one_party_from_its_first_act() -> None:
    """Refuse a second author, a second domain owner and a second owner, or another vendor."""
    drafted = grow((), *REVIEWED[:2], ("domain_review", "changes_requested"))
    for other in (
        Party("another-author", "vendor-a"),
        replace(synthetic_party("author"), vendor="vendor-c"),
    ):
        draft = attempt(drafted, "draft_frame")[-1]
        tried = (*drafted, replace(draft, actor=replace(draft.actor, party=other)))
        assert refused(tried).reasons == ("role_substituted",)
    documents = until("grant_compute")
    documents[-1] = changed(documents[-1], ("actor", "party", "name"), "another-owner")
    assert refused(events(documents)).reasons == ("role_substituted",)
    documents = until("decide_request")
    documents[-1] = changed(documents[-1], ("actor", "party", "name"), "another-domain")
    assert refused(events(documents)).reasons == ("role_substituted",)


# The answer.


@pytest.mark.parametrize(
    ("place", "value", "reason"),
    [
        (("cycle",), "another-cycle", "other_cycle"),
        (("sequence",), 1, "out_of_order"),
        (("sequence",), 3, "out_of_order"),
        (("recorded_utc",), text(START), "time_runs_back"),
        (("actor", "role"), "executor", "wrong_role"),
        (("actor", "authority"), "owner", "wrong_authority"),
        (("repairs",), [1], "wrong_repair_link"),
    ],
)
def test_one_wrong_member_gives_one_reason(
    place: tuple[str, ...], value: object, reason: str
) -> None:
    """Give exactly the reason for one wrong member of an event that is legal otherwise."""
    documents = until("draft_frame")
    documents[-1] = changed(documents[-1], place, value)
    assert refused(events(documents)).reasons == (reason,)


def test_the_cited_kinds_are_exactly_those_of_the_table() -> None:
    """Refuse a further kind and a kind twice, but take several forecasts and spend entries."""
    documents = until("finish_run")
    cited = documents[-1]["records"]
    more = {"kind": "spend_entry", "sha256": digest("another entry")}
    documents[-1] = changed(documents[-1], ("records",), [*cited, more])
    assert legal(events(documents)).current_step == 9
    for kind in ("run_manifest", "letter of praise"):
        wrong = {"kind": "hypothesis" if kind != "run_manifest" else kind, "sha256": digest(kind)}
        documents[-1] = changed(documents[-1], ("records",), [*cited, wrong])
        assert refused(events(documents)).reasons == ("wrong_records",)


def test_a_failed_run_and_a_blocker_cite_two_kinds() -> None:
    """Refuse a failed run without its spend entry and a blocker without proof of delivery."""
    started = grow((), *REGISTERED, *RUN[:-1])
    failed = attempt(started, "finish_run", "failed")
    asked = grow((), *REGISTERED, ACCEPTED[0])
    told = _message(asked, "decide_request", "awaited_party", later=49)
    for history in (failed, told):
        legal(history)
        *before, last = history
        short = replace(last, records=last.records[:1])
        assert refused([*before, short]).reasons == ("wrong_records",)


def test_no_record_is_cited_twice() -> None:
    """Refuse a digest under two kinds of one event, and one that an earlier event cited."""
    documents = until("register_forecasts")
    same = [
        {"kind": "forecast", "sha256": digest("one")},
        {"kind": "registration_anchor", "sha256": digest("one")},
    ]
    documents[-1] = changed(documents[-1], ("records",), same)
    assert refused(events(documents)).reasons == ("record_used_before",)
    documents[-1] = changed(documents[-1], ("records", 0, "sha256"), FRAME)
    assert refused(events(documents)).reasons == ("record_used_before",)


def test_a_new_version_names_the_frame_that_it_brings() -> None:
    """Refuse a draft whose digest is not that of its frame, or that cites no frame."""
    documents = until("draft_frame")
    for frame in (digest("something else"), None):
        documents[-1] = changed(documents[-1], ("frame_sha256",), frame)
        assert refused(events(documents)).reasons == ("other_frame",)
    documents = until("draft_frame")
    documents[-1] = changed(documents[-1], ("records",), [])
    documents[-1] = changed(documents[-1], ("frame_sha256",), None)
    assert refused(events(documents)).reasons == ("other_frame", "wrong_records")
    documents = until("draft_frame")
    another = {"kind": "execution_request", "sha256": digest("a request")}
    documents[-1] = changed(documents[-1], ("records",), [another, *documents[-1]["records"]])
    assert refused(events(documents)).reasons == ("wrong_records",)
    documents = until("propose_hypothesis")
    documents[-1] = changed(documents[-1], ("frame_sha256",), FRAME)
    assert refused(events(documents)).reasons == ("other_frame",)


def test_every_reason_is_given_in_the_fixed_order() -> None:
    """Collect all that is wrong with one event, in the published order."""
    documents = until("freeze_protocol")
    wrong = documents[-1]
    for place, value in (
        (("cycle",), "another-cycle"),
        (("sequence",), 9),
        (("recorded_utc",), text(START)),
        (("actor", "role"), "author"),
        (("actor", "authority"), "agent"),
        (("frame_sha256",), None),
        (("records",), []),
        (("repairs",), [1]),
        (("word",), None),
    ):
        wrong = changed(wrong, place, value)
    refusal = refused(events([*documents[:2], wrong]))
    assert refusal.reasons == (
        "other_cycle",
        "out_of_order",
        "time_runs_back",
        "wrong_role",
        "wrong_authority",
        "role_substituted",
        "other_frame",
        "record_missing",
        "wrong_records",
        "owner_word_missing",
        "wrong_repair_link",
    )
    assert list(refusal.reasons) == sorted(refusal.reasons, key=REASONS.index)
    assert refusal.missing == ("domain_clearance", "second_vendor_clearance")


def test_the_first_refused_event_is_the_answer() -> None:
    """Stop at the first event that may not follow, whatever comes after it."""
    documents = list(WHOLE)
    documents[4] = changed(documents[4], ("word",), None)
    documents[9] = changed(documents[9], ("word",), None)
    answer = cycle_state(events(documents), "2027-01-01T00:00:00Z")
    assert answer == Refusal(5, "freeze_protocol", ("owner_word_missing",), (), ())


def test_an_act_cannot_be_repeated() -> None:
    """Refuse every act of the whole cycle right after itself."""
    whole = events(list(WHOLE))
    again = {"draft_frame", "freeze_protocol"}
    for place, event in enumerate(whole, start=1):
        if event.act not in again:
            repeated = attempt(whole[:place], event.act, event.outcome)
            assert refused(repeated).reasons, event.act


def test_the_time_of_the_question_is_not_before_the_last_event() -> None:
    """Refuse a time that is none, and one before the last event of a legal history."""
    whole = events(list(WHOLE))
    for now, code in (
        ("yesterday", "invalid_value"),
        ("2026-02-30T00:00:00Z", "invalid_value"),
        (whole[-2].recorded_utc, "time_before_last_event"),
    ):
        with pytest.raises(EventError) as caught:
            cycle_state(whole, now)
        assert caught.value.code == code


def test_a_physical_place_changes_who_runs() -> None:
    """Offer the start of a run to the domain on its own system."""
    state = legal(request_at(grow((), *REGISTERED), "domain_system"))
    (start,) = (act for act in state.next_acts if act.act == "start_run")
    assert (start.role, start.authority) == ("domain_owner", "named_peer")
    assert start.party == synthetic_party("domain_owner")
