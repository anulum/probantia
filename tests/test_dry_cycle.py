# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the dry cycle and its made-up events
"""Show that the dry cycle reaches everything that the page lists, and that it says what it missed."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from cycle_documents import (
    ADMITTED,
    ALLOWED,
    COMPARED,
    FROZEN,
    REGISTERED,
    REVIEWED,
    START,
    WHOLE,
    attempt,
    events,
    grow,
    legal,
    refused,
    until,
)
from probantia.dry_cycle import DRY_SCENARIOS, DryCycle, dry_cycle
from probantia.events import (
    AdmissionTerms,
    BlockerTerms,
    Ceiling,
    DeclaredWindow,
    Event,
    ReportTerms,
)
from probantia.steps import ActName
from probantia.synthetic import synthetic_event, synthetic_freeze, synthetic_party
from published_pages import table


def _listed(title: str) -> list[list[str]]:
    """Return the cells of a table of the page of steps, without their code marks."""
    return [[cell.replace("`", "") for cell in row] for row in table("cycle-steps.md", title)]


def _expected() -> set[str]:
    """Read from the page what a complete dry cycle has to reach."""
    steps = _listed("The sixteen steps")
    ends = _listed("How an act can end")
    expected = {f"step {row[0]}" for row in steps}
    expected |= {f"step {row[0]} completed" for row in steps if row[3] != "—"}
    expected |= {
        f"failure {state}" for row in steps for state in row[4].split(", ") if state != "—"
    }
    expected |= {f"{row[0]}: {row[1]}" for row in ends}
    expected |= {
        f"{row[0]}: {row[1]} repaired by {repair}"
        for row in ends
        for repair in row[8].split(", ")
        if repair != "—"
    }
    possible = _listed("When an act is possible")
    expected |= {
        f"report_failed_challenge: program of {row[0]}" for row in possible if row[9] != "—"
    }
    expected |= {f"refusal {row[0]}" for row in _listed("Why an event is refused")}
    expected |= {f"bound {row[0]}" for row in _listed("What a cycle can no longer claim")}
    expected |= {f"blocker at {row[0]}" for row in _listed("When a window passes")}
    places = ("own_compute", "domain_system", "physical_facility")
    return expected | {f"execution at {place}" for place in places}


def test_the_dry_cycle_reaches_everything_on_the_page() -> None:
    """Reach every step, end, failure, refusal, repair, bound, stop and place."""
    result = dry_cycle()
    assert (result.complete, result.missing) == (True, ())
    assert result.reached == len(_expected())
    assert result.cycles == len(DRY_SCENARIOS)
    assert result.events > 200
    assert result.refused >= 21
    nothing = dry_cycle([])
    assert set(nothing.missing) == _expected()
    assert nothing == DryCycle(0, 0, 0, 0, nothing.missing)


def test_no_scenario_can_be_left_out() -> None:
    """Reach something in each scenario that no other one reaches.

    What all others miss is what each of them misses alone, so every scenario runs alone once. One
    run of all but one says the same.
    """
    alone = {name: {*dry_cycle([name]).missing} for name in DRY_SCENARIOS}
    without = {
        name: set.intersection(*(missed for other, missed in alone.items() if other != name))
        for name in DRY_SCENARIOS
    }
    assert [name for name, missed in without.items() if not missed] == []
    assert set.union(*without.values()) < _expected()
    first, *others = DRY_SCENARIOS
    assert {*dry_cycle(others).missing} == without[first]


def test_an_unknown_scenario_is_refused() -> None:
    """Refuse a name that no scenario has."""
    with pytest.raises(KeyError):
        dry_cycle(["a cycle that nobody wrote"])


def test_a_made_up_event_continues_a_hand_written_history() -> None:
    """Follow the events of other parties: keep their roles, their frame and their cycle."""
    history = events(until("give_verdict"))
    grown = grow(history, ("check_custody", "recorded"))
    assert grown[-1].cycle == "example-cycle"
    assert grown[-1].actor.party.name == "keeper"
    assert grown[-1].frame_sha256 == WHOLE[1]["frame_sha256"]


def test_nothing_continues_a_refused_history() -> None:
    """Make up nothing after a history that is itself refused, and no outcome that an act lacks."""
    first = grow((), *REVIEWED[:1])
    broken = (*first, replace(first[0], cycle="another-cycle"))
    with pytest.raises(ValueError, match="event 2 of the history is refused"):
        synthetic_event(broken, "draft_frame", "recorded", START + timedelta(hours=9))
    with pytest.raises(ValueError, match="draft_frame does not have the outcome accepted"):
        synthetic_event(first, "draft_frame", "accepted", START + timedelta(hours=9))


def test_an_act_that_is_not_possible_yet_still_has_a_form() -> None:
    """Make up a well-formed event for any act, which the function then refuses."""
    early = synthetic_event((), "publish", "given", START)
    assert early.actor.role == "owner"
    assert early.word is not None
    assert "record_missing" in refused((early,)).reasons
    nobody = synthetic_event((), "raise_blocker", "recorded", START)
    assert nobody.terms == BlockerTerms("register_forecasts", "awaited_party")
    assert "window_still_open" in refused((nobody,)).reasons


def test_a_made_up_message_goes_to_the_next_stop() -> None:
    """Tell what is overdue first, and hand on the first blocker that can go further."""
    history = grow((), *FROZEN)
    at = START + timedelta(days=30)
    messages: tuple[tuple[ActName, BlockerTerms], ...] = (
        ("raise_blocker", BlockerTerms("register_forecasts", "awaited_party")),
        ("raise_blocker", BlockerTerms("request_execution", "awaited_party")),
        ("hand_on_blocker", BlockerTerms("register_forecasts", "group_manager")),
        ("hand_on_blocker", BlockerTerms("register_forecasts", "recorder")),
        ("hand_on_blocker", BlockerTerms("request_execution", "group_manager")),
        ("hand_on_blocker", BlockerTerms("request_execution", "recorder")),
    )
    for act, terms in messages:
        history = (*history, synthetic_event(history, act, "recorded", at))
        assert history[-1].terms == terms
        legal(history)
    drafted = grow((), *REVIEWED[:2])
    message = synthetic_event(drafted, "raise_blocker", "recorded", at)
    assert message.terms == BlockerTerms("domain_review", "awaited_party")
    assert message.frame_sha256 == legal((*drafted, message)).frame_sha256


def test_a_made_up_message_about_the_owner_goes_to_the_owner() -> None:
    """Leave out the stops before the owner when the owner is the one that is waited for."""
    terms = replace(synthetic_freeze(), windows=(DeclaredWindow(7, 1), DeclaredWindow(8, 24)))
    frozen = attempt(
        grow((), *REVIEWED), "freeze_protocol", "given", lambda event: replace(event, terms=terms)
    )
    history = grow(frozen, REGISTERED[-1], *ALLOWED[:3])
    at = START + timedelta(days=30)
    message = synthetic_event(history, "raise_blocker", "recorded", at)
    assert message.terms == BlockerTerms("grant_compute", "owner")
    legal((*history, message))


def test_a_made_up_report_repeats_the_ceiling_that_was_admitted() -> None:
    """State another ceiling than the usual one after its admission, and the usual one before any."""
    lower = Ceiling(reference="simulator", strength="feasibility")

    def lowered(event: Event) -> Event:
        assert isinstance(event.terms, AdmissionTerms)
        assert event.terms.ceiling != lower
        return replace(event, terms=replace(event.terms, ceiling=lower))

    admitted = attempt(grow((), *COMPARED), "decide_admission", "admitted", lowered)
    later = START + timedelta(days=9)
    report = synthetic_event(admitted, "assemble_report", "recorded", later)
    assert report.terms == ReportTerms(ceiling=lower)
    legal((*admitted, report))
    early = synthetic_event((), "assemble_report", "recorded", START)
    usual = Ceiling(reference="simulator", strength="development_comparison")
    assert early.terms == ReportTerms(ceiling=usual)


def test_the_made_up_word_names_what_the_act_is_about() -> None:
    """Rest a withdrawal on the receipt, a publication on the report and a freeze on the frame."""
    admitted = grow((), *ADMITTED)
    receipt = admitted[-1].records[0].sha256
    withdrawal = synthetic_event(admitted, "withdraw_record", "recorded", START + timedelta(days=9))
    assert withdrawal.word is None
    published = grow(
        admitted,
        ("assemble_report", "recorded"),
        ("decide_report", "admissible"),
        ("decide_release", "released"),
        ("publish", "given"),
    )
    word, report = published[-1].word, published[-4].records[0].sha256
    assert word is not None
    assert (word.act, word.subject_sha256) == ("publish", report)
    assert receipt != report
    frozen = published[4]
    assert frozen.word is not None
    assert frozen.word.subject_sha256 == frozen.frame_sha256


def test_the_made_up_parties_are_apart() -> None:
    """Give each role a party of its own, and only the second reviewer another vendor."""
    freeze = synthetic_freeze()
    parties = [
        freeze.author,
        freeze.domain_owner,
        freeze.executor,
        freeze.custodian,
        freeze.evaluator,
        synthetic_party("replayer"),
        synthetic_party("second_vendor_reviewer"),
    ]
    assert len({party.name for party in parties}) == len(parties)
    assert [party.vendor for party in parties] == ["vendor-a"] * 6 + ["vendor-b"]
    assert synthetic_freeze("author").custodian == freeze.author
