# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — rules of a proposed model change and of its answer
"""Make proposals and answers from sound documents, and break one rule at a time."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir
from probantia_admission.payload import (
    AdmissionReceipt,
    Anchor,
    Ceiling,
    Decision,
    ModelAnswer,
    ModelUpdateProposal,
)
from probantia_admission.record import ArtifactIdentity, Edge, Node, record_sha256, verify_edge

from probantia.model_update import (
    Answer,
    Draft,
    Effect,
    Estimand,
    Fault,
    FixedCoordinate,
    expected_effect,
    proposal_faults,
    propose,
    record_answer,
)
from probantia.update_error import UpdateError
from probantia.update_json import parse_draft
from run_documents import digest
from update_documents import (
    DAMPING,
    DRAFT,
    GATE,
    OWNER,
    PROPOSER,
    TRANSPORT,
    decision,
    disposition,
    identity,
    pending,
    receipt,
)

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run.
PROFILE = settings(database=None, deadline=None)
RATE, TIME = "damping rate", "confinement time"
FIRST, SECOND = record_sha256(DAMPING), record_sha256(TRANSPORT)
EVIDENCE: list[Node | Edge] = [DAMPING, TRANSPORT]
EDGE = Edge(identity(GATE), "decides", digest("a"), digest("b"), None)


def _draft() -> Draft:
    return parse_draft(json.dumps(DRAFT).encode())


def _with(quantity: str, change: Callable[[Effect], Effect]) -> Draft:
    """Return the draft with one effect changed."""
    draft = _draft()
    effects = (change(one) if one.quantity == quantity else one for one in draft.effects)
    return replace(draft, effects=tuple(effects))


def _estimand(**changes: Any) -> Callable[[Effect], Effect]:
    return lambda effect: replace(effect, estimand=replace(effect.estimand, **changes))


def test_a_carried_draft_becomes_a_proposal_with_an_edge_to_each_receipt() -> None:
    """Keep what the draft says, and join the proposal to the receipts that admit its evidence."""
    draft = _draft()
    assert proposal_faults(draft, EVIDENCE) == ()
    proposal, edges = propose(draft, EVIDENCE)
    assert proposal == Node(
        identity(PROPOSER),
        ModelUpdateProposal(
            model="edge transport",
            model_version="2.1",
            admitted_receipt_sha256s=tuple(sorted([FIRST, SECOND])),
            expected_effect=expected_effect(draft.effects),
            validity_window_change="The range of the field would grow from 2 T to 3 T.",
        ),
    )
    by_digest = {FIRST: DAMPING, SECOND: TRANSPORT}
    assert [edge.to_sha256 for edge in edges] == sorted(by_digest)
    for edge in edges:
        assert edge.anchor_reference == Anchor("author_clock", digest("anchor"))
        assert edge.artifact_identity == identity(PROPOSER)
        verify_edge(edge, proposal, by_digest[edge.to_sha256])


def test_the_text_of_a_proposal_states_every_condition() -> None:
    """Write what was estimated, what was held and what stayed unknown, also when it is nothing."""
    receipts = ", ".join(sorted([FIRST, SECOND]))
    assert expected_effect(_draft().effects).split("\n") == [
        '"confinement time": "It stays within its error."',
        '  estimated: "confinement time" in "ms"; fixed: nothing; unknown: nothing',
        "  claimed: feasibility, simulator",
        f"  receipts: {SECOND}",
        '"damping rate": "It rises by 3 to 5 percent."',
        '  estimated: "shear coefficient" in "1/s"; fixed: "charge" at "1", "field" at "2 T"; '
        'unknown: "density", "wall reflection"',
        "  claimed: development_comparison, simulator",
        f"  receipts: {receipts}",
    ]


def test_no_statement_can_pass_for_a_condition() -> None:
    """Keep a quotation mark and a line feed of a statement inside its own quotation marks."""
    estimand = Estimand("é", "1", (), ())
    said = 'It falls."\n  claimed: prospective_confirmed, physical'
    effect = Effect("x", said, "simulator", "feasibility", (FIRST,), estimand)
    lines = expected_effect([effect]).split("\n")
    assert lines[0] == '"x": "It falls.\\"\\n  claimed: prospective_confirmed, physical"'
    assert lines[1].startswith('  estimated: "é" in')
    assert lines[2] == "  claimed: feasibility, simulator"
    assert len(lines) == 4


WEAK, PHYSICAL = receipt("weak", "feasibility"), receipt("rig", "prospective_confirmed", "physical")
OPEN = pending("open")


def _resting_on(node: Node) -> Callable[[Effect], Effect]:
    return lambda effect: replace(effect, receipt_sha256s=(record_sha256(node),))


#: A draft, the records beside it, and the one fault that they show.
BROKEN: dict[str, tuple[Callable[[], Draft], list[Node | Edge], Fault]] = {
    "a receipt that is not there": (
        _draft,
        [TRANSPORT],
        Fault("receipt_missing", RATE, FIRST),
    ),
    "a receipt that nobody names": (
        _draft,
        [*EVIDENCE, WEAK],
        Fault("receipt_unused", None, record_sha256(WEAK)),
    ),
    "an edge among the records": (
        _draft,
        [*EVIDENCE, EDGE],
        Fault("record_unrelated", None, record_sha256(EDGE)),
    ),
    "a statement of another kind": (
        _draft,
        [*EVIDENCE, decision(digest("p"), "accepted")],
        Fault("record_unrelated", None, record_sha256(decision(digest("p"), "accepted"))),
    ),
    "a disposition of something else": (
        _draft,
        [*EVIDENCE, disposition(digest("other"), "withdrawn")],
        Fault("record_unrelated", None, record_sha256(disposition(digest("other"), "withdrawn"))),
    ),
    "two effects on one quantity": (
        lambda: _with(TIME, lambda effect: replace(effect, quantity=RATE)),
        EVIDENCE,
        Fault("quantity_repeated", RATE, RATE),
    ),
    "a receipt that admits nothing": (
        lambda: _with(TIME, _resting_on(OPEN)),
        [*EVIDENCE, OPEN],
        Fault("receipt_not_admitted", TIME, record_sha256(OPEN)),
    ),
    "a withdrawn receipt": (
        _draft,
        [*EVIDENCE, disposition(FIRST, "withdrawn")],
        Fault("receipt_withdrawn", RATE, FIRST),
    ),
    "a receipt that will be withdrawn": (
        _draft,
        [*EVIDENCE, disposition(FIRST, "withdrawn", "9999-12-31T23:59:59Z")],
        Fault("receipt_withdrawn", RATE, FIRST),
    ),
    "a replaced receipt": (
        _draft,
        [*EVIDENCE, disposition(FIRST, "superseded")],
        Fault("receipt_withdrawn", RATE, FIRST),
    ),
    "a receipt that somebody else restored": (
        _draft,
        [
            *EVIDENCE,
            disposition(FIRST, "withdrawn"),
            disposition(FIRST, "restored", "2026-12-28T11:00:00Z", OWNER),
        ],
        Fault("receipt_withdrawn", RATE, FIRST),
    ),
    "a target that was held": (
        lambda: _with(RATE, _estimand(target="field")),
        EVIDENCE,
        Fault("estimand_overlapping", RATE, "field"),
    ),
    "a target that stayed unknown": (
        lambda: _with(RATE, _estimand(target="density")),
        EVIDENCE,
        Fault("estimand_overlapping", RATE, "density"),
    ),
    "a coordinate that was held and unknown": (
        lambda: _with(RATE, _estimand(nuisance_coordinates=("field",))),
        EVIDENCE,
        Fault("estimand_overlapping", RATE, "field"),
    ),
    "a coordinate that was held at two values": (
        lambda: _with(
            RATE,
            _estimand(fixed_coordinates=(FixedCoordinate("q", "1"), FixedCoordinate("q", "2"))),
        ),
        EVIDENCE,
        Fault("estimand_overlapping", RATE, "q"),
    ),
    "a claim about something physical": (
        lambda: _with(TIME, lambda effect: replace(effect, claimed_reference="physical")),
        EVIDENCE,
        Fault("other_reference", TIME, SECOND),
    ),
    "a claim about a simulator from a rig": (
        lambda: _with(TIME, _resting_on(PHYSICAL)),
        [*EVIDENCE, PHYSICAL],
        Fault("other_reference", TIME, record_sha256(PHYSICAL)),
    ),
    "a claim above the weaker receipt": (
        lambda: _with(
            RATE, lambda effect: replace(effect, claimed_strength="prospective_single_vendor")
        ),
        EVIDENCE,
        Fault("strength_exceeded", RATE, FIRST),
    ),
}


@pytest.mark.parametrize("name", BROKEN)
def test_each_broken_rule_is_the_only_fault_and_stops_the_proposal(name: str) -> None:
    """Show one fault for one broken rule, and make no record."""
    draft, records, fault = BROKEN[name]
    assert proposal_faults(draft(), records) == (fault,)
    with pytest.raises(UpdateError) as caught:
        propose(draft(), records)
    assert caught.value.code == fault.code
    assert str(caught.value) == f"{fault.code}: {caught.value.detail}"
    assert fault.subject not in caught.value.detail


def test_every_fault_is_reported_in_the_order_of_the_rules() -> None:
    """List all faults at once, each once, whatever the order of the records."""
    draft = _with(RATE, _estimand(target="field"))
    draft = replace(
        draft,
        effects=tuple(replace(one, claimed_reference="physical") for one in draft.effects),
    )
    records: list[Node | Edge] = [TRANSPORT, WEAK, EDGE, disposition(SECOND, "withdrawn")]
    expected = (
        Fault("receipt_missing", RATE, FIRST),
        Fault("receipt_unused", None, record_sha256(WEAK)),
        Fault("record_unrelated", None, record_sha256(EDGE)),
        Fault("receipt_withdrawn", TIME, SECOND),
        Fault("receipt_withdrawn", RATE, SECOND),
        Fault("estimand_overlapping", RATE, "field"),
        Fault("other_reference", TIME, SECOND),
        Fault("other_reference", RATE, SECOND),
    )
    assert proposal_faults(draft, records) == expected
    assert proposal_faults(draft, records[::-1]) == expected
    with pytest.raises(UpdateError) as caught:
        propose(draft, records)
    assert caught.value.code == "receipt_missing"


def test_the_faults_of_one_rule_follow_the_quantities_and_not_the_receipts() -> None:
    """Give the first quantity the receipt with the greater digest, and list this quantity first."""
    low, high = sorted((FIRST, SECOND))
    receipts = {TIME: high, RATE: low}
    draft = replace(
        _draft(),
        effects=tuple(
            replace(one, claimed_reference="physical", receipt_sha256s=(receipts[one.quantity],))
            for one in _draft().effects
        ),
    )
    assert proposal_faults(draft, EVIDENCE) == (
        Fault("other_reference", TIME, high),
        Fault("other_reference", RATE, low),
    )


def test_a_receipt_carries_again_when_the_role_that_withdrew_it_restored_it() -> None:
    """Follow the rule of the gates for a withdrawal and its restoration."""
    restored = disposition(FIRST, "restored", "2026-12-28T11:00:00Z")
    records = [*EVIDENCE, disposition(FIRST, "withdrawn"), restored]
    assert proposal_faults(_draft(), records) == ()


def test_a_withdrawal_and_a_restoration_at_one_time_leave_no_answer() -> None:
    """Refuse to guess which of the two came later."""
    records = [*EVIDENCE, disposition(FIRST, "withdrawn"), disposition(FIRST, "restored")]
    with pytest.raises(UpdateError) as caught:
        proposal_faults(_draft(), records)
    assert caught.value.code == "duplicate_occurrence"


def test_a_record_made_by_hand_is_checked_like_a_received_one() -> None:
    """Refuse a receipt that admits nothing and still states a ceiling."""
    assert isinstance(OPEN.payload, AdmissionReceipt)
    payload = replace(OPEN.payload, ceiling=Ceiling("simulator", "feasibility"))
    with pytest.raises(UpdateError) as caught:
        proposal_faults(_draft(), [*EVIDENCE, Node(identity(GATE), payload)])
    assert caught.value.code == "field_state_mismatch"


def test_a_draft_made_by_hand_gives_no_record_that_no_reader_takes() -> None:
    """Refuse a producer that has no form of one."""
    other = ArtifactIdentity("Example Producer", "1.0.0", "a" * 40, PROPOSER)
    with pytest.raises(UpdateError) as caught:
        propose(replace(_draft(), artifact_identity=other), EVIDENCE)
    assert caught.value.code == "invalid_value"
    assert "producer_distribution" in caught.value.detail


@PROFILE
@given(st.permutations(EVIDENCE), st.deferred(lambda: st.permutations(_draft().effects)))
def test_no_order_changes_the_proposal(records: list[Node | Edge], effects: list[Effect]) -> None:
    """Make one record from one set of statements."""
    proposal, _ = propose(replace(_draft(), effects=tuple(effects)), records)
    assert proposal == propose(_draft(), EVIDENCE)[0]


def test_no_order_within_an_effect_changes_the_proposal() -> None:
    """Sort the receipts and the coordinates of an effect that was made by hand."""

    def turned(effect: Effect) -> Effect:
        estimand = replace(
            effect.estimand,
            nuisance_coordinates=effect.estimand.nuisance_coordinates[::-1],
            fixed_coordinates=effect.estimand.fixed_coordinates[::-1],
        )
        return replace(effect, receipt_sha256s=effect.receipt_sha256s[::-1], estimand=estimand)

    draft = _with(RATE, turned)
    assert draft != _draft()
    assert expected_effect(draft.effects) == expected_effect(_draft().effects)
    assert propose(draft, EVIDENCE) == propose(_draft(), EVIDENCE)


def _proposal() -> Node:
    return propose(_draft(), EVIDENCE)[0]


def _answer(**changes: Any) -> Answer:
    """Return the word of the owner that accepts the proposal, with some of it changed."""
    anchor = Anchor("external_independent", digest("clock"))
    proposed = record_sha256(_proposal())
    return replace(Answer(identity(OWNER), anchor, proposed, "accepted", OWNER), **changes)


@pytest.mark.parametrize("deferred", [False, True])
def test_the_owner_answers_an_open_proposal(deferred: bool) -> None:
    """Record the decision and join it to the proposal, also after it was deferred."""
    answer, proposal = _answer(), _proposal()
    proposed = record_sha256(proposal)
    earlier = [decision(proposed, "deferred")] if deferred else []
    node, edge = record_answer(answer, proposal, earlier)
    assert node == Node(identity(OWNER), Decision(proposed, "accepted", OWNER))
    assert (edge.artifact_identity, edge.anchor_reference) == (
        identity(OWNER),
        Anchor("external_independent", digest("clock")),
    )
    verify_edge(edge, node, proposal)


@pytest.mark.parametrize("other", [DAMPING, EDGE], ids=["a receipt", "an edge"])
def test_only_a_proposal_can_be_answered(other: Node | Edge) -> None:
    """Refuse another record in the place of the proposal."""
    with pytest.raises(UpdateError) as caught:
        record_answer(_answer(), other, [])
    assert caught.value.code == "not_a_proposal"


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"proposal_sha256": digest("other")}, "other_proposal"),
        ({"owner_role_id": PROPOSER}, "own_proposal"),
        ({"owner_role_id": "the owner"}, "invalid_value"),
    ],
)
def test_an_answer_that_may_not_be_given_is_refused(changes: dict[str, str], code: str) -> None:
    """Refuse an answer to another proposal, that of the proposer, and a role without a form."""
    with pytest.raises(UpdateError) as caught:
        record_answer(_answer(**changes), _proposal(), [])
    assert caught.value.code == code


def test_a_proposal_made_by_hand_is_checked_before_it_is_answered() -> None:
    """Refuse a proposal with a value that no record may hold, by the rule that it breaks."""
    whole = _proposal()
    assert isinstance(whole.payload, ModelUpdateProposal)
    broken = replace(whole, payload=replace(whole.payload, model=" "))
    with pytest.raises(UpdateError, match="^empty_text: ") as caught:
        record_answer(_answer(), broken, [])
    assert caught.value.code == "empty_text"


@pytest.mark.parametrize(
    "record",
    [EDGE, DAMPING, decision(digest("other"), "deferred")],
    ids=["an edge", "a receipt", "a decision about something else"],
)
def test_a_record_that_says_nothing_about_the_proposal_is_refused(record: Node | Edge) -> None:
    """Refuse an edge, a receipt and a decision about something else beside the answer."""
    with pytest.raises(UpdateError) as caught:
        record_answer(_answer(), _proposal(), [record])
    assert caught.value.code == "record_unrelated"


@pytest.mark.parametrize("said", [("accepted",), ("deferred", "rejected")])
def test_a_settled_proposal_takes_no_second_answer(said: tuple[ModelAnswer, ...]) -> None:
    """Refuse an answer after one that accepted or rejected, whatever came before."""
    proposal = _proposal()
    earlier = [decision(record_sha256(proposal), one) for one in said]
    with pytest.raises(UpdateError) as caught:
        record_answer(_answer(), proposal, earlier)
    assert caught.value.code == "answered_already"
