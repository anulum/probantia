# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the order of a run
"""Compare the reader of an order with its schema at every member, and read sound orders."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir
from jsonschema import Draft202012Validator

from order_documents import BROKEN, GONE, ORDER, changed
from probantia.run_error import RunError
from probantia.run_order import (
    MAX_ORDER_BYTES,
    FilePlace,
    OrderedFolder,
    RunOrder,
    parse_order,
)
from probantia.run_record import Bounds, Need, Variable

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run.
PROFILE = settings(database=None, deadline=None)
REVIEWED = Path(__file__).resolve().parents[1] / "schemas/probantia.run_order.v1.schema.json"
SCHEMA = json.loads(REVIEWED.read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)

type Place = tuple[str | int, ...]


def _encode(document: Any) -> bytes:
    return json.dumps(document, ensure_ascii=False).encode()


def _refusal(data: bytes) -> RunError:
    with pytest.raises(RunError) as caught:
        parse_order(data)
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


PLACES = [place for place in _places(ORDER) if place]
MEMBERS = [place for place in PLACES if isinstance(place[-1], str)]
OBJECTS = [(), ("bounds",), ("need",), ("environment", 0), ("reads", 1), ("frame",), ("release",)]

#: What the schema cannot see: a variable out of order, and a frame whose folder is not read.
LEFT_TO_THE_READER: list[tuple[Place, Any]] = [(("environment", 1, "name"), "/a"), (("reads",), [])]


def _name(place: object) -> str:
    return ".".join(map(str, place)) or "order" if isinstance(place, tuple) else str(place)


def test_the_schema_is_valid_and_shipped() -> None:
    """Ship the reviewed schema byte for byte under the name of the order."""
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$id"] == ORDER["schema_id"]
    shipped = resources.files("probantia") / "schemas/run_order.v1.schema.json"
    assert shipped.read_bytes() == REVIEWED.read_bytes()


def test_an_order_is_read_member_by_member() -> None:
    """Return every value, and say where the files of the order lie."""
    assert VALIDATOR.is_valid(ORDER)
    order = parse_order(json.dumps(ORDER, indent=2).encode())
    assert order == RunOrder(
        attempt_id="run-1",
        command=("/tools/step", "", "--days=1"),
        environment=(Variable("LANG", "C.UTF-8"), Variable("SEED", "")),
        bounds=Bounds(60, 4096),
        expected_files=("day/sum.txt", "sum.txt"),
        need=Need(2, 1024, 1024, True),
        harness="isolated-step",
        host="host-a",
        reads=(
            OrderedFolder("data", Path("/data")),
            OrderedFolder("protocol", Path("/protocol v1")),
        ),
        frame=FilePlace("protocol", "frames/frame.json"),
        release=FilePlace("protocol", "release.json"),
    )
    assert order.folders() == {"data": Path("/data"), "protocol": Path("/protocol v1")}
    assert order.place(order.frame) == Path("/protocol v1/frames/frame.json")


@pytest.mark.parametrize(
    ("place", "value"),
    [
        (("release",), None),
        (("harness",), "Step_2.x"),
        (("bounds", "seconds"), 366 * 24 * 3600),
        (("bounds", "output_bytes"), 0),
        (("need", "memory_bytes"), 2**53 - 1),
        (("environment",), []),
        (("expected_files",), []),
        (("reads", 0, "path"), "/"),
        (("reads", 0, "path"), "/a\nb"),
    ],
)
def test_both_accept_what_an_order_may_say(place: Place, value: Any) -> None:
    """Take either end of a range, an empty list, no release and any name of a harness."""
    document = changed(ORDER, place, value)
    assert parse_order(_encode(document))
    assert VALIDATOR.is_valid(document)


@pytest.mark.parametrize("name", BROKEN)
def test_both_refuse_a_broken_order(name: str) -> None:
    """Refuse in both what breaks a rule of one place, and leave the rest to the reader."""
    place, value, code, by_schema = BROKEN[name]
    document = changed(ORDER, place, value)
    assert _refusal(_encode(document)).code == code
    assert VALIDATOR.is_valid(document) != by_schema


@pytest.mark.parametrize("place", MEMBERS, ids=_name)
def test_both_require_every_member(place: Place) -> None:
    """Refuse an order that lacks any one of its members, and name the member."""
    document = changed(ORDER, place, GONE)
    refusal = _refusal(_encode(document))
    assert refusal.code == "missing_field"
    assert refusal.detail.endswith(f" lacks {place[-1]}")
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize("place", OBJECTS, ids=_name)
def test_both_refuse_a_member_that_nobody_knows(place: Place) -> None:
    """Refuse one member more in every object."""
    document = changed(ORDER, (*place, "note"), "a")
    assert _refusal(_encode(document)).code == "unexpected_field"
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize("place", PLACES, ids=_name)
@pytest.mark.parametrize("value", [None, True, 1, "/a", [], {}], ids=str)
def test_both_give_one_answer_to_every_type(place: Place, value: Any) -> None:
    """Take or refuse a value of every type at every place in both."""
    document = changed(ORDER, place, value)
    try:
        parse_order(_encode(document))
        code = "read"
    except RunError as error:
        code = error.code
    left = (place, value) in LEFT_TO_THE_READER
    assert VALIDATOR.is_valid(document) == (code == "read" or left)
    assert not left or code == "invalid_value"


@pytest.mark.parametrize("document", [None, True, 1, "/a", []], ids=str)
def test_both_refuse_a_document_that_is_no_object(document: Any) -> None:
    """Take nothing but an object for an order."""
    assert _refusal(_encode(document)).code == "wrong_type"
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "not_json"),
        (b"[]", "wrong_type"),
        (b'{"schema_id": 1, "schema_id": 2}', "duplicate_key"),
        (b" " * (MAX_ORDER_BYTES + 1), "document_too_large"),
    ],
)
def test_what_is_no_strict_document_is_refused(data: bytes, code: str) -> None:
    """Hand on the refusal of the strict reader."""
    assert _refusal(data).code == code


@PROFILE
@given(st.binary(max_size=200))
def test_no_input_breaks_the_reader(data: bytes) -> None:
    """Answer any bytes with an order or with a refusal."""
    try:
        parse_order(data)
    except RunError as error:
        assert str(error)
