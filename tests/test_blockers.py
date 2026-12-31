# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the messages about a window that has passed
"""Hold every message that is due to the table, and follow one along its route."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir

from cycle_documents import (
    PLACES,
    START,
    changed,
    events,
    legal,
    text,
    time_of,
    until,
)
from probantia.act_programs import ProgramError
from probantia.blockers import Message, due_message, find_messenger
from probantia.cycle import cycle_state
from probantia.events import BlockerTerms, Event
from probantia.state import CycleState
from probantia.steps import ACTS, ActName
from probantia.synthetic import synthetic_event

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run.
PROFILE = settings(database=None, deadline=None, max_examples=60)
MOVES = [(act.name, outcome.name) for act in ACTS.values() if act.step for outcome in act.outcomes]


def told(history: tuple[Event, ...], message: Message, at: datetime) -> tuple[Event, ...]:
    """Add the event that says that a message was delivered."""
    act: ActName = "hand_on_blocker" if message.told_before else "raise_blocker"
    event = synthetic_event(history, act, "recorded", at)
    return (*history, replace(event, terms=BlockerTerms(message.wait.act, message.to)))


def after(history: tuple[Event, ...], hours: int) -> datetime:
    """Return the time a number of hours after the last event."""
    return time_of(history[-1]) + timedelta(hours=hours)


@PROFILE
@given(st.data(), st.integers(1, 60))
def test_every_message_that_is_due_is_one_that_the_table_allows(
    data: st.DataObject, hours: int
) -> None:
    """Walk through drawn cycles with long silences, and deliver each message as soon as it is due."""
    history: tuple[Event, ...] = ()
    at = START
    for _ in range(data.draw(st.integers(1, 12))):
        offered = {one.act for one in legal(history).next_acts}
        act, outcome = data.draw(st.sampled_from([one for one in MOVES if one[0] in offered]))
        at += timedelta(hours=data.draw(st.integers(1, 80)))
        longer = (*history, synthetic_event(history, act, outcome, at))
        history = longer if isinstance(cycle_state(longer, text(at)), CycleState) else history
        while True:
            state = cycle_state(history, text(at))
            assert isinstance(state, CycleState)
            message = due_message(state, history, hours)
            if message is None:
                break
            assert message.wait.due is not None and message.wait.due < message.written_utc
            history = told(history, message, at)
            reached = {one.act: one.reached for one in legal(history).blockers}
            assert reached[message.wait.act] == (*message.told_before, message.to)
        # Nobody is left out: what is still open was told a short while ago, or needs a person.
        assert state.overdue == ()
        newest = {
            event.terms.awaited: time_of(event)
            for event in history
            if isinstance(event.terms, BlockerTerms)
        }
        for one in state.blockers:
            recent = at - newest[one.act] < timedelta(hours=hours)
            assert recent or one.next_stop in (None, "owner")


def test_a_silent_peer_is_told_first_and_then_two_others(
    drafted: tuple[Event, ...],
) -> None:
    """Follow the route of one act with a day between two messages, and stop before the owner."""
    history, reached = drafted, []
    end = after(drafted, 48)
    assert due_message(legal(history, text(end)), history, 24) is None
    for hour in range(1, 24 * 6):
        at = end + timedelta(hours=hour)
        while message := due_message(legal(history, text(at)), history, 24):
            history = told(history, message, at)
            reached.append((hour, message.wait.act, message.to))
    both = ("domain_review", "second_vendor_review")
    stops = ((1, "awaited_party"), (25, "group_manager"), (49, "recorder"))
    assert reached == [(hour, act, stop) for hour, stop in stops for act in both]


@pytest.fixture
def drafted() -> tuple[Event, ...]:
    """Return a cycle that waits for two reviews."""
    history: tuple[Event, ...] = ()
    begun: tuple[ActName, ...] = ("propose_hypothesis", "draft_frame")
    for hour, act in enumerate(begun):
        event = synthetic_event(history, act, "recorded", START + timedelta(hours=hour))
        history = (*history, event)
    return history


def test_the_owner_is_told_at_once_and_an_answer_ends_the_matter() -> None:
    """Send the first message about an act of the owner to the owner, and none after the act."""
    documents = until("grant_compute")
    place = PLACES["freeze_protocol"] - 1
    windows = [{"step": 7, "hours": 10}, {"step": 8, "hours": 12}]
    documents[place] = changed(documents[place], ("terms", "windows"), windows)
    *asked, granted = events(documents)
    history = tuple(asked)
    late = after(history, 11)
    message = due_message(legal(history, text(late)), history, 1)
    assert message is not None
    assert (message.wait.act, message.to, message.told_before) == ("grant_compute", "owner", ())
    history = told(history, message, late)
    later = text(late + timedelta(days=9))
    assert due_message(legal(history, later), history, 1) is None
    answer = replace(granted, sequence=len(history) + 1, recorded_utc=later)
    assert legal((*history, answer)).blockers == ()


def test_the_message_says_what_is_awaited(drafted: tuple[Event, ...]) -> None:
    """Compare a message with one written by hand."""
    at = after(drafted, 49)
    state = legal(drafted, text(at))
    message = due_message(state, drafted, 24)
    assert message is not None
    assert json.loads(message.as_bytes()) == {
        "schema_id": "probantia.blocker.v1",
        "cycle": drafted[0].cycle,
        "history_sha256": state.history_sha256,
        "written_utc": text(at),
        "act": "domain_review",
        "step": 3,
        "role": "domain_owner",
        "authority": "named_peer",
        "party": None,
        "since": text(after(drafted, 0)),
        "due": text(after(drafted, 48)),
        "to": "awaited_party",
        "told_before": [],
    }


def test_an_unknown_messenger_is_named() -> None:
    """Refuse a messenger that no package offers."""
    with pytest.raises(ProgramError) as refused:
        find_messenger("no such messenger")
    assert refused.value.code == "unknown_program"
