# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the form of a roster
"""Compare the reader of a roster with its schema, and with the table of the steps."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from cycle_documents import party
from probantia.events import EventError
from probantia.roster import MAX_ROSTER_BYTES, ROSTER_SCHEMA_ID, covered_acts, parse_roster
from probantia.steps import ACTS

REVIEWED = Path(__file__).resolve().parents[1] / "schemas/probantia.cycle_roster.v1.schema.json"
SCHEMA = json.loads(REVIEWED.read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)


def test_the_schema_is_valid_and_shipped() -> None:
    """Ship the reviewed schema byte for byte, with the acts that a roster can cover."""
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$id"] == "probantia.cycle_roster.v1"
    shipped = resources.files("probantia") / "schemas/cycle_roster.v1.schema.json"
    assert shipped.read_bytes() == REVIEWED.read_bytes()
    assert SCHEMA["$defs"]["program"]["properties"]["act"]["enum"] == list(covered_acts())


def test_a_roster_covers_agents_and_programs_only() -> None:
    """Offer every act that the table leaves to them, but for the launcher and the messenger."""
    expected = {
        name
        for name, act in ACTS.items()
        for way in act.ways
        if way.authority in ("agent", "machine") and act.step
    }
    assert set(covered_acts()) == expected - {"start_run", "finish_run"}
    assert covered_acts()["decide_report"] == ("report_gate", "machine")
    assert "freeze_protocol" not in covered_acts() and "confirm_report" not in covered_acts()


ENTRY = {"act": "replay_run", "program": "take", "party": party("repeater"), "seconds": 60}
ROSTER = {
    "schema_id": "probantia.cycle_roster.v1",
    "programs": [ENTRY],
    "run": None,
    "messenger": None,
}
LETTERS = {"program": "tell", "party": party("postman"), "seconds": 60, "hours": 24}


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"schema_id": "x"}, "wrong_schema"),
        ({"more": 1}, "unexpected_field"),
        ({"programs": {}}, "wrong_type"),
        ({"programs": [ENTRY, {**ENTRY, "program": "refuse"}]}, "duplicate_member"),
        ({"programs": [{**ENTRY, "act": "start_run"}]}, "invalid_value"),
        ({"programs": [{**ENTRY, "act": "freeze_protocol"}]}, "invalid_value"),
        ({"programs": [{**ENTRY, "act": "confirm_custody"}]}, "invalid_value"),
        ({"programs": [{**ENTRY, "act": "raise_blocker"}]}, "invalid_value"),
        ({"programs": [{**ENTRY, "seconds": 0}]}, "invalid_value"),
        ({"programs": [{**ENTRY, "seconds": 86_401}]}, "invalid_value"),
        ({"programs": [{**ENTRY, "program": "Take"}]}, "invalid_value"),
        ({"programs": [{**ENTRY, "role": "replayer"}]}, "unexpected_field"),
        ({"run": {"order": "order.json", "executor": party("runner")}}, "invalid_value"),
        ({"run": {"order": 1, "executor": party("runner")}}, "invalid_value"),
        ({"run": {"order": "/a\0b", "executor": party("runner")}}, "invalid_value"),
        ({"run": {"order": "/order.json"}}, "missing_field"),
        ({"run": {"order": "/a", "executor": party("runner"), "more": 1}}, "unexpected_field"),
        ({"messenger": "tell"}, "wrong_type"),
        ({"messenger": {**LETTERS, "program": "Tell"}}, "invalid_value"),
        ({"messenger": {**LETTERS, "seconds": 0}}, "invalid_value"),
        ({"messenger": {**LETTERS, "seconds": 86_401}}, "invalid_value"),
        ({"messenger": {**LETTERS, "hours": 0}}, "invalid_value"),
        ({"messenger": {**LETTERS, "hours": 8_785}}, "invalid_value"),
        ({"messenger": {**LETTERS, "to": "owner"}}, "unexpected_field"),
    ],
)
def test_what_is_wrong_with_a_roster_has_a_code(change: dict[str, Any], code: str) -> None:
    """Refuse a roster that names a program for a person's act, or that has another form."""
    document = {**ROSTER, **change}
    with pytest.raises(EventError) as refused:
        parse_roster(json.dumps(document).encode())
    assert refused.value.code == code
    # One look at an entry cannot show that another one has the same act.
    assert VALIDATOR.is_valid(document) == (code == "duplicate_member")


@pytest.mark.parametrize(
    "place", [(), ("programs", 0), ("programs", 0, "party"), ("run",), ("messenger",)]
)
def test_both_require_every_member(place: tuple[str | int, ...]) -> None:
    """Refuse a roster without any one of its members, in the reader and in the schema."""
    run = {"order": "/order.json", "executor": party("runner")}
    whole = {**ROSTER, "run": run, "messenger": LETTERS}
    assert VALIDATOR.is_valid(whole)
    inner: Any = whole
    for step in place:
        inner = inner[step]
    for name in inner:
        document = json.loads(json.dumps(whole))
        inside: Any = document
        for step in place:
            inside = inside[step]
        del inside[name]
        assert not VALIDATOR.is_valid(document)
        with pytest.raises(EventError) as refused:
            parse_roster(json.dumps(document).encode())
        assert refused.value.code == "missing_field"


def test_a_program_acts_without_a_run_and_a_run_without_a_program() -> None:
    """Cover each act by the member that names it, and by no other one."""
    performer = {"act": "draft_frame", "program": "a", "party": party("writer"), "seconds": 1}
    run = {"order": "/a/order.json", "executor": party("runner")}
    for programs, order, covered in (
        ([performer], None, {"draft_frame"}),
        ([], run, {"start_run", "finish_run"}),
        ([], None, set[str]()),
    ):
        document = {"schema_id": ROSTER_SCHEMA_ID, "programs": programs, "run": order}
        roster = parse_roster(json.dumps({**document, "messenger": None}).encode())
        assert {act for act in ACTS if roster.covers(act)} == covered


def test_a_roster_is_strict_json_of_a_bounded_size() -> None:
    """Refuse what is no JSON or too long, and take any layout."""
    assert parse_roster(json.dumps(ROSTER, indent=3).encode()).performers[0].seconds == 60
    for data, code in ((b"{", "not_json"), (b" " * (MAX_ROSTER_BYTES + 1), "document_too_large")):
        with pytest.raises(EventError) as refused:
            parse_roster(data)
        assert refused.value.code == code
