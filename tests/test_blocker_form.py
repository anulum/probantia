# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the form of a message
"""Hold the messages about a passed window to the hosted schema, for every act that can have one."""

from __future__ import annotations

import json
from datetime import timedelta
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from cycle_documents import PLACES, START, WHOLE, changed, events, legal, text
from probantia.blockers import due_message
from probantia.steps import ACTS

REVIEWED = Path(__file__).resolve().parents[1] / "schemas/probantia.blocker.v1.schema.json"
SCHEMA = json.loads(REVIEWED.read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)


def messages() -> dict[str, dict[str, Any]]:
    """Return the first message about each act of the hand-written cycle whose window can pass."""
    documents = list(WHOLE)
    place = PLACES["freeze_protocol"] - 1
    windows = [{"step": step, "hours": 1} for step in (7, 8, 16)]
    documents[place] = changed(documents[place], ("terms", "windows"), windows)
    whole = events(documents)
    found: dict[str, dict[str, Any]] = {}
    for end in range(1, len(whole) + 1):
        state = legal(whole[:end], text(START + timedelta(days=99)))
        message = due_message(state, whole[:end], 24)
        if message is not None:
            found[message.wait.act] = json.loads(message.as_bytes())
    return found


def test_the_schema_is_valid_and_shipped() -> None:
    """Ship the reviewed schema byte for byte, with every act for which a cycle can wait."""
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$id"] == "probantia.blocker.v1"
    shipped = resources.files("probantia") / "schemas/blocker.v1.schema.json"
    assert shipped.read_bytes() == REVIEWED.read_bytes()
    assert SCHEMA["properties"]["act"]["enum"] == [one.name for one in ACTS.values() if one.awaited]


def test_every_message_has_the_form_of_the_schema() -> None:
    """Write a message about each act of a whole cycle, for a peer, a program and the owner."""
    found = messages()
    assert {"domain_review", "grant_compute", "compare_replay", "publish"} <= found.keys()
    for message in found.values():
        VALIDATOR.validate(message)
        assert (message["to"] == "owner") == (message["authority"] == "owner")


@pytest.mark.parametrize("name", SCHEMA["required"])
def test_the_schema_requires_every_member_and_admits_no_other(name: str) -> None:
    """Refuse a message without one of its members, and one with a member more."""
    message = messages()["give_verdict"]
    VALIDATOR.validate(message)
    assert not VALIDATOR.is_valid({**message, "note": "soon"})
    del message[name]
    assert not VALIDATOR.is_valid(message)
