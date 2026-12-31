# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of reading and writing events
"""Hold the reader of events and the JSON Schema to the same accepted and refused documents."""

from __future__ import annotations

import copy
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from importlib import resources
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from cycle_documents import (
    KEEPER,
    PLACES,
    WHOLE,
    WRITER,
    Document,
    changed,
    digest,
    encode,
    events,
    party,
)
from probantia.event_json import (
    MAX_HISTORY_BYTES,
    event_value,
    history_sha256,
    read_events,
    write_events,
)
from probantia.events import Citation, DeclaredWindow, EventError, FreezeTerms, Party

ROOT = Path(__file__).resolve().parents[1]
REVIEWED = ROOT / "schemas/probantia.stage_transition.v1.schema.json"
SCHEMA: dict[str, Any] = json.loads(REVIEWED.read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)
FREEZE = WHOLE[PLACES["freeze_protocol"] - 1]
ADMISSION = WHOLE[PLACES["decide_admission"] - 1]
REPORT = WHOLE[PLACES["assemble_report"] - 1]
EXECUTION = WHOLE[PLACES["request_execution"] - 1]
BLOCKER: Document = {
    **WHOLE[PLACES["register_forecasts"] - 1],
    "act": "raise_blocker",
    "outcome": "recorded",
    "terms": {"awaited": "register_forecasts", "to": "awaited_party"},
}
FAILED_CHALLENGE: Document = {
    **BLOCKER,
    "act": "report_failed_challenge",
    "terms": {"subject_sha256": digest("program of check_custody")},
}
PROGRAMS = FREEZE["terms"]["programs"]
#: One event with each kind of terms, whose members together are all that a form can have.
FORMS = {
    "freeze": FREEZE,
    "execution": EXECUTION,
    "admission": ADMISSION,
    "report": REPORT,
    "blocker": BLOCKER,
    "challenge": FAILED_CHALLENGE,
}

type Place = tuple[str | int, ...]

