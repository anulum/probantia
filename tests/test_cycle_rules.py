# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the first eight rules of a cycle
"""Show each of the first eight rules of a cycle by what is refused, recorded or counted."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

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
    time_of,
    until,
)
from probantia.events import (
    Actor,
    AdmissionTerms,
    Ceiling,
    Event,
    Party,
    ReportTerms,
    RightsAuthority,
)
from probantia.steps import ActName, Authority, OutcomeName, Role
from probantia.synthetic import synthetic_event, synthetic_freeze, synthetic_party

STRONG = Ceiling("simulator", "prospective_confirmed")
MODEST = Ceiling("simulator", "development_comparison")
MISSING: Move = ("open_outcomes", "missing")


def _by(role: Role, authority: Authority, name: str = "") -> Actor:
    """Return an actor, by default the made-up party of the role."""
    holder = synthetic_party(role)
    return Actor(replace(holder, name=name or holder.name), role, authority)


def _count(history: tuple[Event, ...], act: ActName, outcome: OutcomeName) -> int:
    """Return how often the state counts one act with one outcome."""
    counts = legal(history).counts
    return next(found.events for found in counts if (found.act, found.outcome) == (act, outcome))


# 1. An execution starts only with the freeze, the acceptance and the compute word, on one frame.


@pytest.mark.parametrize(
    ("moves", "missing"),
    [
        (REVIEWED, ("freeze", "acceptance", "own_compute", "compute_word")),
        (REGISTERED, ("acceptance", "own_compute", "compute_word")),
        ((*REGISTERED, ACCEPTED[0]), ("acceptance", "compute_word")),
        ((*REGISTERED, *ACCEPTED), ("compute_word",)),
        ((*REGISTERED, *ALLOWED[:3]), ("compute_word",)),
    ],
    ids=["no freeze", "no request", "no acceptance", "no compute request", "no word"],
)
def test_no_run_starts_before_everything_is_allowed(
    moves: tuple[Move, ...], missing: tuple[str, ...]
) -> None:
    """Refuse a run without the freeze, the acceptance or the word, and name what is missing."""
    refusal = refused(attempt(grow((), *moves), "start_run"))
    assert "record_missing" in refusal.reasons
    assert refusal.missing == missing


@pytest.mark.parametrize("act", ["decide_request", "grant_compute", "start_run"])
def test_everything_before_a_run_names_the_frozen_frame(act: str) -> None:
    """Refuse an acceptance, a word or a start on another version of the frame."""
    documents = until(act)
    documents[-1] = changed(documents[-1], ("frame_sha256",), digest("frame version 2"))
    assert refused(events(documents)).reasons == ("other_frame",)


def test_a_new_freeze_ends_what_was_allowed_under_the_old_one() -> None:
    """Ask for everything again after a new freeze, also when it freezes the same frame."""
    ready = grow((), *REGISTERED, *ALLOWED)
    assert legal(ready).next_acts[-1].act == "start_run"
    again = grow(ready, ("freeze_protocol", "given"))
    refusal = refused(attempt(again, "start_run"))
    assert refusal.missing == ("acceptance", "own_compute", "compute_word")
    assert legal(again).completed_steps == (1, 2, 3, 4)
    newer = grow(ready, ("draft_frame", "recorded"), *REVIEWED[2:], ("freeze_protocol", "given"))
    assert legal(newer).frozen_sha256 != legal(ready).frozen_sha256
    assert legal(newer).completed_steps == (1, 2, 3, 4)
    run = grow(ready, ("start_run", "recorded"), ("finish_run", "complete"))
    assert legal(run).completed_steps == (1, 2, 3, 4, 5, 6, 7, 8)
    assert legal(grow(run, ("freeze_protocol", "given"))).completed_steps == (1, 2, 3, 4)


# 2. Outcomes are opened after the forecasts are registered.


def test_an_early_opening_is_recorded_as_one() -> None:
    """Take an opening before the registration, name it and never forget it."""
    ready = grow((), *FROZEN, *RUN)
    assert "open_outcomes" not in {act.act for act in legal(ready).next_acts}
    opened = grow(ready, ("open_outcomes", "opened"))
    state = legal(opened)
    assert state.meanings[-1].failures == ("opened_before_registration",)
    assert state.bounds == ("retrospective_only",)
    refusal = refused(attempt(opened, "register_forecasts"))
    assert (refusal.reasons, refusal.in_the_way) == (("already_recorded",), ("opening",))
    later = legal(grow(opened, OPENED[1], *REPLAYED, ("decide_admission", "admitted")))
    assert later.bounds == ("retrospective_only",)


def test_an_opening_after_the_registration_is_no_failure() -> None:
    """Record nothing against an opening that comes after the anchor."""
    state = legal(events(until("open_outcomes")))
    assert (state.failures, state.bounds) == ((), ())


def test_a_missing_opening_leaves_a_retrospective_cycle() -> None:
    """Record that no opening took place, and let the domain give its verdict all the same."""
    state = legal(grow((), *REGISTERED, *RUN, ("open_outcomes", "missing")))
    assert state.meanings[-1].failures == ("opening_missing",)
    assert state.bounds == ("retrospective_only",)
    assert [act.act for act in state.next_acts] == ["give_verdict"]


# 3. Only the admission states the ceiling of a claim.


def test_only_the_admission_gives_a_ceiling() -> None:
    """Show no ceiling before the admission, and refuse a report that carries another one."""
    whole = events(list(WHOLE))
    admission = PLACES["decide_admission"]
    for place in range(len(whole) + 1):
        assert legal(whole[:place]).ceiling == (MODEST if place >= admission else None)
    reported = attempt(whole[:admission], "assemble_report")
    for ceiling in (STRONG, Ceiling("physical", "development_comparison")):
        other = replace(reported[-1], terms=ReportTerms(ceiling))
        assert refused((*reported[:-1], other)).reasons == ("ceiling_not_from_admission",)


def test_a_custodian_who_is_the_author_bounds_the_ceiling() -> None:
    """Admit no more than a comparison when the author kept the outcomes."""
    frozen = attempt(
        grow((), *REVIEWED),
        "freeze_protocol",
        "given",
        lambda event: replace(event, terms=synthetic_freeze(custodian="author")),
    )
    state = legal(frozen)
    assert state.custodian_relation == "same_party"
    assert state.bounds == ("development_comparison_at_most",)
    compared = grow(frozen, REGISTERED[-1], *RUN, *OPENED, *REPLAYED)
    rights = RightsAuthority("domain_owner", synthetic_party("domain_owner"))
    admitted = grow(compared, ("decide_admission", "admitted"))
    assert legal(admitted).ceiling == MODEST
    for ceiling in (Ceiling("simulator", "prospective_single_vendor"), STRONG):
        stronger = replace(admitted[-1], terms=AdmissionTerms(ceiling, rights))
        assert refused((*compared, stronger)).reasons == ("ceiling_above_bound",)


@pytest.mark.parametrize("moves", [(*FROZEN, *RUN, OPENED[0]), (*REGISTERED, *RUN, MISSING)])
def test_a_retrospective_cycle_bounds_the_ceiling(moves: tuple[Move, ...]) -> None:
    """Admit no more than a comparison when the outcomes were opened too early or not at all."""
    compared = grow((), *moves, OPENED[1], *REPLAYED)
    assert legal(compared).bounds == ("retrospective_only",)
    rights = RightsAuthority("domain_owner", synthetic_party("domain_owner"))
    admitted = grow(compared, ("decide_admission", "admitted"))
    assert legal(admitted).ceiling == MODEST
    for ceiling in (Ceiling("simulator", "prospective_single_vendor"), STRONG):
        stronger = replace(admitted[-1], terms=AdmissionTerms(ceiling, rights))
        assert refused((*compared, stronger)).reasons == ("ceiling_above_bound",)


def test_a_late_registration_leaves_the_ceiling_to_the_admission() -> None:
    """State the first bound and refuse nothing, since the hours alone do not say how much it caps."""
    frozen = grow((), *FROZEN)
    at = time_of(frozen[-1]) + timedelta(hours=25)
    late = (*frozen, synthetic_event(frozen, "register_forecasts", "recorded", at))
    rights = RightsAuthority("domain_owner", synthetic_party("domain_owner"))
    admitted = attempt(
        grow(late, *RUN, *OPENED, *REPLAYED),
        "decide_admission",
        "admitted",
        lambda event: replace(event, terms=AdmissionTerms(STRONG, rights)),
    )
    state = legal(admitted)
    assert (state.bounds, state.ceiling) == (("chronology_capped",), STRONG)


def test_another_custodian_leaves_the_ceiling_to_the_admission() -> None:
    """Take every strength that the admission computed when somebody else kept the outcomes."""
    rights = RightsAuthority("domain_owner", synthetic_party("domain_owner"))
    admitted = attempt(
        grow((), *COMPARED),
        "decide_admission",
        "admitted",
        lambda event: replace(event, terms=AdmissionTerms(STRONG, rights)),
    )
    assert legal(admitted).ceiling == STRONG


# 4. Every refusal, failure state, declined request and withdrawal is an event and is counted.


def test_every_event_is_counted_once() -> None:
    """Add the counts up to the number of events, with every refusal and failure among them."""
    history = grow(
        (),
        *REVIEWED[:2],
        ("domain_review", "changes_requested"),
        *REVIEWED[1:],
        ("freeze_protocol", "refused"),
        ("freeze_protocol", "given"),
        ("register_forecasts", "recorded"),
        ("request_execution", "recorded"),
        ("decide_request", "declined"),
        *ALLOWED,
        ("start_run", "recorded"),
        ("finish_run", "failed"),
        *RUN,
        *OPENED,
        *REPLAYED,
        ("decide_admission", "refused"),
        *REPLAYED,
        ("decide_admission", "admitted"),
        ("withdraw_record", "recorded"),
    )
    state = legal(history)
    assert sum(count.events for count in state.counts) == len(history) == len(state.meanings)
    once: tuple[Move, ...] = (
        ("domain_review", "changes_requested"),
        ("freeze_protocol", "refused"),
        ("decide_request", "declined"),
        ("finish_run", "failed"),
        ("decide_admission", "refused"),
        ("withdraw_record", "recorded"),
    )
    for act, outcome in once:
        assert _count(history, act, outcome) == 1
    assert _count(history, "draft_frame", "recorded") == 2
    assert _count(history, "publish", "given") == 0
    effects = {meaning.effect for meaning in state.meanings}
    assert effects == {"taken", "refused", "failed"}
    assert state.meanings[2].effect == "refused"
    assert [failure.state for failure in state.failures] == ["request_declined", "run_failed"]
    assert [failure.sequence for failure in state.failures] == [
        meaning.sequence for meaning in state.meanings if meaning.outcome in {"declined", "failed"}
    ]


# 5. One word of the owner holds for one act and one digest.


@pytest.mark.parametrize("act", ["freeze_protocol", "grant_compute", "publish"])
def test_the_owner_acts_only_with_a_word(act: str) -> None:
    """Refuse an owner's act without a word, with a word for another act or another subject."""
    documents = until(act)
    last = documents[-1]
    for change, reason in (
        (("word",), "owner_word_missing"),
        (("word", "act"), "owner_word_for_another_act"),
        (("word", "subject_sha256"), "owner_word_for_another_act"),
    ):
        value = {"word": None, "act": "start_run", "subject_sha256": digest("something")}
        documents[-1] = changed(last, change, value[change[-1]])
        assert refused(events(documents)).reasons == (reason,)


