# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — a proposed model change and the answer of its domain
"""Turn a draft into a proposal that its evidence carries, and the answer of a domain into a record.

A proposal rests on receipts of admitted evidence. Each effect that it expects names the receipts
behind it and what was estimated: the target, its unit, the coordinates that stayed unknown and
those that were held, with their values. :func:`proposal_faults` lists everything that stands
between a draft and its proposal, and :func:`propose` makes the record only when nothing does.

Only the domain that owns the model answers. :func:`record_answer` refuses the role that proposed,
and a further answer after one that settled the proposal. Nothing here changes a model, and nothing
here can tell whether an effect is real.

Examples
--------
>>> estimand = Estimand("coupling", "1/s", ("noise",), (FixedCoordinate("field", "2 T"),))
>>> effect = Effect("decay rate", "It rises.", "simulator", "feasibility", ("0" * 64,), estimand)
>>> print(expected_effect([effect]))
"decay rate": "It rises."
  estimated: "coupling" in "1/s"; fixed: "field" at "2 T"; unknown: "noise"
  claimed: feasibility, simulator
  receipts: 0000000000000000000000000000000000000000000000000000000000000000
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass

from probantia_admission.payload import (
    AdmissionReceipt,
    Anchor,
    Decision,
    Disposition,
    ModelAnswer,
    ModelUpdateProposal,
    RecordError,
)
from probantia_admission.record import ArtifactIdentity, Edge, Node, record_sha256
from probantia_admission.submission import AuthoredDisposition, current_state

from probantia.events import STRENGTHS, ClaimReference, Strength
from probantia.update_error import FaultCode, UpdateError

__all__ = [
    "Answer",
    "Draft",
    "Effect",
    "Estimand",
    "Fault",
    "FixedCoordinate",
    "expected_effect",
    "proposal_faults",
    "propose",
    "record_answer",
]

#: Every disposition that was handed over counts, also one that takes effect later.
_END_OF_TIME = "9999-12-31T23:59:59Z"
_RULES: dict[FaultCode, str] = {
    "receipt_missing": "an effect names a receipt that was not handed over",
    "receipt_unused": "no effect names a receipt that was handed over",
    "record_unrelated": "a record is neither a receipt nor about a named one",
    "quantity_repeated": "two effects are about one quantity",
    "receipt_not_admitted": "a receipt admits nothing",
    "receipt_withdrawn": "a receipt was withdrawn or replaced",
    "estimand_overlapping": "a coordinate has two places in one estimand",
    "other_reference": "a claim and its receipt are about different things",
    "strength_exceeded": "a claim is stronger than its receipt allows",
}


@dataclass(frozen=True, slots=True)
class FixedCoordinate:
    """A coordinate that was held, and the value at which it was held."""

    name: str
    value: str


@dataclass(frozen=True, slots=True)
class Estimand:
    """What an estimate is about, and under which conditions.

    Attributes
    ----------
    target : str
        The coordinate or the contrast that was estimated.
    unit : str
        The unit or the declared scale of the target.
    nuisance_coordinates : tuple[str, ...]
        The coordinates that stayed unknown while the target was estimated.
    fixed_coordinates : tuple[FixedCoordinate, ...]
        The coordinates that were held.
    """

    target: str
    unit: str
    nuisance_coordinates: tuple[str, ...]
    fixed_coordinates: tuple[FixedCoordinate, ...]


@dataclass(frozen=True, slots=True)
class Effect:
    """One expected effect of the change, with the claim that it makes.

    Attributes
    ----------
    quantity : str
        The quantity of the model that is expected to change.
    statement : str
        What is expected of it, in words.
    claimed_reference : ClaimReference
        Whether the claim is about a simulator or about something physical.
    claimed_strength : Strength
        The strength that the proposal claims.
    receipt_sha256s : tuple[str, ...]
        The identities of the receipts behind the claim, at least one.
    estimand : Estimand
        What was estimated.
    """

    quantity: str
    statement: str
    claimed_reference: ClaimReference
    claimed_strength: Strength
    receipt_sha256s: tuple[str, ...]
    estimand: Estimand


@dataclass(frozen=True, slots=True)
class Draft:
    """What somebody wants to propose to the owner of a model.

    Attributes
    ----------
    artifact_identity : ArtifactIdentity
        The producer of the records. Its role is the one that proposes.
    anchor_reference : Anchor | None
        A point in an ordering that is older than the records, for their edges.
    model : str
        The model that should change.
    model_version : str
        The version that the change starts from.
    validity_window_change : str
        How the range in which the model is valid would change, in words.
    effects : tuple[Effect, ...]
        The expected effects, at least one, each for a quantity of its own.
    """

    artifact_identity: ArtifactIdentity
    anchor_reference: Anchor | None
    model: str
    model_version: str
    validity_window_change: str
    effects: tuple[Effect, ...]


@dataclass(frozen=True, slots=True)
class Answer:
    """What the owner of a model answers to a proposal.

    Attributes
    ----------
    artifact_identity : ArtifactIdentity
        The producer of the records of the answer.
    anchor_reference : Anchor | None
        A point in an ordering that is older than the records, for the edge.
    proposal_sha256 : str
        The identity of the proposal.
    decision : ModelAnswer
        ``accepted``, ``rejected`` or ``deferred``.
    owner_role_id : str
        The role that owns the model and answers.
    """

    artifact_identity: ArtifactIdentity
    anchor_reference: Anchor | None
    proposal_sha256: str
    decision: ModelAnswer
    owner_role_id: str


@dataclass(frozen=True, slots=True)
class Fault:
    """One thing that stands between a draft and its proposal.

    Attributes
    ----------
    code : FaultCode
        The rule.
    quantity : str | None
        The quantity of the effect that breaks it, when it is one effect.
    subject : str
        The identity of the record, or the name of the coordinate or quantity in question.
    """

    code: FaultCode
    quantity: str | None
    subject: str


@dataclass(frozen=True, slots=True)
class _Evidence:
    """The records that were handed over, by what they are."""

    receipts: dict[str, AdmissionReceipt]
    dispositions: dict[str, AuthoredDisposition]
    others: tuple[str, ...]


def _sorted_out(records: Iterable[Node | Edge]) -> _Evidence:
    receipts: dict[str, AdmissionReceipt] = {}
    dispositions: dict[str, AuthoredDisposition] = {}
    others: list[str] = []
    for record in records:
        sha256 = record_sha256(record)
        payload = record.payload if isinstance(record, Node) else None
        if isinstance(payload, AdmissionReceipt):
            receipts[sha256] = payload
        elif isinstance(payload, Disposition):
            role = record.artifact_identity.author_role_id
            dispositions[sha256] = AuthoredDisposition(payload, role)
        else:
            others.append(sha256)
    return _Evidence(receipts, dispositions, tuple(others))


def _coordinates(estimand: Estimand) -> Iterator[str]:
    """Return the name of each coordinate as often as it has a place."""
    yield estimand.target
    yield from estimand.nuisance_coordinates
    yield from (one.name for one in estimand.fixed_coordinates)


def _claim_faults(effect: Effect, evidence: _Evidence) -> Iterator[Fault]:
    """Hold one effect against each of its receipts that was handed over."""
    authored = list(evidence.dispositions.values())
    for sha256 in effect.receipt_sha256s:
        if sha256 not in evidence.receipts:
            continue
        ceiling = evidence.receipts[sha256].ceiling
        if ceiling is None:
            yield Fault("receipt_not_admitted", effect.quantity, sha256)
            continue
        if current_state(sha256, authored, _END_OF_TIME) in ("withdrawn", "superseded"):
            yield Fault("receipt_withdrawn", effect.quantity, sha256)
        if ceiling.reference != effect.claimed_reference:
            yield Fault("other_reference", effect.quantity, sha256)
        if STRENGTHS.index(effect.claimed_strength) > STRENGTHS.index(ceiling.strength):
            yield Fault("strength_exceeded", effect.quantity, sha256)


def _record_faults(named: set[str], evidence: _Evidence) -> Iterator[Fault]:
    """Return each record that was handed over although no effect needs it."""
    for sha256 in evidence.receipts.keys() - named:
        yield Fault("receipt_unused", None, sha256)
    for sha256 in evidence.others:
        yield Fault("record_unrelated", None, sha256)
    for sha256, one in evidence.dispositions.items():
        if one.disposition.target_artifact_sha256 not in named:
            yield Fault("record_unrelated", None, sha256)


def _effect_faults(effect: Effect, evidence: _Evidence) -> Iterator[Fault]:
    """Hold one effect against the rules that ask about nothing but this effect and its evidence."""
    for sha256 in effect.receipt_sha256s:
        if sha256 not in evidence.receipts:
            yield Fault("receipt_missing", effect.quantity, sha256)
    for name, places in Counter(_coordinates(effect.estimand)).items():
        if places > 1:
            yield Fault("estimand_overlapping", effect.quantity, name)
    yield from _claim_faults(effect, evidence)


def _faults(draft: Draft, records: Iterable[Node | Edge]) -> Iterator[Fault]:
    evidence = _sorted_out(records)
    named = {sha256 for effect in draft.effects for sha256 in effect.receipt_sha256s}
    yield from _record_faults(named, evidence)
    for quantity, effects in Counter(effect.quantity for effect in draft.effects).items():
        if effects > 1:
            yield Fault("quantity_repeated", quantity, quantity)
    for effect in draft.effects:
        yield from _effect_faults(effect, evidence)


def proposal_faults(draft: Draft, records: Iterable[Node | Edge]) -> tuple[Fault, ...]:
    """Return everything that stands between a draft and its proposal.

    Parameters
    ----------
    draft : Draft
        The draft.
    records : Iterable[Node | Edge]
        The receipts that the effects name, and every known disposition of one of them.

    Returns
    -------
    tuple[Fault, ...]
        The faults in the order of the rules, then of the quantities and the subjects. Empty when
        the evidence carries the proposal. Whether a disposition is missing among the records
        cannot be seen from them.

    Raises
    ------
    UpdateError
        When a record made by hand is none, or when a withdrawal and a restoration of one receipt
        have one time, so that its state is not known.
    """
    order = list(_RULES)
    try:
        found = set(_faults(draft, records))
    except RecordError as error:
        raise UpdateError(error.code, error.detail) from None
    key = [(order.index(one.code), one.quantity or "", one.subject, one) for one in found]
    return tuple(entry[-1] for entry in sorted(key, key=lambda entry: entry[:-1]))


def _identity(record: Node | Edge) -> str:
    """Return the digest of a record, or refuse one made by hand that no record may be."""
    try:
        return record_sha256(record)
    except RecordError as error:
        raise UpdateError(error.code, error.detail) from None


def _quoted(text: str) -> str:
    """Return a text in quotation marks that nothing in it can end."""
    return json.dumps(text, ensure_ascii=False)


def _listed(names: Iterable[str]) -> str:
    return ", ".join(names) or "nothing"


def expected_effect(effects: Iterable[Effect]) -> str:
    """Return the effects as the text that a proposal carries.

    Parameters
    ----------
    effects : Iterable[Effect]
        The effects, in any order.

    Returns
    -------
    str
        Four lines for each effect, in the order of the quantities. What somebody wrote stands in
        quotation marks, so no text can pass for a condition. Conditions that do not exist are
        written as ``nothing``, never left out.
    """
    lines: list[str] = []
    for effect in sorted(effects, key=lambda one: one.quantity):
        estimand = effect.estimand
        fixed = sorted((one.name, one.value) for one in estimand.fixed_coordinates)
        held = _listed(f"{_quoted(name)} at {_quoted(value)}" for name, value in fixed)
        unknown = _listed(_quoted(name) for name in sorted(estimand.nuisance_coordinates))
        lines += [
            f"{_quoted(effect.quantity)}: {_quoted(effect.statement)}",
            f"  estimated: {_quoted(estimand.target)} in {_quoted(estimand.unit)}; "
            f"fixed: {held}; unknown: {unknown}",
            f"  claimed: {effect.claimed_strength}, {effect.claimed_reference}",
            f"  receipts: {_listed(sorted(effect.receipt_sha256s))}",
        ]
    return "\n".join(lines)


def propose(draft: Draft, records: Sequence[Node | Edge]) -> tuple[Node, tuple[Edge, ...]]:
    """Make the proposal of a draft that its evidence carries.

    Parameters
    ----------
    draft : Draft
        The draft.
    records : Sequence[Node | Edge]
        What :func:`proposal_faults` takes.

    Returns
    -------
    tuple[Node, tuple[Edge, ...]]
        The proposal, and its edge to each receipt in the order of their identities.

    Raises
    ------
    UpdateError
        The first of the faults, or a value that no record may hold.
    """
    faults = proposal_faults(draft, records)
    if faults:
        raise UpdateError(faults[0].code, _RULES[faults[0].code])
    receipts = sorted({one for effect in draft.effects for one in effect.receipt_sha256s})
    payload = ModelUpdateProposal(
        model=draft.model,
        model_version=draft.model_version,
        admitted_receipt_sha256s=tuple(receipts),
        expected_effect=expected_effect(draft.effects),
        validity_window_change=draft.validity_window_change,
    )
    proposal = Node(draft.artifact_identity, payload)
    sha256 = _identity(proposal)
    edges = (
        Edge(draft.artifact_identity, "proposes", sha256, receipt, draft.anchor_reference)
        for receipt in receipts
    )
    return proposal, tuple(edges)


def record_answer(
    answer: Answer, proposal: Node | Edge, earlier: Iterable[Node | Edge] = ()
) -> tuple[Node, Edge]:
    """Make the record of the answer to a proposal.

    Parameters
    ----------
    answer : Answer
        The answer.
    proposal : Node | Edge
        The record of the proposal.
    earlier : Iterable[Node | Edge]
        Every known decision about the proposal. Whether one is missing cannot be seen here.

    Returns
    -------
    tuple[Node, Edge]
        The decision, and its edge to the proposal.

    Raises
    ------
    UpdateError
        ``not_a_proposal`` for another record in its place, ``other_proposal`` when the answer
        names another one, ``own_proposal`` when the role that proposed answers,
        ``record_unrelated`` for an earlier record that is no decision about the proposal, and
        ``answered_already`` after an answer that settled it. A deferred proposal stays open. A
        proposal or an answer with a value that no record may hold has the code of that rule.
    """
    if not isinstance(proposal, Node) or not isinstance(proposal.payload, ModelUpdateProposal):
        raise UpdateError("not_a_proposal", "the record proposes no change of a model")
    if _identity(proposal) != answer.proposal_sha256:
        raise UpdateError("other_proposal", "the answer names another proposal")
    if proposal.artifact_identity.author_role_id == answer.owner_role_id:
        raise UpdateError("own_proposal", "the role that proposed cannot answer")
    for record in earlier:
        said = record.payload if isinstance(record, Node) else None
        if not isinstance(said, Decision) or said.proposal_sha256 != answer.proposal_sha256:
            raise UpdateError("record_unrelated", "a record is no decision about the proposal")
        if said.decision != "deferred":
            raise UpdateError("answered_already", "the proposal was accepted or rejected before")
    payload = Decision(answer.proposal_sha256, answer.decision, answer.owner_role_id)
    decision = Node(answer.artifact_identity, payload)
    edge = Edge(
        answer.artifact_identity,
        "decides",
        _identity(decision),
        answer.proposal_sha256,
        answer.anchor_reference,
    )
    return decision, edge