#: What breaks one rule at one place, the code of the reader and whether the schema refuses it too.
BROKEN: dict[str, tuple[str, Place, Any, str, bool]] = {
    "another schema": ("freeze", ("schema_id",), "probantia.blocker.v1", "wrong_schema", True),
    "an unknown act": ("freeze", ("act",), "publish_twice", "invalid_value", True),
    "the outcome of another act": ("freeze", ("outcome",), "accepted", "invalid_value", True),
    "a name with a space": ("freeze", ("cycle",), "one cycle", "invalid_value", True),
    "a name that ends in a line": ("freeze", ("cycle",), "cycle\n", "invalid_value", True),
    "a digest that ends in a line": (
        "freeze",
        ("frame_sha256",),
        "a" * 64 + "\n",
        "invalid_value",
        True,
    ),
    "a time that ends in a line": (
        "freeze",
        ("recorded_utc",),
        "2026-03-02T08:00:00Z\n",
        "invalid_value",
        True,
    ),
    "a name that is too long": ("freeze", ("cycle",), "c" * 65, "invalid_value", True),
    "an empty name": ("freeze", ("actor", "party", "name"), "", "invalid_value", True),
    "no place": ("freeze", ("sequence",), 0, "invalid_value", True),
    "a day without an hour": ("freeze", ("recorded_utc",), "2026-03-02", "invalid_value", True),
    "a local time": (
        "freeze",
        ("recorded_utc",),
        "2026-03-02T08:00:00+01:00",
        "invalid_value",
        True,
    ),
    "a second midnight": (
        "freeze",
        ("recorded_utc",),
        "2026-03-02T24:00:00Z",
        "invalid_value",
        True,
    ),
    "a thirtieth of February": (
        "freeze",
        ("recorded_utc",),
        "2026-02-30T08:00:00Z",
        "invalid_value",
        False,
    ),
    "a time before the years of the form": (
        "freeze",
        ("recorded_utc",),
        "1999-12-31T08:00:00Z",
        "invalid_value",
        True,
    ),
    "an unknown role": ("freeze", ("actor", "role"), "director", "invalid_value", True),
    "an unknown authority": ("freeze", ("actor", "authority"), "none", "invalid_value", True),
    "a short digest": ("freeze", ("frame_sha256",), "0" * 63, "invalid_value", True),
    "a digest in capitals": ("freeze", ("frame_sha256",), "A" * 64, "invalid_value", True),
    "an unknown kind": ("freeze", ("records", 0, "kind"), "letter", "invalid_value", True),
    "a record twice": (
        "freeze",
        ("records",),
        [FREEZE["records"][0]] * 2,
        "duplicate_member",
        True,
    ),
    "a repair twice": ("freeze", ("repairs",), [3, 3], "duplicate_member", True),
    "a repair of nothing": ("freeze", ("repairs",), [0], "invalid_value", True),
    "a word for an unknown act": ("freeze", ("word", "act"), "anything", "invalid_value", True),
    "no terms where there have to be": ("freeze", ("terms",), None, "terms_do_not_apply", True),
    "no software": ("freeze", ("terms", "software_sha256s"), [], "empty_set", True),
    "one software twice": (
        "freeze",
        ("terms", "software_sha256s"),
        FREEZE["terms"]["software_sha256s"] * 2,
        "duplicate_member",
        True,
    ),
    "no window of the execution": (
        "freeze",
        ("terms", "windows"),
        [{"step": 9, "hours": 5}],
        "window_not_declared",
        True,
    ),
    "two windows of one step": (
        "freeze",
        ("terms", "windows"),
        [{"step": 8, "hours": 5}, {"step": 8, "hours": 6}],
        "duplicate_member",
        True,
    ),
    "a window of a step without one": (
        "freeze",
        ("terms", "windows"),
        [{"step": 8, "hours": 5}, {"step": 12, "hours": 6}],
        "invalid_value",
        True,
    ),
    "a window of no step": (
        "freeze",
        ("terms", "windows"),
        [{"step": 8, "hours": 5}, {"step": 17, "hours": 6}],
        "invalid_value",
        True,
    ),
    "a window of no hour": (
        "freeze",
        ("terms", "windows", 0, "hours"),
        0,
        "invalid_value",
        True,
    ),
    "a window of more than ten years": (
        "freeze",
        ("terms", "windows", 0, "hours"),
        87_601,
        "invalid_value",
        True,
    ),
    "three programs": (
        "freeze",
        ("terms", "programs"),
        PROGRAMS[:3],
        "program_not_named",
        True,
    ),
    "an act with two programs": (
        "freeze",
        ("terms", "programs"),
        [*PROGRAMS, {**PROGRAMS[0], "distribution_sha256": digest("another program")}],
        "duplicate_member",
        True,
    ),
    "a second program in place of another": (
        "freeze",
        ("terms", "programs", 1, "act"),
        "check_custody",
        "duplicate_member",
        True,
    ),
    "a program of an act that a person decides": (
        "freeze",
        ("terms", "programs", 0, "act"),
        "give_verdict",
        "invalid_value",
        True,
    ),
    "an unknown end of a challenge": (
        "freeze",
        ("terms", "programs", 0, "challenge", "outcome"),
        "passed",
        "invalid_value",
        True,
    ),
    "an unknown place": ("execution", ("terms", "place"), "a friend", "invalid_value", True),
    "terms of another outcome": (
        "admission",
        ("outcome",),
        "refused",
        "terms_do_not_apply",
        True,
    ),
    "an unknown reference": (
        "admission",
        ("terms", "ceiling", "reference"),
        "model",
        "invalid_value",
        True,
    ),
    "an unknown strength": (
        "report",
        ("terms", "ceiling", "strength"),
        "proven",
        "invalid_value",
        True,
    ),
    "a rights authority without rights": (
        "admission",
        ("terms", "rights_authority", "role"),
        "manager",
        "invalid_value",
        True,
    ),
    "a blocker about a blocker": (
        "blocker",
        ("terms", "awaited"),
        "raise_blocker",
        "invalid_value",
        True,
    ),
    "a stop beside the route": ("blocker", ("terms", "to"), "everybody", "invalid_value", True),
}