def test_no_word_serves_twice() -> None:
    """Refuse a word that another act used, and one whose record is cited beside it."""
    documents = until("grant_compute")
    used = documents[PLACES["freeze_protocol"] - 1]["word"]["record_sha256"]
    documents[-1] = changed(documents[-1], ("word", "record_sha256"), used)
    assert refused(events(documents)).reasons == ("owner_word_used_before",)
    documents = until("freeze_protocol")
    cited = documents[-1]["records"][0]["sha256"]
    documents[-1] = changed(documents[-1], ("word", "record_sha256"), cited)
    assert refused(events(documents)).reasons == ("owner_word_used_before",)
    documents = until("draft_frame")
    documents = [*until("grant_compute"), *documents[-1:]]
    word = documents[-2]["word"]["record_sha256"]
    documents[-1] = {
        **documents[-1],
        "sequence": len(documents),
        "recorded_utc": documents[-2]["recorded_utc"],
        "frame_sha256": word,
        "records": [{"kind": "frame", "sha256": word}],
    }
    assert refused(events(documents)).reasons == ("record_used_before",)


def test_a_word_for_an_act_that_needs_none_is_refused() -> None:
    """Keep the owner's word away from the acts of others."""
    documents = until("draft_frame")
    word = {
        "act": "draft_frame",
        "subject_sha256": FRAME,
        "record_sha256": digest("a word"),
    }
    documents[-1] = changed(documents[-1], ("word",), word)
    assert refused(events(documents)).reasons == ("owner_word_for_another_act",)


