# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — schema of the spend documents
"""Hold the shipped JSON Schema and the reader to the same accepted and refused documents."""

from __future__ import annotations

import json
import re
from importlib import resources
from pathlib import Path
from typing import Any, get_args

import pytest
from jsonschema import Draft202012Validator

from probantia.spend import FindingCode
from probantia.spend_entry import MISSING_REASONS
from probantia.spend_error import SpendCode, SpendError
from probantia.spend_record import parse_entry, parse_ledger
from spend_documents import BROKEN, FULL, GONE, SCHEMA_ID, SOUND, changed, encode

ROOT = Path(__file__).resolve().parents[1]
REVIEWED = ROOT / "schemas" / f"{SCHEMA_ID}.schema.json"
SCHEMA: dict[str, Any] = json.loads(REVIEWED.read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)


def _objects(value: Any, place: tuple[str | int, ...] = ()) -> list[tuple[str | int, ...]]:
    """Return the places of the objects in a document."""
    if isinstance(value, dict):
        below = [found for name, item in value.items() for found in _objects(item, (*place, name))]
        return [place, *below]
    if isinstance(value, list):
        return [found for at, item in enumerate(value) for found in _objects(item, (*place, at))]
    return []


def _at(value: Any, place: tuple[str | int, ...]) -> Any:
    for step in place:
        value = value[step]
    return value


def _refusal(document: dict[str, Any]) -> SpendError:
    with pytest.raises(SpendError) as caught:
        parse_ledger(encode(document))
    return caught.value


def _first(places: list[tuple[str | int, ...]]) -> list[tuple[str | int, ...]]:
    """Return the first place of each path, whose positions in arrays do not count."""
    paths = {tuple(step for step in at if isinstance(step, str)): at for at in reversed(places)}
    return sorted(paths.values(), key=str)


PLACES = _first(_objects(FULL))
_FIRST = ("entries", 0, "measured", 0)
_STATED, _STATED_PLACE = ("statement", "attempts", 0), "ledger.statement.attempts[0]"
MEMBERS = [(*place, name) for place in PLACES for name in _at(FULL, place)]


def test_the_schema_is_valid_and_shipped() -> None:
    """Ship the reviewed schema byte for byte under the name of the documents."""
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$id"] == SCHEMA_ID
    shipped = resources.files("probantia") / "schemas/spend_entry.v1.schema.json"
    assert shipped.read_bytes() == REVIEWED.read_bytes()


@pytest.mark.parametrize("document", SOUND.values(), ids=SOUND)
def test_both_accept_a_sound_document(document: dict[str, Any]) -> None:
    """Read what the schema accepts."""
    assert VALIDATOR.is_valid(document)
    parse = parse_entry if document["record"] == "entry" else parse_ledger
    assert parse(encode(document))


@pytest.mark.parametrize("name", BROKEN)
def test_both_refuse_a_broken_document(name: str) -> None:
    """Refuse in both what breaks a rule of one place, and leave the rest to the reader."""
    place, value, code, by_schema = BROKEN[name]
    document = changed(FULL, place, value)
    assert _refusal(document).code == code
    assert VALIDATOR.is_valid(document) != by_schema


@pytest.mark.parametrize(
    ("place", "value", "named"),
    [
        (("components", 0, "unit"), "euro", "ledger.components[0].unit of money"),
        ((*_FIRST, "quantity"), "-4", "ledger.entries[0].measured[0].quantity has"),
        ((*_FIRST, "component"), "output_tokens", "ledger.entries[0].measured names"),
        ((*_STATED, "amounts", 1, "component"), "cost", f"{_STATED_PLACE}.amounts names"),
    ],
)
def test_a_refusal_names_its_place(place: tuple[str | int, ...], value: str, named: str) -> None:
    """Lead from the document to the field, through every object between them."""
    assert _refusal(changed(FULL, place, value)).detail.startswith(f"{named} ")


def test_an_entry_is_no_ledger() -> None:
    """Refuse the kind of a document before anything else in it."""
    for document in (FULL["entries"][0], changed(FULL, ("record",), "entry")):
        refusal = _refusal(document)
        assert (refusal.code, refusal.detail) == ("wrong_schema", "ledger.record is not ledger")


@pytest.mark.parametrize("place", MEMBERS, ids=lambda place: ".".join(map(str, place)))
def test_both_require_every_member(place: tuple[str | int, ...]) -> None:
    """Refuse a document that lacks any one of its members, and name the member."""
    document = changed(FULL, place, GONE)
    refusal = _refusal(document)
    assert (refusal.code, refusal.detail.endswith(f" lacks {place[-1]}")) == ("missing_field", True)
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize("place", PLACES, ids=lambda place: ".".join(map(str, place)) or "ledger")
def test_both_refuse_a_further_member(place: tuple[str | int, ...]) -> None:
    """Refuse a member that the form does not know, at every depth."""
    document = changed(FULL, (*place, "remark"), "It went well.")
    refusal = _refusal(document)
    assert (refusal.code, "went" in str(refusal)) == ("unexpected_field", False)
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize("place", MEMBERS, ids=lambda place: ".".join(map(str, place)))
@pytest.mark.parametrize("value", [7, [], {}, True, "a planted sentence"])
def test_both_refuse_another_type(place: tuple[str | int, ...], value: Any) -> None:
    """Give one answer in both to a value of another type, and never repeat the value."""
    document = changed(FULL, place, value)
    if VALIDATOR.is_valid(document):
        assert parse_ledger(encode(document))
    else:
        refusal = _refusal(document)
        assert refusal.code in {
            "wrong_type",
            "wrong_schema",
            "invalid_value",
            "missing_field",
            "empty_set",
        }
        assert "planted" not in str(refusal)


def _first_column(page: str, title: str) -> list[str]:
    """Return the words in the first column of the one table whose header starts with the title."""
    [rows] = re.findall(
        rf"^\| {title} \|.*\n\|[ :|-]+\|\n((?:\| `\w+` \|.*\n)+)", page, re.MULTILINE
    )
    words: list[str] = re.findall(r"^\| `(\w+)` \|", rows, re.MULTILINE)
    return words


def test_the_reference_names_every_reason_finding_and_refusal() -> None:
    """Keep the tables of the spend reference equal to the words of the package, in order."""
    page = (ROOT / "docs/api/spend.md").read_text(encoding="utf-8")
    assert _first_column(page, "Reason") == list(MISSING_REASONS)
    assert _first_column(page, "Finding") == list(get_args(FindingCode.__value__))
    strict_json, own = get_args(SpendCode.__value__)
    codes = {*get_args(strict_json.__value__), *get_args(own)}
    assert _first_column(page, "Refusal") == sorted(codes)