def _objects(value: Any, place: Place = ()) -> list[Place]:
    """Return the places of the objects in a document."""
    if isinstance(value, dict):
        return [
            place,
            *(at for name, item in value.items() for at in _objects(item, (*place, name))),
        ]
    if isinstance(value, list):
        return [at for index, item in enumerate(value) for at in _objects(item, (*place, index))]
    return []


def _at(value: Any, place: Place) -> Any:
    for step in place:
        value = value[step]
    return value


OBJECTS = [(form, place) for form, event in FORMS.items() for place in _objects(event)]
MEMBERS = [(form, (*at, name)) for form, at in OBJECTS for name in _at(FORMS[form], at)]


def _refusal(document: Any) -> EventError:
    """Return the refusal of a history of one event."""
    with pytest.raises(EventError) as caught:
        read_events(encode([document]))
    return caught.value


def _name(value: Any) -> str:
    return ".".join(map(str, value)) if isinstance(value, tuple) else str(value)


def test_the_schema_is_valid_and_shipped() -> None:
    """Ship the reviewed schema byte for byte under the name of the events."""
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$id"] == "probantia.stage_transition.v1"
    shipped = resources.files("probantia") / "schemas/stage_transition.v1.schema.json"
    assert shipped.read_bytes() == REVIEWED.read_bytes()


@pytest.mark.parametrize(
    "document", [*WHOLE, BLOCKER, FAILED_CHALLENGE], ids=lambda document: str(document["act"])
)
def test_both_accept_every_kind_of_event(document: Document) -> None:
    """Read each event as the schema describes it, and write back the same members."""
    assert VALIDATOR.is_valid(document)
    (event,) = read_events(encode([document]))
    value = json.loads(json.dumps(event_value(event)))
    assert {name: item for name, item in value.items() if name != "records"} == {
        name: item for name, item in document.items() if name != "records"
    }
    assert sorted(value["records"], key=str) == sorted(document["records"], key=str)


@pytest.mark.parametrize("name", BROKEN)
def test_both_refuse_a_broken_event(name: str) -> None:
    """Refuse in both what breaks a rule of one place, and leave the calendar to the reader."""
    form, place, value, code, by_schema = BROKEN[name]
    document = changed(FORMS[form], place, value)
    refusal = _refusal(document)
    assert refusal.code == code
    assert refusal.detail.startswith("events[0]")
    assert VALIDATOR.is_valid(document) != by_schema


@pytest.mark.parametrize(("form", "place"), MEMBERS, ids=_name)
def test_both_require_every_member(form: str, place: Place) -> None:
    """Refuse an event that lacks any one of its members, and name the member."""
    document = copy.deepcopy(FORMS[form])
    del _at(document, place[:-1])[place[-1]]
    refusal = _refusal(document)
    assert (refusal.code, refusal.detail.endswith(f" lacks {place[-1]}")) == ("missing_field", True)
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize(("form", "place"), OBJECTS, ids=_name)
def test_both_refuse_a_further_member(form: str, place: Place) -> None:
    """Refuse a member that the form does not know, at every depth, and do not repeat it."""
    document = changed(FORMS[form], (*place, "remark"), "It went well.")
    refusal = _refusal(document)
    assert (refusal.code, "went" in str(refusal)) == ("unexpected_field", False)
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize("value", [7, [], {}, True, None, "a planted sentence"])
@pytest.mark.parametrize(("form", "place"), MEMBERS, ids=_name)
def test_both_judge_another_type_alike(form: str, place: Place, value: Any) -> None:
    """Give one answer in both to a value of another type, and never repeat the value."""
    document = changed(FORMS[form], place, value)
    if VALIDATOR.is_valid(document):
        assert len(read_events(encode([document]))) == 1
    else:
        assert "planted" not in str(_refusal(document))


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "not_json"),
        (b"{}", "wrong_type"),
        (b"[1]", "wrong_type"),
        (b'[{"act": NaN}]', "non_finite_number"),
        (b'[{"sequence": 1.0}]', "float_not_allowed"),
        (b'[{"act": 1, "act": 2}]', "duplicate_key"),
        (b"\xff", "not_utf8"),
        (b"[" * 65 + b"]" * 65, "nesting_too_deep"),
        (b" " * (MAX_HISTORY_BYTES + 1), "document_too_large"),
    ],
    ids=["nothing", "object", "number", "nan", "float", "twice", "bytes", "deep", "large"],
)
def test_a_document_that_is_no_history_is_refused(data: bytes, code: str) -> None:
    """Refuse other values and other bytes with the code of what is wrong."""
    with pytest.raises(EventError) as caught:
        read_events(data)
    assert caught.value.code == code


