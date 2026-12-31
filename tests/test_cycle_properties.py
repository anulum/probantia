# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — properties of the cycle over generated histories
"""Hold the function to properties over random sequences of legal and illegal events.

The rules are checked again here from the list of events alone. The checks know nothing of the
table, so an error in the table or in the function shows as a history that the function accepts and
a check rejects.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    rule,
    run_state_machine_as_test,
)

from cycle_documents import (
    ADMITTED,
    ALLOWED,
    COMPARED,
    CONFIRMED_ADMITTED,
    CONFIRMED_COMPARED,
    FROZEN,
    OPENED,
    REGISTERED,
    REPORTED,
    REVIEWED,
    RUN,
    START,
    Move,
    grow,
    text,
)
from probantia.cycle import cycle_state
from probantia.event_json import history_sha256, read_events, write_events
from probantia.events import (
    AdmissionTerms,
    ChallengeTerms,
    Event,
    ExecutionTerms,
    FreezeTerms,
    ReportTerms,
)
from probantia.state import REASONS, CycleState, Refusal
from probantia.steps import ACTS, PLACES, PROGRAM_ACTS, ActName
from probantia.synthetic import synthetic_event, synthetic_party, synthetic_programs

set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run. The
#: time only stops an example that hangs; Hypothesis derives from it how long inputs may take too.
PROFILE = settings(database=None, deadline=timedelta(minutes=2), max_examples=40)


@cache
def _grown(start: tuple[tuple[Move, ...], tuple[ActName, ...]]) -> tuple[Event, ...]:
    """Grow a starting history when it is first drawn, once for all examples."""
    moves, vouched = start
    return grow((), *moves, programs=synthetic_programs(vouched))


#: Histories from which a random walk can start, so that it also reaches the late steps. They grow
#: when an example is drawn, so that a fault of the package fails a test and not its collection.
STARTS: st.SearchStrategy[tuple[Event, ...]] = st.sampled_from(
    (
        ((), PROGRAM_ACTS),
        (REVIEWED, PROGRAM_ACTS),
        (FROZEN, PROGRAM_ACTS),
        (REGISTERED, PROGRAM_ACTS),
        ((*REGISTERED, *ALLOWED), PROGRAM_ACTS),
        ((*REGISTERED, *RUN), PROGRAM_ACTS),
        (COMPARED, PROGRAM_ACTS),
        (ADMITTED, PROGRAM_ACTS),
        (REPORTED, PROGRAM_ACTS),
        ((*REGISTERED, *RUN, *OPENED), ()),
        ((*REGISTERED, *RUN, *OPENED), ("compare_replay", "decide_report")),
        (CONFIRMED_COMPARED, ()),
        (CONFIRMED_ADMITTED, ()),
    )
).map(_grown)
MOVES: tuple[Move, ...] = tuple(
    (act.name, outcome.name) for act in ACTS.values() for outcome in act.outcomes
)
#: What a careless or dishonest caller could write into an event.
TAMPERED: Mapping[str, Callable[[Event], Event]] = {
    "cycle": lambda event: replace(event, cycle="another-cycle"),
    "sequence": lambda event: replace(event, sequence=event.sequence + 1),
    "time": lambda event: replace(event, recorded_utc="2026-01-01T00:00:00Z"),
    "role": lambda event: replace(event, actor=replace(event.actor, role="producer")),
    "authority": lambda event: replace(
        event,
        actor=replace(
            event.actor, authority="agent" if event.actor.authority != "agent" else "owner"
        ),
    ),
    "party": lambda event: replace(
        event, actor=replace(event.actor, party=synthetic_party("author"))
    ),
    "frame": lambda event: replace(event, frame_sha256=None if event.frame_sha256 else "0" * 64),
    "records": lambda event: replace(event, records=event.records[1:]),
    "repairs": lambda event: replace(event, repairs=(*event.repairs, 10_000)),
    "word": lambda event: replace(event, word=None),
}


def _answer(history: tuple[Event, ...]) -> CycleState | Refusal:
    return cycle_state(history, history[-1].recorded_utc if history else text(START))


def _at_places(event: Event, place: int) -> Event:
    """Ask for an execution at one of the places; leave every other event as it is."""
    if isinstance(event.terms, ExecutionTerms):
        return replace(event, terms=ExecutionTerms(PLACES[place]))
    return event


# The rules once more, from the events alone.


def _after_last(history: tuple[Event, ...], *acts: ActName) -> tuple[Event, ...]:
    """Return the events after the last one with one of the acts that was given or accepted."""
    for place in range(len(history), 0, -1):
        event = history[place - 1]
        if event.act in acts and event.outcome in ("given", "accepted", "admitted", "recorded"):
            return history[place:]
    return history


def _has(history: tuple[Event, ...], act: ActName, *outcomes: str) -> bool:
    return any(event.act == act and event.outcome in outcomes for event in history)


def _broken_rules(history: tuple[Event, ...], state: CycleState) -> list[str]:
    """Name every rule that a history breaks although it was accepted."""
    effective = tuple(
        event
        for event, meaning in zip(history, state.meanings, strict=True)
        if meaning.effect != "ignored"
    )
    words = [event.word.record_sha256 for event in history if event.word]
    judged = [("a word of the owner was used twice", len(set(words)) != len(words))]
    for place, event in enumerate(effective):
        before = effective[:place]
        by_owner = event.actor.authority == "owner"
        judged.append(("a word exactly for the owner", by_owner != (event.word is not None)))
        if event.act == "start_run":
            judged += _judged_start(event, before)
        if event.act == "open_outcomes":
            frozen = [found.terms for found in before if isinstance(found.terms, FreezeTerms)]
            keepers = {terms.custodian for terms in frozen[-1:]}
            judged.append(("opened by another party", keepers != {event.actor.party}))
        if isinstance(event.terms, ReportTerms):
            admitted = [found.terms for found in before if isinstance(found.terms, AdmissionTerms)]
            stated = {terms.ceiling for terms in admitted[-1:]}
            judged.append(("a ceiling of no admission", stated != {event.terms.ceiling}))
        withdrawn = _has(_after_last(before, "decide_admission"), "withdraw_record", "recorded")
        late = event.act in ("assemble_report", "decide_release", "publish")
        judged.append(("a step after a withdrawal without an admission", withdrawn and late))
        relied_on = RESTS_ON.get(event.act, ())
        judged.append(
            (
                "an answer that nobody vouches for",
                not all(_stands(before, act, event.act in BELOW_ADMISSION) for act in relied_on),
            )
        )
    return [rule for rule, broken in judged if broken]


#: Acts below an admission; a program that fails after it leaves a doubt and stops none of them.
BELOW_ADMISSION: tuple[ActName, ...] = (
    "assemble_report",
    "propose_model_update",
    "decide_release",
)
#: The answers of programs on which an act rests, and the act that confirms each of them.
RESTS_ON: Mapping[ActName, tuple[ActName, ...]] = {
    "replay_run": ("check_custody",),
    "decide_admission": ("check_custody", "compare_replay"),
    "confirm_admission": ("check_custody", "compare_replay"),
    "assemble_report": ("decide_admission",),
    "propose_model_update": ("decide_report",),
    "decide_release": ("decide_report",),
}
CONFIRMING: Mapping[ActName, ActName] = {
    "check_custody": "confirm_custody",
    "compare_replay": "confirm_comparison",
    "decide_admission": "confirm_admission",
    "decide_report": "confirm_report",
}


def _stands(history: tuple[Event, ...], act: ActName, admitted: bool) -> bool:
    """Say from the events alone whether the last answer of a program counts.

    It counts when a peer confirmed it. It also counts when the freeze vouched for the program and
    the program failed no challenge since. For an act below an admission it counts too when a record
    was admitted at the time of each such failure.
    """
    taken = max(
        at for at, event in enumerate(history) if event.act == act and event.outcome != "refused"
    )
    if _has(history[taken:], CONFIRMING[act], "confirmed"):
        return True
    frozen, terms = [
        (at, event.terms)
        for at, event in enumerate(history[:taken])
        if isinstance(event.terms, FreezeTerms)
    ][-1]
    [program] = [found for found in terms.programs if found.act == act]
    shown = program.challenge
    subject = program.distribution_sha256
    failed = [
        at
        for at, event in enumerate(history)
        if at > frozen and event.terms == ChallengeTerms(subject)
    ]
    counts = shown is not None and (shown.outcome, shown.separate_runner) == ("held", True)
    return (
        counts
        and all(at > taken for at in failed)
        and (not failed or (admitted and all(_admitted(history[:at]) for at in failed)))
    )


def _admitted(history: tuple[Event, ...]) -> bool:
    """Say whether a record was admitted in force and not withdrawn since."""
    since = _after_last(history, "decide_admission")
    admitted = _has(history, "decide_admission", "admitted")
    withdrawn = _has(since, "withdraw_record", "recorded")
    return admitted and not withdrawn and _stands(history, "decide_admission", True)


def _judged_start(event: Event, before: tuple[Event, ...]) -> list[tuple[str, bool]]:
    """Judge the start of a run by each rule."""
    frozen = [found for found in before if isinstance(found.terms, FreezeTerms)][-1:]
    since = _after_last(before, "freeze_protocol")
    requested = _after_last(since, "request_execution")
    place = [found.terms for found in since if isinstance(found.terms, ExecutionTerms)][-1].place
    own = place == "own_compute"
    computed = _has(requested, "grant_compute", "given")
    approved = _has(requested, "approve_physical_part", "given")
    frames = {found.frame_sha256 for found in (*frozen, event, *requested) if found.act in _BOUND}
    return [
        ("a run without a freeze", not _has(before, "freeze_protocol", "given")),
        ("a run without an acceptance", not _has(requested, "decide_request", "accepted")),
        (
            "a second run on one acceptance",
            _has(requested, "finish_run", "complete", "failed", "incomplete"),
        ),
        ("a run on the own compute without a word", own and not computed),
        ("an agent outside the own compute", not own and event.actor.authority == "agent"),
        ("a physical run without a word", place == "physical_facility" and not approved),
        ("a run on another frame", len(frames) != 1),
    ]


_BOUND = ("freeze_protocol", "decide_request", "grant_compute", "start_run")


def _early(history: tuple[Event, ...]) -> bool:
    """Say whether the outcomes were opened without forecasts of the last freeze."""
    for place, event in enumerate(history):
        if (event.act, event.outcome) == ("open_outcomes", "opened"):
            since = _after_last(history[:place], "freeze_protocol")
            return not _has(since, "register_forecasts", "recorded")
    return False


def _check(history: tuple[Event, ...], state: CycleState) -> None:
    """Hold an accepted history to the rules and to what its state says of them."""
    assert _broken_rules(history, state) == []
    states = [failure.state for failure in state.failures]
    assert _early(history) == ("opened_before_registration" in states)
    assert sum(count.events for count in state.counts) == len(history) == len(state.meanings)
    assert state.current_step in range(1, 17)
    waiting = [act.step for act in state.next_acts if act.awaited]
    assert not waiting or state.current_step == min(waiting)
    answered = {place for meaning in state.meanings for place in meaning.repairs}
    assert answered.isdisjoint(found.sequence for found in state.refusals)


def _walk(draw: st.DrawFn, history: tuple[Event, ...], steps: int) -> tuple[Event, ...]:
    """Go on from a history with acts that the state offers."""
    at = datetime.fromisoformat(history[-1].recorded_utc) if history else START
    for _ in range(steps):
        at += timedelta(hours=draw(st.sampled_from((0, 1, 30, 200))))
        state = cycle_state(history, text(at))
        assert isinstance(state, CycleState)
        offered = {act.act for act in state.next_acts}
        if state.overdue:
            offered.add("raise_blocker")
        if state.vouched:
            offered.add("report_failed_challenge")
        act = draw(st.sampled_from(sorted(offered)))
        possible = dict(_results(act, history, at))
        event = possible[draw(st.sampled_from(sorted(possible)))]
        history = (*history, _at_places(event, draw(st.integers(0, 2))))
    return history


def _results(act: ActName, history: tuple[Event, ...], at: datetime) -> list[tuple[str, Event]]:
    """Return the outcomes of an offered act that need nothing more, each as an event."""
    return [
        (outcome.name, synthetic_event(history, act, outcome.name, at))
        for outcome in ACTS[act].outcomes
        if act != "decide_admission" or outcome.name == "refused" or _reproduced(history)
    ]


def _reproduced(history: tuple[Event, ...]) -> bool:
    compared = [event.outcome for event in history if event.act == "compare_replay"]
    return compared[-1:] == ["reproduced"]


@st.composite
def walks(draw: st.DrawFn) -> tuple[Event, ...]:
    """Draw a history that follows the offers of the function."""
    return _walk(draw, draw(STARTS), draw(st.integers(1, 6)))


@PROFILE
@given(walks())
def test_what_the_state_offers_is_legal(history: tuple[Event, ...]) -> None:
    """Accept every act that the state offered, with each outcome, and keep the rules."""
    state = _answer(history)
    assert isinstance(state, CycleState), state
    _check(history, state)


@PROFILE
@given(walks(), st.data())
def test_a_further_event_changes_no_earlier_meaning(
    history: tuple[Event, ...], data: st.DataObject
) -> None:
    """Find the meanings of a shorter history unchanged at the beginning of the longer one."""
    cut = data.draw(st.integers(0, len(history)))
    whole, part = _answer(history), _answer(history[:cut])
    assert isinstance(whole, CycleState)
    assert isinstance(part, CycleState)
    assert whole.meanings[:cut] == part.meanings
    told = tuple(failure for failure in part.failures if failure.sequence is not None)
    assert whole.failures[: len(told)] == told
    assert set(part.bounds) - {"development_comparison_at_most"} <= set(whole.bounds)
    frozen_anew = _has(history[cut:], "freeze_protocol", "given")
    assert frozen_anew or {*whole.vouched} <= {*part.vouched}


@PROFILE
@given(walks())
def test_the_same_events_give_the_same_answer(history: tuple[Event, ...]) -> None:
    """Answer alike for the events, for their copy from bytes and for a second call."""
    read = read_events(write_events(history))
    assert read == history
    assert _answer(read) == _answer(history) == _answer(tuple(list(history)))
    state = _answer(history)
    assert isinstance(state, CycleState)
    assert state.history_sha256 == history_sha256(history)
    assert state.history_sha256 != history_sha256(history[:-1])


def _is_harmless(history: tuple[Event, ...], place: int, member: str) -> bool:
    """Tamper with one event: an accepted history keeps the rules, a refused one says why."""
    tampered = (*history[:place], TAMPERED[member](history[place]), *history[place + 1 :])
    answer = cycle_state(tampered, "2036-01-01T00:00:00Z")
    if isinstance(answer, CycleState):
        _check(tampered, answer)
        return True
    assert answer.sequence > place
    assert answer.reasons
    assert list(answer.reasons) == sorted(answer.reasons, key=REASONS.index)
    return False


@PROFILE
@given(walks(), st.sampled_from(sorted(TAMPERED)), st.data())
def test_a_tampered_event_is_refused_or_harmless(
    history: tuple[Event, ...], member: str, data: st.DataObject
) -> None:
    """Refuse a tampered event with ordered reasons, or accept it and keep the rules."""
    _is_harmless(history, data.draw(st.integers(0, len(history) - 1)), member)


def test_an_event_without_a_word_can_lose_none() -> None:
    """Accept the change that changes nothing, and refuse an event of another cycle."""
    history = grow((), *COMPARED)
    assert _is_harmless(history, 0, "word")
    assert not _is_harmless(history, 0, "cycle")


class Cycles(RuleBasedStateMachine):
    """Offer legal and illegal events in any order and keep those that are accepted."""

    def __init__(self) -> None:
        super().__init__()
        self.history: tuple[Event, ...] = ()
        self.at = START

    @initialize(history=STARTS)
    def begin(self, history: tuple[Event, ...]) -> None:
        """Begin at one of the known points of a cycle."""
        self.history = history
        if history:
            self.at = datetime.fromisoformat(history[-1].recorded_utc)

    @rule(hours=st.sampled_from((1, 30, 200)))
    def wait(self, hours: int) -> None:
        """Let time pass; it takes nothing back and gives nobody a new right."""
        before = cycle_state(self.history, text(self.at))
        self.at += timedelta(hours=hours)
        after = cycle_state(self.history, text(self.at))
        assert isinstance(before, CycleState)
        assert isinstance(after, CycleState)
        assert after.next_acts == before.next_acts
        assert after.meanings == before.meanings
        assert set(before.overdue) <= set(after.overdue)

    @rule(move=st.sampled_from(MOVES), place=st.integers(0, 2))
    def try_any_act(self, move: Move, place: int) -> None:
        """Accept an act exactly when the state offers it; three acts are recorded without an offer."""
        state = cycle_state(self.history, text(self.at))
        assert isinstance(state, CycleState)
        act, outcome = move
        event = _at_places(synthetic_event(self.history, act, outcome, self.at), place)
        answer = cycle_state((*self.history, event), text(self.at))
        offered = act in {found.act for found in state.next_acts}
        if act == "raise_blocker":
            offered = bool(state.overdue)
        if act == "report_failed_challenge":  # the made-up one names a program that is believed
            offered = bool(state.vouched)
        if act == "hand_on_blocker":
            stop = None if state.overdue else _next_stop(state)
            offered = stop is not None and (outcome == "deadlock") == (stop == "owner")
        if (act, outcome) == ("decide_admission", "admitted"):
            offered = offered and _reproduced(self.history)
        accepted = isinstance(answer, CycleState)
        if isinstance(answer, CycleState) and act == "open_outcomes" and not offered:
            early = "opening_missing" if outcome == "missing" else "opened_before_registration"
            assert early in answer.meanings[-1].failures
        else:
            assert accepted == offered, (move, answer)
        if accepted:
            self.history = (*self.history, event)

    @rule(member=st.sampled_from(sorted(TAMPERED)), move=st.sampled_from(MOVES))
    def tamper(self, member: str, move: Move) -> None:
        """Try a changed event; keep it when it is accepted, because then it must be harmless."""
        event = TAMPERED[member](synthetic_event(self.history, *move, self.at))
        answer = cycle_state((*self.history, event), text(self.at))
        if isinstance(answer, CycleState):
            self.history = (*self.history, event)
        else:
            assert answer.sequence == len(self.history) + 1

    @invariant()
    def the_rules_hold(self) -> None:
        """Keep the rules after every event."""
        state = cycle_state(self.history, text(self.at))
        assert isinstance(state, CycleState)
        _check(self.history, state)


def _next_stop(state: CycleState) -> str | None:
    """Return the next stop of the first blocker that has one."""
    return next((found.next_stop for found in state.blockers if found.next_stop), None)


def test_cycles_in_any_order() -> None:
    """Follow known orders that meet every answer, then orders drawn at random."""
    known = Cycles()
    known.begin(())
    known.try_any_act(("freeze_protocol", "given"), 0)
    known.begin(grow((), *FROZEN))
    known.try_any_act(("request_execution", "recorded"), 1)
    known.the_rules_hold()
    known.begin(grow((), *FROZEN, *RUN))
    known.try_any_act(("open_outcomes", "opened"), 0)
    known.the_rules_hold()
    known.begin(grow((), *COMPARED))
    known.wait(200)
    for move in (
        ("raise_blocker", "recorded"),
        ("hand_on_blocker", "recorded"),
        ("decide_admission", "admitted"),
    ):
        known.try_any_act(move, 0)
        known.the_rules_hold()
    for member in ("word", "cycle"):
        known.tamper(member, ("assemble_report", "recorded"))
        known.the_rules_hold()
    known.begin(grow((), *ADMITTED))
    for _ in range(len(PROGRAM_ACTS) + 1):  # the last one finds no program that is believed
        known.try_any_act(("report_failed_challenge", "recorded"), 0)
        known.the_rules_hold()
    known.try_any_act(("assemble_report", "recorded"), 0)
    known.the_rules_hold()
    known.begin(grow((), *CONFIRMED_ADMITTED, programs=synthetic_programs(())))
    known.try_any_act(("assemble_report", "recorded"), 0)
    known.the_rules_hold()
    # The class that the library makes for this names the library's file as the place of the test.
    drawn = settings(PROFILE, max_examples=30, stateful_step_count=15)
    run_state_machine_as_test(Cycles, settings=drawn)
