# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the terms of a study
"""Compare the reader of the terms with their hosted schema, one fault at a time."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from cycle_documents import changed
from probantia.events import EventError
from probantia.study_terms import MAX_TERMS_BYTES, Anchor, Producer, Use, parse_study_terms
from unattended_cycles import lead_whole_cycle, terms

SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"
FORMS = ("study_terms", "act_record")


def schema(stem: str) -> dict[str, Any]:
    """Return one hosted schema."""
    path = SCHEMAS / f"probantia.{stem}.v1.schema.json"
    found: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return found


HOSTED = Draft202012Validator(schema("study_terms"))
ANCHOR = {"tier": "external_independent", "roots_sha256": "5" * 64}
SOUND: dict[str, Any] = json.loads(terms(anchor=ANCHOR))


@pytest.mark.parametrize("stem", FORMS)
def test_the_schemas_are_valid_and_shipped(stem: str) -> None:
    """Ship the reviewed schemas byte for byte."""
    Draft202012Validator.check_schema(schema(stem))
    shipped = resources.files("probantia") / f"schemas/{stem}.v1.schema.json"
    assert shipped.read_bytes() == (SCHEMAS / f"probantia.{stem}.v1.schema.json").read_bytes()


def test_the_terms_are_read_member_by_member() -> None:
    """Return every member as the document states it."""
    HOSTED.validate(SOUND)
    found = parse_study_terms(terms(anchor=ANCHOR))
    assert (found.experiment, found.results, found.reference) == (
        "weighings",
        "results",
        "physical",
    )
    assert found.use == Use("none", "evaluation", "internal", "check of a scale")
    assert found.producer == Producer("scale", "1.0", "0" * 40)
    assert found.gate.distribution == "probantia"
    assert found.anchor == Anchor("external_independent", "5" * 64)
    HOSTED.validate(json.loads(terms()))
    assert parse_study_terms(terms()).anchor is None


#: A place in the terms, what stands there instead, the code, and whether the schema sees it.
WRONG: list[tuple[tuple[str | int, ...], Any, str, bool]] = [
    (("schema_id",), "probantia.study_terms.v2", "wrong_schema", True),
    (("experiment",), "Weighings", "invalid_value", True),
    (("plan_sha256",), "0", "invalid_value", True),
    (("results",), "/results", "invalid_value", False),
    (("results",), "../results", "invalid_value", False),
    (("results",), "results/", "invalid_value", False),
    (("results",), "", "invalid_value", True),
    (("metric",), " error", "invalid_value", True),
    (("metric",), "error\nin grams", "invalid_value", True),
    (("metric",), "x" * 201, "invalid_value", True),
    (("metric",), 7, "wrong_type", True),
    (("reference",), "both", "invalid_value", True),
    (("use", "purpose"), "", "invalid_value", True),
    (("producer", "distribution"), "Scale", "invalid_value", True),
    (("producer", "version"), "v1", "invalid_value", True),
    (("gate", "commit_sha"), "0" * 41, "invalid_value", True),
    (("anchor", "tier"), "author_clock", "invalid_value", True),
    (("anchor", "roots_sha256"), "5" * 63, "invalid_value", True),
    (("anchor",), "external_independent", "wrong_type", True),
]


@pytest.mark.parametrize(("place", "value", "code", "by_schema"), WRONG)
def test_what_is_wrong_with_the_terms_has_a_code(
    place: tuple[str | int, ...], value: Any, code: str, by_schema: bool
) -> None:
    """Refuse one fault, and compare with the schema."""
    document = changed(SOUND, place, value)
    with pytest.raises(EventError) as refused:
        parse_study_terms(json.dumps(document).encode())
    assert refused.value.code == code
    assert HOSTED.is_valid(document) != by_schema


@pytest.mark.parametrize("place", [(), ("use",), ("producer",), ("gate",), ("anchor",)])
def test_both_require_every_member(place: tuple[str, ...]) -> None:
    """Take each member away and add one."""
    for name in (*(SOUND if not place else SOUND[place[0]]), "more"):
        document = json.loads(json.dumps(SOUND))
        inside = document if not place else document[place[0]]
        if name == "more":
            inside[name] = None
        else:
            del inside[name]
        with pytest.raises(EventError) as refused:
            parse_study_terms(json.dumps(document).encode())
        assert refused.value.code == ("unexpected_field" if name == "more" else "missing_field")
        assert not HOSTED.is_valid(document)


def test_the_terms_are_strict_json_of_a_bounded_size() -> None:
    """Refuse what is no JSON object, and one byte more than the bound."""
    data = terms()
    assert parse_study_terms(data + b" " * (MAX_TERMS_BYTES - len(data)))
    for wrong, code in (
        (data + b" " * (MAX_TERMS_BYTES + 1 - len(data)), "document_too_large"),
        (b"{", "not_json"),
        (b"[]", "wrong_type"),
    ):
        with pytest.raises(EventError) as refused:
            parse_study_terms(wrong)
        assert refused.value.code == code


def test_every_record_of_a_program_has_the_hosted_form(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lead a whole cycle, and find no member in a record that the schema does not require."""
    hosted = Draft202012Validator(schema("act_record"))
    folder = lead_whole_cycle(tmp_path, monkeypatch).folder / "records"
    said = {}
    for path in folder.iterdir():
        if b'"probantia.act_record.v1"' in path.read_bytes():
            document = json.loads(path.read_bytes())
            said[document["act"]] = document
    assert sorted(said) == [
        "assemble_report",
        "check_custody",
        "compare_replay",
        "decide_report",
        "open_outcomes",
        "replay_run",
    ]
    for document in said.values():
        hosted.validate(document)
        for name in document:
            assert not hosted.is_valid({one: document[one] for one in document if one != name})
        assert not hosted.is_valid({**document, "more": 1})
