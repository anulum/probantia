# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the documents of a run
"""Hold the shipped JSON Schema and the readers to the same accepted and refused documents."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from importlib import resources
from pathlib import Path
from typing import Any, get_args

import pytest
from jsonschema import Draft202012Validator

from probantia.folder_image import DIFFERENCE_KINDS, DifferenceKind
from probantia.run_error import RunError
from probantia.run_json import (
    MAX_DOCUMENT_BYTES,
    parse_after,
    parse_before,
    parse_manifest,
    record_bytes,
    record_sha256,
)
from probantia.run_record import (
    ENDINGS,
    RUN_STATES,
    SHORTFALLS,
    UNREADABLE_CODES,
    After,
    Before,
    Ending,
    Manifest,
    RunState,
    Shortfall,
)
from run_documents import AFTER, BEFORE, BROKEN, GONE, SCHEMA_ID, SOUND, Place, changed, encode

ROOT = Path(__file__).resolve().parents[1]
REVIEWED = ROOT / "schemas" / f"{SCHEMA_ID}.schema.json"
SCHEMA: dict[str, Any] = json.loads(REVIEWED.read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)
PARSERS: dict[str, Callable[[bytes], Before | After | Manifest]] = {
    "before": parse_before,
    "after": parse_after,
    "manifest": parse_manifest,
}


def _objects(value: Any, place: Place = ()) -> list[Place]:
    """Return the places of the objects in a document."""
    if isinstance(value, dict):
        below = [found for name, item in value.items() for found in _objects(item, (*place, name))]
        return [place, *below]
    if isinstance(value, list):
        return [found for at, item in enumerate(value) for found in _objects(item, (*place, at))]
    return []


def _at(value: Any, place: Place) -> Any:
    for step in place:
        value = value[step]
    return value


def _refusal(kind: str, document: dict[str, Any]) -> RunError:
    with pytest.raises(RunError) as caught:
        PARSERS[kind](encode(document))
    return caught.value


PLACES = [(kind, place) for kind, document in SOUND.items() for place in _objects(document)]
MEMBERS = [(kind, (*place, name)) for kind, place in PLACES for name in _at(SOUND[kind], place)]
ITEMS = [
    (kind, (*place, at))
    for kind, place in MEMBERS
    if isinstance(held := _at(SOUND[kind], place), list)
    for at in range(len(held))
]
NUMBERS = [
    (kind, place)
    for kind, place in MEMBERS
    if type(_at(SOUND[kind], place)) is int and place[-1] != "code"
]


def _name(value: Any) -> str:
    return ".".join(map(str, value)) or "document" if isinstance(value, tuple) else str(value)


def test_the_schema_is_valid_and_shipped() -> None:
    """Ship the reviewed schema byte for byte under the name of the documents."""
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$id"] == SCHEMA_ID
    shipped = resources.files("probantia") / "schemas/run_record.v1.schema.json"
    assert shipped.read_bytes() == REVIEWED.read_bytes()


def test_the_schema_and_the_package_know_the_same_words() -> None:
    """Keep each closed list of words equal in the schema, the types and the constants."""
    definitions = SCHEMA["$defs"]
    end = definitions["final_image_witness"]["properties"]["ending"]["enum"]
    assert tuple(end) == ENDINGS == get_args(Ending.__value__)
    state = definitions["run_manifest"]["properties"]["state"]["enum"]
    assert tuple(state) == RUN_STATES == get_args(RunState.__value__)
    assert tuple(definitions["shortfall"]["enum"]) == SHORTFALLS == get_args(Shortfall.__value__)
    kinds = definitions["difference"]["properties"]["kind"]["enum"]
    assert tuple(kinds) == DIFFERENCE_KINDS == get_args(DifferenceKind.__value__)
    assert tuple(definitions["unreadable"]["properties"]["code"]["enum"]) == UNREADABLE_CODES


@pytest.mark.parametrize("kind", SOUND)
def test_both_accept_a_sound_document(kind: str) -> None:
    """Read what the schema accepts, and write it back to the same bytes."""
    data = encode(SOUND[kind])
    record = PARSERS[kind](data)
    assert VALIDATOR.is_valid(SOUND[kind])
    assert record_bytes(record) == data
    assert record_sha256(record) == hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize(
    ("ending", "code"),
    [
        ("exited", 255),
        ("signalled", 1),
        ("signalled", 64),
        ("time_limit", None),
        ("output_limit", None),
        ("not_started", None),
        ("unobserved", None),
    ],
)
def test_both_accept_every_ending_with_its_code(ending: str, code: int | None) -> None:
    """Take the code of each ending up to its last value."""
    document = {**AFTER, "ending": ending, "code": code}
    assert parse_after(encode(document)).code == code
    assert VALIDATOR.is_valid(document)


def test_both_accept_a_program_that_its_caller_starts() -> None:
    """Take a plan that names no harness, and refuse one that is silent about it."""
    document = changed(BEFORE, ("plan", "harness"), None)
    assert parse_before(encode(document)).plan.harness is None
    assert VALIDATOR.is_valid(document)


@pytest.mark.parametrize("code", [0, 65])
def test_both_refuse_a_signal_that_does_not_exist(code: int) -> None:
    """Refuse the numbers beside the signals of Linux."""
    document = {**AFTER, "ending": "signalled", "code": code}
    assert _refusal("after", document).code == "invalid_value"
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize("name", ["..a", "a..", ".a", "...", "a/.b", "a b\n", "ž", "-", "..\n"])
def test_both_accept_an_unusual_path(name: str) -> None:
    """Take every name that a file can have, also when it resembles a way up."""
    document = changed(BEFORE, ("plan", "expected_files"), [name])
    assert parse_before(encode(document)).plan.expected_files == (name,)
    assert VALIDATOR.is_valid(document)


@pytest.mark.parametrize("name", BROKEN)
def test_both_refuse_a_broken_document(name: str) -> None:
    """Refuse in both what breaks a rule of one place, and leave the rest to the reader."""
    kind, place, value, code, by_schema = BROKEN[name]
    document = changed(SOUND[kind], place, value)
    assert _refusal(kind, document).code == code
    assert VALIDATOR.is_valid(document) != by_schema


@pytest.mark.parametrize(("kind", "place"), MEMBERS, ids=_name)
def test_both_require_every_member(kind: str, place: Place) -> None:
    """Refuse a document that lacks any one of its members, and name the member."""
    document = changed(SOUND[kind], place, GONE)
    refusal = _refusal(kind, document)
    assert not VALIDATOR.is_valid(document)
    if place[-1] == "code" and len(place) > 1:  # what is left has the members of no refusal
        assert refusal.code in {"missing_field", "wrong_type"}
    else:
        assert refusal.code == "missing_field"
        assert refusal.detail.endswith(f" lacks {place[-1]}")


@pytest.mark.parametrize(("kind", "place"), PLACES, ids=_name)
def test_both_refuse_a_further_member(kind: str, place: Place) -> None:
    """Refuse a member that the form does not know, at every depth, and never repeat it."""
    document = changed(SOUND[kind], (*place, "remark"), "It went well.")
    refusal = _refusal(kind, document)
    assert (refusal.code, "went" in str(refusal)) == ("unexpected_field", False)
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize(("kind", "place"), [*MEMBERS, *ITEMS], ids=_name)
@pytest.mark.parametrize("value", [7, [], {}, True, None, "a planted sentence"])
def test_both_give_one_answer_to_another_type(kind: str, place: Place, value: Any) -> None:
    """Give one answer in both to a value of another type, and never repeat the value."""
    document = changed(SOUND[kind], place, value)
    if VALIDATOR.is_valid(document):
        try:
            PARSERS[kind](encode(document))
        except RunError as error:
            assert error.code == "invalid_value"
    else:
        assert "planted" not in str(_refusal(kind, document))


@pytest.mark.parametrize(("kind", "place"), NUMBERS, ids=_name)
def test_both_keep_the_bounds_of_a_number(kind: str, place: Place) -> None:
    """Take the least and the greatest exact number, and refuse in both the numbers beside them."""
    least = 1 if place[-1] == "seconds" else 0
    for inside in (least, 2**53 - 1):
        assert VALIDATOR.is_valid(changed(SOUND[kind], place, inside))
    for outside, code in ((least - 1, "invalid_value"), (2**53, "integer_out_of_range")):
        document = changed(SOUND[kind], place, outside)
        assert _refusal(kind, document).code == code
        assert not VALIDATOR.is_valid(document)


def test_both_refuse_a_signal_without_its_number() -> None:
    """Refuse a signal that nobody named."""
    document = {**AFTER, "ending": "signalled", "code": None}
    assert _refusal("after", document).code == "wrong_type"
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize("value", [7, [], True, None, "a planted sentence"])
def test_both_refuse_a_document_that_is_no_object(value: Any) -> None:
    """Refuse a whole document of another type."""
    for parse in PARSERS.values():
        with pytest.raises(RunError) as caught:
            parse(encode(value))
        assert caught.value.code == "wrong_type"
    assert not VALIDATOR.is_valid(value)


@pytest.mark.parametrize("kind", SOUND)
def test_a_document_of_another_kind_is_refused(kind: str) -> None:
    """Refuse each document where another one belongs."""
    for name in SOUND.keys() - {kind}:
        assert _refusal(kind, SOUND[name]).code == "wrong_schema"


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (encode(BEFORE) + b"\n", "not_canonical"),
        (json.dumps(BEFORE, sort_keys=True).encode(), "not_canonical"),
        (encode(BEFORE).replace(b"Z", b"\\u005a", 1), "not_canonical"),
        (b"{", "not_json"),
        (b"[]", "wrong_type"),
        (b" " * (MAX_DOCUMENT_BYTES + 1), "document_too_large"),
        (b" " * MAX_DOCUMENT_BYTES, "not_json"),
    ],
    ids=["line feed", "spaces", "escape", "no document", "array", "too large", "largest"],
)
def test_only_the_one_form_is_read(data: bytes, code: str) -> None:
    """Refuse the same statements in other bytes, and what is no document at all."""
    with pytest.raises(RunError, match=re.escape(code)) as caught:
        parse_before(data)
    assert caught.value.code == code
