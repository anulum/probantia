# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — drafts of model changes and answers to them as documents
"""Read a draft or an answer from strict JSON.

Both documents have the schema ``probantia.model_update.v1``, and their member ``record`` says which
one it is. The identity of the producer and the anchor have the form that the records of
:mod:`probantia_admission.record` give them, and that package judges them.

Examples
--------
>>> parse_answer(b"[]")
Traceback (most recent call last):
...
probantia.update_error.UpdateError: wrong_type: answer must be an object
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal

from probantia_admission.payload import (
    ANCHOR_TIERS,
    Anchor,
    Decision,
    ModelAnswer,
    RecordError,
)
from probantia_admission.record import ArtifactIdentity, Edge, Node, record_bytes

from probantia._closed_object import Members, digest, matching
from probantia._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia.events import CLAIM_REFERENCES, STRENGTHS, EventError
from probantia.model_update import Answer, Draft, Effect, Estimand, FixedCoordinate
from probantia.update_error import UpdateError

__all__ = ["parse_answer", "parse_draft"]

SCHEMA_ID = "probantia.model_update.v1"
#: The most bytes that a document may have. Heavier content travels by digest.
MAX_DOCUMENT_BYTES = 1 << 20

_BLANK = (
    "\\t\\n\\v\\f\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a"
    "\\u2028\\u2029\\u202f\\u205f\\u3000\\ufeff"
)
_SOME_TEXT = re.compile(rf"[{_BLANK}]*[^{_BLANK}](?s:.*)")
_ANSWERS: tuple[ModelAnswer, ...] = ("accepted", "rejected", "deferred")
_NO_RECORD = "0" * 64


def _text(value: JsonValue, where: str) -> str:
    """Return a string that is not blank."""
    return matching(value, where, _SOME_TEXT)


def _identity(value: JsonValue, where: str) -> ArtifactIdentity:
    members = Members(value, where)
    identity = ArtifactIdentity(
        producer_distribution=members.part("producer_distribution", _text),
        producer_version=members.part("producer_version", _text),
        producer_commit_sha=members.part("producer_commit_sha", _text),
        author_role_id=members.part("author_role_id", _text),
        schema_id=members.part("schema_id", _text),
    )
    members.close()
    return identity


def _anchor(value: JsonValue, where: str) -> Anchor:
    members = Members(value, where)
    anchor = Anchor(members.choice("tier", ANCHOR_TIERS), members.part("reference_sha256", digest))
    members.close()
    return anchor


def _fixed(value: JsonValue, where: str) -> FixedCoordinate:
    members = Members(value, where)
    fixed = FixedCoordinate(members.part("name", _text), members.part("value", _text))
    members.close()
    return fixed


def _estimand(value: JsonValue, where: str) -> Estimand:
    members = Members(value, where)
    estimand = Estimand(
        target=members.part("target", _text),
        unit=members.part("unit", _text),
        nuisance_coordinates=members.set_of("nuisance_coordinates", _text),
        fixed_coordinates=members.set_of("fixed_coordinates", _fixed),
    )
    members.close()
    return estimand


def _effect(value: JsonValue, where: str) -> Effect:
    members = Members(value, where)
    effect = Effect(
        quantity=members.part("quantity", _text),
        statement=members.part("statement", _text),
        claimed_reference=members.choice("claimed_reference", CLAIM_REFERENCES),
        claimed_strength=members.choice("claimed_strength", STRENGTHS),
        receipt_sha256s=members.set_of("receipt_sha256s", digest, minimum=1),
        estimand=members.part("estimand", _estimand),
    )
    members.close()
    return effect


def _draft(members: Members) -> Draft:
    return Draft(
        artifact_identity=members.part("artifact_identity", _identity),
        anchor_reference=members.maybe("anchor_reference", _anchor),
        model=members.part("model", _text),
        model_version=members.part("model_version", _text),
        validity_window_change=members.part("validity_window_change", _text),
        effects=members.set_of("effects", _effect, minimum=1),
    )


def _answer(members: Members) -> Answer:
    answer = Answer(
        artifact_identity=members.part("artifact_identity", _identity),
        anchor_reference=members.maybe("anchor_reference", _anchor),
        proposal_sha256=members.part("proposal_sha256", digest),
        decision=members.choice("decision", _ANSWERS),
        owner_role_id=members.part("owner_role_id", _text),
    )
    payload = Decision(answer.proposal_sha256, answer.decision, answer.owner_role_id)
    record_bytes(Node(answer.artifact_identity, payload))  # the role has the form of a record
    return answer


def _parsed[D: (Draft, Answer)](
    data: bytes, name: Literal["answer", "draft"], read: Callable[[Members], D]
) -> D:
    try:
        members = Members(parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES), name)
        if members.part("schema_id", _text) != SCHEMA_ID:
            raise UpdateError("wrong_schema", f"{name}.schema_id names another schema")
        members.choice("record", (name,))
        document = read(members)
        members.close()
        # A record judges the producer, which it shares with the document.
        record_bytes(Edge(document.artifact_identity, "decides", _NO_RECORD, "1" * 64, None))
    except (EventError, RecordError, StrictJsonError) as error:
        raise UpdateError(error.code, error.detail) from None
    return document


def parse_draft(data: bytes) -> Draft:
    """Read the draft of a proposed model change.

    Parameters
    ----------
    data : bytes
        The document. Its sets may stand in any order.

    Returns
    -------
    Draft
        The draft. Whether its evidence carries it is asked by
        :func:`probantia.model_update.proposal_faults`.

    Notes
    -----
    A document of another form raises ``UpdateError`` with the place and the rule.
    """
    return _parsed(data, "draft", _draft)


def parse_answer(data: bytes) -> Answer:
    """Read the answer to a proposal.

    Parameters
    ----------
    data : bytes
        The document.

    Returns
    -------
    Answer
        The answer. Whether it may be given is asked by
        :func:`probantia.model_update.record_answer`.

    Notes
    -----
    A document of another form raises ``UpdateError`` with the place and the rule.
    """
    return _parsed(data, "answer", _answer)