def test_a_refusal_by_the_owner_is_a_word_too() -> None:
    """Need a word for a refusal, and another one for the next answer."""
    asked = grow((), *REGISTERED, *ALLOWED[:3], ("grant_compute", "refused"))
    assert asked[-1].word is not None
    assert not asked[-1].records
    given = attempt(
        grow(asked, ("request_compute", "recorded")),
        "grant_compute",
        "given",
        lambda event: replace(event, word=asked[-1].word),
    )
    assert refused(given).reasons == ("owner_word_used_before",)


# 6. A restored record goes back to the admission.


def test_a_restored_record_needs_a_new_admission() -> None:
    """Bring back no ceiling, report, decision or release with a restored record."""
    released = grow(
        (),
        *REPORTED,
        ("propose_model_update", "recorded"),
        ("decide_model_update", "accepted"),
        ("decide_release", "released"),
    )
    withdrawn = grow(released, ("withdraw_record", "recorded"))
    state = legal(withdrawn)
    assert (state.ceiling, state.current_step) == (None, 13)
    assert state.completed_steps == tuple(range(1, 12))
    assert [act.act for act in state.next_acts] == ["restore_record"]
    restored = grow(withdrawn, ("restore_record", "restored"))
    state = legal(restored)
    assert (state.ceiling, state.current_step) == (None, 12)
    assert state.completed_steps == tuple(range(1, 12))
    for act in ("assemble_report", "publish", "decide_release", "decide_model_update"):
        assert "record_missing" in refused(attempt(restored, act, _first(act))).reasons
    old = next(event for event in released if event.act == "decide_admission")
    same = attempt(
        restored,
        "decide_admission",
        "admitted",
        lambda event: replace(event, records=old.records),
    )
    assert refused(same).reasons == ("record_used_before",)
    again = legal(grow(restored, ("decide_admission", "admitted")))
    assert (again.ceiling, again.current_step) == (MODEST, 14)