def test_the_largest_history_is_read() -> None:
    """Read a history of exactly the largest size."""
    assert read_events(b"[]" + b" " * (MAX_HISTORY_BYTES - 2)) == ()


def test_the_order_inside_a_set_does_not_matter() -> None:
    """Read sets in ascending order, so that two spellings of one event have one digest."""
    finish = copy.deepcopy(WHOLE[PLACES["finish_run"] - 1])
    finish["repairs"] = [10, 9]
    freeze = changed(
        FREEZE,
        ("terms", "windows"),
        [{"step": 10, "hours": 7}, {"step": 9, "hours": 8}, {"step": 8, "hours": 9}],
    )
    other = copy.deepcopy([finish, freeze])
    for name in ("records", "repairs"):
        other[0][name].reverse()
    for name in ("windows", "programs"):
        other[1]["terms"][name].reverse()
    first = events([finish, freeze])
    assert events(other) == first
    assert history_sha256(events(other)) == history_sha256(first)
    assert first[0].repairs == (9, 10)
    assert [record.kind for record in first[0].records] == [
        "final_image_witness",
        "run_manifest",
        "spend_entry",
    ]
    assert isinstance(first[1].terms, FreezeTerms)
    assert first[1].terms.windows == (
        DeclaredWindow(8, 9),
        DeclaredWindow(9, 8),
        DeclaredWindow(10, 7),
    )


def test_an_event_is_read_into_its_values() -> None:
    """Find every part of the document in the event."""
    (event,) = read_events(encode([FREEZE]))
    assert isinstance(event.terms, FreezeTerms)
    assert event.terms.author == Party(**WRITER)
    assert event.terms.custodian == Party(**KEEPER)
    assert event.records == (Citation("freeze_record", digest("freeze_protocol: freeze_record")),)
    assert event.word is not None
    assert (event.word.act, event.word.subject_sha256) == ("freeze_protocol", event.frame_sha256)
    assert (event.act, event.outcome, event.sequence) == ("freeze_protocol", "given", 5)


def test_the_digest_is_that_of_the_canonical_bytes() -> None:
    """Identify a history by the bytes that are read back into the same events."""
    whole = events(list(WHOLE))
    data = write_events(whole)
    assert read_events(data) == whole
    assert history_sha256(whole) == hashlib.sha256(data).hexdigest()
    assert write_events(()) == b"[]"
    longer = history_sha256(whole[:-1])
    assert len({history_sha256(whole), longer, history_sha256(whole[::-1])}) == 3


def test_a_value_without_a_json_form_is_refused() -> None:
    """Refuse to write an event that was made by hand with something that JSON cannot carry."""
    (event,) = events([WHOLE[0]])
    with pytest.raises(EventError) as caught:
        write_events([replace(event, cycle="\ud800")])
    assert caught.value.code == "invalid_unicode"
    actor = replace(event.actor, party=Party(name="helper", vendor="\ud800"))
    with pytest.raises(EventError):
        write_events([replace(event, actor=actor)])
    odd: Any = 1.5  # what a caller without a type checker can pass
    with pytest.raises(EventError) as caught:
        write_events([replace(event, sequence=odd)])
    assert caught.value.code == "wrong_type"


def test_a_refusal_crosses_to_another_process() -> None:
    """Keep the code and the detail when a process of a pool refuses a history."""
    document = {**WHOLE[0], "actor": party("nobody")}
    here = _refusal(document)
    with ProcessPoolExecutor(1, get_context("spawn")) as pool:
        there = pool.submit(read_events, encode([document])).exception(timeout=300)
    assert isinstance(there, EventError)
    assert (there.code, there.detail) == (here.code, here.detail)
    assert str(there) == f"{here.code}: {here.detail}"
