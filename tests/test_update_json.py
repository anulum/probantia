# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — reader of drafts and answers beside their schema
"""Compare the reader of drafts and answers with their schema at every member."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from probantia_admission.payload import ANCHOR_TIERS, Anchor, ModelAnswer

from probantia.events import CLAIM_REFERENCES, STRENGTHS
from probantia.model_update import Answer, Draft, Effect, Estimand, FixedCoordinate
from probantia.update_error import UpdateError
from probantia.update_json import MAX_DOCUMENT_BYTES, parse_answer, parse_draft
from run_documents import GONE, Place, changed, digest
from update_documents import DOCUMENTS, DRAFT, OWNER, PROPOSER, Kind, identity

REVIEWED = Path(__file__).resolve().parents[1] / "schemas/probantia.model_update.v1.schema.json"
SCHEMA = json.loads(REVIEWED.read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)


def _encode(document: Any) -> bytes:
    return json.dumps(document, ensure_ascii=False).encode()


def _parse(kind: Kind, document: Any) -> Draft | Answer:
    return (parse_draft if kind == "draft" else parse_answer)(_encode(document))


def _refusal(kind: Kind, data: bytes) -> UpdateError:
    with pytest.raises(UpdateError) as caught:
        (parse_draft if kind == "draft" else parse_answer)(data)
    return caught.value


def _places(value: Any, place: Place = ()) -> list[Place]:
    """Return the place of every member and every value of a document."""
    if isinstance(value, dict):
        return [found for name in value for found in _places(value[name], (*place, name))] + [place]
    if isinstance(value, list):
        return [found for at in range(len(value)) for found in _places(value[at], (*place, at))] + [
            place
        ]
    return [place]


def _at(document: Any, place: Place) -> Any:
    for part in place:
        document = document[part]
    return document


KINDS: tuple[Kind, ...] = ("draft", "answer")
PLACES = [(kind, place) for kind in KINDS for place in _places(DOCUMENTS[kind]) if place]
MEMBERS = [(kind, place) for kind, place in PLACES if isinstance(place[-1], str)]
OBJECTS = [
    (kind, place)
    for kind in KINDS
    for place in _places(DOCUMENTS[kind])
    if isinstance(_at(DOCUMENTS[kind], place), dict)
]


def _name(value: object) -> str:
    return ".".join(map(str, value)) or "document" if isinstance(value, tuple) else str(value)


def test_the_schema_is_valid_and_shipped() -> None:
    """Ship the reviewed schema byte for byte under the name of the documents."""
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$id"] == DRAFT["schema_id"]
    assert f"at most {MAX_DOCUMENT_BYTES} bytes" in SCHEMA["description"]
    shipped = resources.files("probantia") / "schemas/model_update.v1.schema.json"
    assert shipped.read_bytes() == REVIEWED.read_bytes()


@pytest.mark.parametrize(
    "document",
    [None, True, 1, "draft", [], [DRAFT]],
    ids=["null", "truth", "number", "text", "array", "array of a draft"],
)
def test_a_document_is_an_object(document: object) -> None:
    """Refuse every other value in its place, by the schema and by both readers."""
    assert not VALIDATOR.is_valid(document)
    assert {_refusal(kind, _encode(document)).code for kind in KINDS} == {"wrong_type"}


def test_a_draft_is_read_member_by_member() -> None:
    """Return every value of the draft."""
    draft = parse_draft(json.dumps(DRAFT, indent=2).encode())
    assert VALIDATOR.is_valid(DRAFT)
    assert draft.artifact_identity == identity(PROPOSER)
    assert draft.anchor_reference == Anchor("author_clock", digest("anchor"))
    assert (draft.model, draft.model_version) == ("edge transport", "2.1")
    assert draft.validity_window_change == "The range of the field would grow from 2 T to 3 T."
    (rate,) = (one for one in draft.effects if one.quantity == "damping rate")
    named = DRAFT["effects"][0]["receipt_sha256s"]
    assert rate == Effect(
        quantity="damping rate",
        statement="It rises by 3 to 5 percent.",
        claimed_reference="simulator",
        claimed_strength="development_comparison",
        receipt_sha256s=tuple(sorted(named)),
        estimand=Estimand(
            target="shear coefficient",
            unit="1/s",
            nuisance_coordinates=("density", "wall reflection"),
            fixed_coordinates=(FixedCoordinate("charge", "1"), FixedCoordinate("field", "2 T")),
        ),
    )
    assert len(draft.effects) == 2


@pytest.mark.parametrize("said", ["accepted", "rejected", "deferred"])
def test_an_answer_is_read_member_by_member(said: ModelAnswer) -> None:
    """Return every value of the answer, for each word that an owner can say."""
    document = changed(DOCUMENTS["answer"], ("decision",), said)
    assert VALIDATOR.is_valid(document)
    answer = _parse("answer", document)
    assert answer == Answer(identity(OWNER), None, digest("proposal"), said, OWNER)


@pytest.mark.parametrize(
    ("place", "said"),
    [
        *((("anchor_reference", "tier"), tier) for tier in ANCHOR_TIERS),
        *((("effects", 0, "claimed_reference"), reference) for reference in CLAIM_REFERENCES),
        *((("effects", 0, "claimed_strength"), strength) for strength in STRENGTHS),
    ],
)
def test_both_take_every_word_of_a_closed_list(place: Place, said: str) -> None:
    """Read each tier of an anchor, and each reference and strength of a claim."""
    document = changed(DRAFT, place, said)
    assert VALIDATOR.is_valid(document)
    draft = parse_draft(_encode(document))
    assert draft.anchor_reference is not None
    (rate,) = (one for one in draft.effects if one.quantity == "damping rate")
    assert said in (draft.anchor_reference.tier, rate.claimed_reference, rate.claimed_strength)


def test_the_order_of_a_set_says_nothing() -> None:
    """Read one draft from two files that differ in the order of their arrays."""
    other = json.loads(json.dumps(DRAFT))
    other["effects"].reverse()
    for effect in other["effects"]:
        effect["receipt_sha256s"].reverse()
        effect["estimand"]["nuisance_coordinates"].reverse()
        effect["estimand"]["fixed_coordinates"].reverse()
    assert other != DRAFT
    assert _parse("draft", other) == _parse("draft", DRAFT)


@pytest.mark.parametrize(("kind", "place"), MEMBERS, ids=_name)
def test_both_require_every_member(kind: Kind, place: Place) -> None:
    """Refuse a document that lacks any one of its members, and name the member."""
    document = changed(DOCUMENTS[kind], place, GONE)
    refusal = _refusal(kind, _encode(document))
    assert refusal.code == "missing_field"
    assert refusal.detail.endswith(f" lacks {place[-1]}")
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize(("kind", "place"), OBJECTS, ids=_name)
def test_both_refuse_a_member_that_nobody_reads(kind: Kind, place: Place) -> None:
    """Refuse an unknown member in every object, so that no statement is ignored."""
    document = changed(DOCUMENTS[kind], (*place, "remark"), "read me")
    refusal = _refusal(kind, _encode(document))
    assert refusal.code == "unexpected_field"
    assert "read me" not in refusal.detail
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize(("kind", "place"), PLACES, ids=_name)
def test_both_refuse_another_type_at_every_place(kind: Kind, place: Place) -> None:
    """Refuse a number wherever a document holds something else."""
    document = changed(DOCUMENTS[kind], place, 7)
    assert _refusal(kind, _encode(document)).code == "wrong_type"
    assert not VALIDATOR.is_valid(document)


TEXTS: list[Place] = [
    ("model",),
    ("model_version",),
    ("validity_window_change",),
    ("effects", 0, "quantity"),
    ("effects", 0, "statement"),
    ("effects", 0, "estimand", "target"),
    ("effects", 0, "estimand", "unit"),
    ("effects", 0, "estimand", "nuisance_coordinates", 0),
    ("effects", 0, "estimand", "fixed_coordinates", 0, "name"),
    ("effects", 0, "estimand", "fixed_coordinates", 0, "value"),
]
_SPACES = [*range(0x09, 0x0E), *range(0x1C, 0x21), 0x85, 0xA0, 0x1680] + [
    *range(0x2000, 0x200B),
    0x2028,
    0x2029,
    0x202F,
    0x205F,
    0x3000,
    0xFEFF,
]
BLANK = "".join(map(chr, _SPACES))


@pytest.mark.parametrize("place", TEXTS, ids=_name)
@pytest.mark.parametrize("text", ["", " ", BLANK], ids=["empty", "space", "every space"])
def test_both_refuse_a_text_that_says_nothing(place: Place, text: str) -> None:
    """Refuse an empty text and one of spaces alone, in every kind of them."""
    document = changed(DRAFT, place, text)
    assert _refusal("draft", _encode(document)).code == "invalid_value"
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize("text", [f"{BLANK}x", f"x{BLANK}", "a\nb", "\0", "–"])
def test_both_take_any_text_that_says_something(text: str) -> None:
    """Keep a text as it is, with its spaces and line feeds."""
    document = changed(DRAFT, ("model",), text)
    draft = parse_draft(_encode(document))
    assert draft.model == text
    assert VALIDATOR.is_valid(document)


#: The document, the place, its new value and the refusal; the schema refuses each as well.
WRONG: dict[str, tuple[Kind, Place, Any, str]] = {
    "another schema": ("draft", ("schema_id",), "probantia.model_update.v2", "wrong_schema"),
    "an answer for a draft": ("draft", ("record",), "answer", "invalid_value"),
    "a draft for an answer": ("answer", ("record",), "draft", "invalid_value"),
    "a word that no owner says": ("answer", ("decision",), "maybe", "invalid_value"),
    "an owner by name": ("answer", ("owner_role_id",), "the owner", "invalid_value"),
    "a proposal by name": ("answer", ("proposal_sha256",), "that one", "invalid_value"),
    "an effect without a receipt": (
        "draft",
        ("effects", 0, "receipt_sha256s"),
        [],
        "empty_set",
    ),
    "no effect": ("draft", ("effects",), [], "empty_set"),
    "a receipt by name": ("draft", ("effects", 0, "receipt_sha256s", 0), "it", "invalid_value"),
    "a receipt named twice": (
        "draft",
        ("effects", 0, "receipt_sha256s"),
        [digest("a"), digest("a")],
        "duplicate_member",
    ),
    "an effect stated twice": (
        "draft",
        ("effects", 1),
        DRAFT["effects"][0],
        "duplicate_member",
    ),
    "an unknown coordinate twice": (
        "draft",
        ("effects", 0, "estimand", "nuisance_coordinates"),
        ["density", "density"],
        "duplicate_member",
    ),
    "a held coordinate twice": (
        "draft",
        ("effects", 0, "estimand", "fixed_coordinates"),
        [{"name": "field", "value": "2 T"}, {"name": "field", "value": "2 T"}],
        "duplicate_member",
    ),
    "an unknown strength": (
        "draft",
        ("effects", 0, "claimed_strength"),
        "certain",
        "invalid_value",
    ),
    "an unknown reference": (
        "draft",
        ("effects", 0, "claimed_reference"),
        "both",
        "invalid_value",
    ),
    "a producer with a space": (
        "draft",
        ("artifact_identity", "producer_distribution"),
        "a producer",
        "invalid_value",
    ),
    "a version in words": (
        "draft",
        ("artifact_identity", "producer_version"),
        "newest",
        "invalid_value",
    ),
    "a shortened commit": (
        "answer",
        ("artifact_identity", "producer_commit_sha"),
        "abc1234",
        "invalid_value",
    ),
    "an author by name": (
        "answer",
        ("artifact_identity", "author_role_id"),
        "somebody",
        "invalid_value",
    ),
    "another form of a producer": (
        "draft",
        ("artifact_identity", "schema_id"),
        "example.identity.v1",
        "wrong_schema",
    ),
    "an unknown anchor": ("draft", ("anchor_reference", "tier"), "memory", "invalid_value"),
    "an anchor by name": (
        "draft",
        ("anchor_reference", "reference_sha256"),
        "yesterday",
        "invalid_value",
    ),
}


@pytest.mark.parametrize("name", WRONG)
def test_both_refuse_a_value_that_no_document_has(name: str) -> None:
    """Refuse in both what breaks the rule of one place."""
    kind, place, value, code = WRONG[name]
    document = changed(DOCUMENTS[kind], place, value)
    assert _refusal(kind, _encode(document)).code == code
    assert not VALIDATOR.is_valid(document)


FORMS: list[tuple[Kind, Place]] = [
    ("draft", ("artifact_identity", "producer_distribution")),
    ("draft", ("artifact_identity", "producer_version")),
    ("draft", ("artifact_identity", "producer_commit_sha")),
    ("draft", ("artifact_identity", "author_role_id")),
    ("draft", ("anchor_reference", "reference_sha256")),
    ("draft", ("effects", 0, "receipt_sha256s", 0)),
    ("answer", ("proposal_sha256",)),
    ("answer", ("owner_role_id",)),
]


@pytest.mark.parametrize(("kind", "place"), FORMS, ids=_name)
@pytest.mark.parametrize(("before", "after"), [("", "\n"), (" ", "")], ids=["line feed", "space"])
def test_both_refuse_a_name_with_something_around_it(
    kind: Kind, place: Place, before: str, after: str
) -> None:
    """Refuse a digest, a role or a producer that is right except for its first or last character."""
    document = changed(DOCUMENTS[kind], place, f"{before}{_at(DOCUMENTS[kind], place)}{after}")
    assert _refusal(kind, _encode(document)).code == "invalid_value"
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "not_json"),
        (b"[]", "wrong_type"),
        (b'{"schema_id": 1, "schema_id": 2}', "duplicate_key"),
        (b" " * (MAX_DOCUMENT_BYTES + 1), "document_too_large"),
    ],
)
def test_bytes_that_hold_no_document_are_refused(kind: Kind, data: bytes, code: str) -> None:
    """Refuse what is no strict JSON, no object, or too long."""
    assert _refusal(kind, data).code == code


def test_a_document_may_have_its_full_length() -> None:
    """Read a draft that is exactly as long as a document may be."""
    data = _encode(DRAFT)
    assert parse_draft(data + b" " * (MAX_DOCUMENT_BYTES - len(data))) == parse_draft(data)