def _first(act: ActName) -> OutcomeName:
    names: dict[ActName, OutcomeName] = {
        "assemble_report": "recorded",
        "publish": "given",
        "decide_release": "released",
        "decide_model_update": "accepted",
    }
    return names[act]


def test_no_record_comes_back_without_current_rights() -> None:
    """Count a restoration without usage rights and leave the record withdrawn."""
    withdrawn = grow((), *ADMITTED, ("withdraw_record", "recorded"))
    failed = grow(withdrawn, ("restore_record", "rights_missing"))
    state = legal(failed)
    assert state.meanings[-1].failures == ("restore_without_current_rights",)
    refusal = refused(attempt(failed, "decide_admission", "admitted"))
    assert refusal.reasons == ("already_recorded",)
    assert refusal.in_the_way == ("withdrawal",)
    without = attempt(
        withdrawn,
        "restore_record",
        "restored",
        lambda event: replace(
            event, records=tuple(cited for cited in event.records if cited.kind == "disposition")
        ),
    )
    assert refused(without).reasons == ("wrong_records",)
    assert legal(grow(failed, ("restore_record", "restored"))).refusals == ()


@pytest.mark.parametrize("role", ["producer", "custodian", "domain_owner", "owner"])
def test_only_the_named_authority_withdraws(role: Role) -> None:
    """Ignore and record every withdrawal and restoration by another one than the named party."""
    holders: dict[Role, Authority] = {
        "producer": "named_peer",
        "custodian": "named_peer",
        "domain_owner": "named_peer",
        "owner": "owner",
    }
    rights = RightsAuthority(role, synthetic_party(role))
    history = attempt(
        grow((), *COMPARED),
        "decide_admission",
        "admitted",
        lambda event: replace(event, terms=AdmissionTerms(MODEST, rights)),
    )
    before = legal(history)
    assert [
        (act.role, act.authority, act.party)
        for act in before.next_acts
        if act.act == "withdraw_record"
    ] == [(role, holders[role], synthetic_party(role))]
    foreign = [
        *(_by(other, held) for other, held in holders.items() if other != role),
        _by(role, holders[role], "somebody-else"),
    ]
    for actor in foreign:
        tried = attempt(history, "withdraw_record")
        tried = (*history, _spoken(replace(tried[-1], actor=actor), history))
        state = legal(tried)
        assert (state.meanings[-1].effect, state.meanings[-1].failures) == (
            "ignored",
            ("foreign_authority_ignored",),
        )
        assert (state.ceiling, state.current_step) == (before.ceiling, before.current_step)
        assert state.next_acts == before.next_acts
        history = tried
    withdrawn = grow(history, ("withdraw_record", "recorded"))
    assert legal(withdrawn).ceiling is None
    tried = attempt(
        withdrawn,
        "restore_record",
        "restored",
        lambda event: _spoken(replace(event, actor=foreign[0]), withdrawn),
    )
    state = legal(tried)
    assert state.meanings[-1].effect == "ignored"
    assert state.current_step == 13
    assert _count(tried, "restore_record", "restored") == 1


def test_a_foreign_act_neither_repairs_nor_moves_the_cycle() -> None:
    """Leave an open refusal open and the last step where it was."""
    stranger = _by("domain_owner", "named_peer", "somebody-else")
    reported = grow((), *REPORTED)
    unrestored = grow(
        reported, ("withdraw_record", "recorded"), ("restore_record", "rights_missing")
    )
    before = legal(unrestored)
    assert len(before.refusals) == 1
    tries: tuple[tuple[tuple[Event, ...], ActName, OutcomeName], ...] = (
        (unrestored, "restore_record", "restored"),
        (reported, "withdraw_record", "recorded"),
    )
    for history, act, outcome in tries:
        (*_, event) = attempt(history, act, outcome)
        event = _spoken(replace(event, actor=stranger, repairs=()), history)
        state = legal((*history, event))
        assert state.meanings[-1].effect == "ignored"
        assert state.refusals == legal(history).refusals
        assert state.current_step == legal(history).current_step
    assert legal(reported).current_step == 14


def _spoken(event: Event, history: tuple[Event, ...]) -> Event:
    """Give the event a word when the owner acts in it, and none otherwise."""
    if event.actor.authority != "owner":
        return replace(event, word=None)
    receipt = next(found for found in history if found.outcome == "admitted").records[0].sha256
    earlier = next(found.word for found in history if found.word is not None)
    word = replace(
        earlier,
        act=event.act,
        subject_sha256=receipt,
        record_sha256=digest(f"word {event.sequence}"),
    )
    return replace(event, word=word)


# 7. No agent runs a domain's own system or has a part in a physical run.


def test_an_agent_runs_only_on_the_own_compute() -> None:
    """Refuse the executor on a domain's system and in a facility, in the start and at the end."""
    registered = grow((), *REGISTERED)
    agent = _by("executor", "agent")
    at_domain = request_at(registered, "domain_system")
    refusal = refused(
        attempt(at_domain, "start_run", change=lambda event: replace(event, actor=agent))
    )
    assert refusal.reasons == ("agent_outside_digital_run", "record_missing")
    started = grow(at_domain, ("start_run", "recorded"))
    assert started[-1].actor.role == "domain_owner"
    refusal = refused(
        attempt(started, "finish_run", "complete", lambda event: replace(event, actor=agent))
    )
    assert "agent_outside_digital_run" in refusal.reasons
    at_facility = grow(
        request_at(registered, "physical_facility"), ("approve_physical_part", "given")
    )
    assert legal(at_facility).next_acts[-1].role == "facility_owner"
    refusal = refused(
        attempt(at_facility, "start_run", change=lambda event: replace(event, actor=agent))
    )
    assert "agent_outside_digital_run" in refusal.reasons
    known = _by("facility_owner", "named_peer", synthetic_party("author").name)
    refusal = refused(
        attempt(at_facility, "start_run", change=lambda event: replace(event, actor=known))
    )
    assert refusal.reasons == ("agent_outside_digital_run",)
    person = _by("facility_owner", "named_peer", synthetic_party("domain_owner").name)
    legal(attempt(at_facility, "start_run", change=lambda event: replace(event, actor=person)))


def test_a_stranger_hears_what_the_nearest_way_lacks() -> None:
    """Say that the role is wrong and nothing else, when one way of the act is open."""
    at_domain = request_at(grow((), *REGISTERED), "domain_system")
    stranger = _by("evaluator", "named_peer")
    refusal = refused(
        attempt(at_domain, "start_run", change=lambda event: replace(event, actor=stranger))
    )
    assert (refusal.reasons, refusal.missing) == (("wrong_role",), ())


def test_a_domain_that_also_proposed_may_run_its_own_system() -> None:
    """Let the domain act on its own system although it proposed the hypothesis as an agent."""
    proposed = attempt(
        (),
        "propose_hypothesis",
        change=lambda event: replace(
            event, actor=_by("agent", "agent", synthetic_party("domain_owner").name)
        ),
    )
    registered = grow(proposed, *REGISTERED[1:])
    run = grow(request_at(registered, "domain_system"), ("start_run", "recorded"))
    assert legal(run).current_step == 8


def test_a_physical_run_needs_the_owner_and_the_facility() -> None:
    """Refuse a physical run without the owner's word, and need no compute word for it."""
    accepted = request_at(grow((), *REGISTERED), "physical_facility")
    refusal = refused(attempt(accepted, "start_run"))
    assert (
        "physical_word"
        in refused(
            attempt(
                accepted,
                "start_run",
                change=lambda event: replace(event, actor=_by("facility_owner", "named_peer")),
            )
        ).missing
    )
    assert "record_missing" in refusal.reasons
    state = legal(accepted)
    assert [(act.act, act.authority) for act in state.next_acts if act.awaited] == [
        ("approve_physical_part", "owner")
    ]
    refused_word = grow(accepted, ("approve_physical_part", "refused"))
    assert [act.act for act in legal(refused_word).next_acts if act.awaited] == []
    run = grow(
        refused_word,
        ("approve_physical_part", "given"),
        ("start_run", "recorded"),
        ("finish_run", "complete"),
    )
    assert legal(run).completed_steps == (1, 2, 3, 4, 5, 6, 8)


# 8. The evaluator and the custodian change only by a new freeze.


def test_nobody_takes_the_place_of_the_custodian() -> None:
    """Refuse an opening and a custody check by another party than the frozen custodian."""
    for act, member, value in (
        ("open_outcomes", "name", "another-keeper"),
        ("open_outcomes", "vendor", None),
        ("check_custody", "name", "another-keeper"),
    ):
        documents = until(act)
        documents[-1] = changed(documents[-1], ("actor", "party", member), value)
        assert refused(events(documents)).reasons == ("role_substituted",)


def test_a_new_freeze_names_other_roles() -> None:
    """Take another custodian and another evaluator from a new freeze, and only from there."""
    frozen = grow((), *FROZEN)
    before = legal(frozen)
    assert (before.evaluator_relation, before.custodian_relation) == (
        "distinct_party_same_vendor",
        "distinct_party_same_vendor",
    )
    other = replace(
        synthetic_freeze(),
        custodian=Party("another-keeper", "vendor-c"),
        evaluator=synthetic_party("author"),
    )
    renamed = attempt(frozen, "freeze_protocol", "given", lambda event: replace(event, terms=other))
    after = legal(renamed)
    assert (after.evaluator_relation, after.custodian_relation) == (
        "same_party",
        "distinct_vendor",
    )
    assert after.meanings[-1].act == "freeze_protocol"
    opened = grow(renamed, REGISTERED[-1], *RUN, OPENED[0])
    assert opened[-1].actor.party.name == "another-keeper"
    old = replace(opened[-1], actor=_by("custodian", "agent"))
    assert refused((*opened[:-1], old)).reasons == ("role_substituted",)


@pytest.mark.parametrize("role", ["author", "domain_owner"])
def test_a_freeze_repeats_the_author_and_the_domain_owner(role: str) -> None:
    """Refuse a freeze that puts somebody else into a role that was already taken."""
    documents = until("freeze_protocol")
    documents[-1] = changed(documents[-1], ("terms", role), party("somebody"))
    assert refused(events(documents)).reasons == ("role_substituted",)


def test_an_admission_names_the_holders_of_the_roles() -> None:
    """Refuse a rights authority that does not hold its role, and take any producer."""
    documents = until("decide_admission")
    for role in ("custodian", "domain_owner", "owner"):
        rights = {"role": role, "party": party("somebody")}
        documents[-1] = changed(documents[-1], ("terms", "rights_authority"), rights)
        assert refused(events(documents)).reasons == ("role_substituted",)
    rights = {"role": "producer", "party": party("somebody")}
    documents[-1] = changed(documents[-1], ("terms", "rights_authority"), rights)
    assert legal(events(documents)).ceiling == MODEST


def test_the_freeze_terms_of_the_cycle_are_those_of_the_document() -> None:
    """Relate the evaluator and the custodian of the hand-written cycle to its author."""
    state = legal(events(until("freeze_protocol")))
    assert (state.evaluator_relation, state.custodian_relation) == (
        "distinct_party_same_vendor",
        "distinct_vendor",
    )
