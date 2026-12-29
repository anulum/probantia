# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — spend documents that the tests change
"""Hold one sound entry and one sound ledger, and change them at one place."""

from __future__ import annotations

import hashlib
import json
from typing import Any

HOUR = {"started_utc": "2026-12-27T09:00:00Z", "ended_utc": "2026-12-27T10:00:00Z"}
SCHEMA_ID = "probantia.spend_entry.v1"
#: Stands for a member that a document loses.
GONE = object()


def digest(text: str) -> str:
    """Return the SHA-256 of a text."""
    return hashlib.sha256(text.encode()).hexdigest()


REQUEST = digest("the request")


def measured(component: str, quantity: str, unit: str, **changes: Any) -> dict[str, Any]:
    """Return a measurement as it stands in a document."""
    sound = {"component": component, "source": "host-a", "quantity": quantity, "unit": unit}
    return {**sound, "method": "invoice_line", "interval": HOUR, **changes}


def missing(component: str, reason: str = "no_meter", **changes: Any) -> dict[str, Any]:
    """Return a statement that something is missing."""
    sound = {"component": component, "source": "host-a", "reason": reason, "owner_record": None}
    return {**sound, **changes}


def entry(attempt: str, state: str, cost: str, **changes: Any) -> dict[str, Any]:
    """Return an entry that states a cost in euros and 40 output tokens."""
    return {
        "schema_id": SCHEMA_ID,
        "record": "entry",
        "attempt_id": attempt,
        "terminal_state": state,
        "request_sha256": REQUEST,
        "measured": [measured("cost", cost, "EUR"), measured("output_tokens", "40", "token")],
        "missing": [],
        **changes,
    }


def amount(component: str, quantity: str | None, unit: str, **changes: Any) -> dict[str, Any]:
    """Return an amount of an account."""
    sound = {"component": component, "quantity": quantity, "unit": unit}
    return {**sound, "complete": quantity is not None, **changes}


def amounts(cost: str, tokens: str) -> list[dict[str, Any]]:
    """Return the amounts of both components."""
    return [amount("cost", cost, "EUR"), amount("output_tokens", tokens, "token")]


STATES = {"attempt-a": "completed", "attempt-b": "completed", "attempt-f": "failed"}
COSTS = {"attempt-a": "4", "attempt-b": "4", "attempt-f": "3"}
LIMIT = {"component": "cost", "quantity": "10", "unit": "EUR"}


def account(costs: dict[str, str], total: str, disposition: str) -> dict[str, Any]:
    """Return a stated account of the three attempts."""
    return {
        "attempts": [
            {
                "attempt": {"attempt_id": name, "terminal_state": STATES[name]},
                "amounts": amounts(cost, "40"),
            }
            for name, cost in costs.items()
        ],
        "totals": amounts(total, "120"),
        "budget": [{"limit": LIMIT, "disposition": disposition}],
    }


def ledger(**changes: Any) -> dict[str, Any]:
    """Return a ledger of three attempts, one of them failed, whose account agrees."""
    return {
        "schema_id": SCHEMA_ID,
        "record": "ledger",
        "request_sha256": REQUEST,
        "components": [
            {"component": "cost", "kind": "money", "unit": "EUR"},
            {"component": "output_tokens", "kind": "count", "unit": "token"},
        ],
        "roster": [{"attempt_id": name, "terminal_state": STATES[name]} for name in STATES],
        "entries": [entry(name, STATES[name], cost) for name, cost in COSTS.items()],
        "budget": [LIMIT],
        "statement": account(COSTS, "11", "exceeded"),
        **changes,
    }


def changed(document: dict[str, Any], place: tuple[str | int, ...], value: Any) -> dict[str, Any]:
    """Return a copy with another value at one place, or without the member for ``GONE``."""
    result: dict[str, Any] = json.loads(json.dumps(document))
    holder: Any = result
    for step in place[:-1]:
        holder = holder[step]
    if value is GONE:
        del holder[place[-1]]
    else:
        holder[place[-1]] = value
    return result


def encode(document: Any) -> bytes:
    """Return a document as a person would store it."""
    return json.dumps(document, indent=1, ensure_ascii=False).encode()


FULL = ledger(
    entries=[
        entry(
            "attempt-a",
            "completed",
            "4",
            missing=[
                missing("energy"),
                missing(
                    "cost",
                    "held_by_another_owner",
                    owner_record={"owner": "facility-b", "sha256": digest("invoice")},
                ),
            ],
        ),
        entry("attempt-b", "refused", "0", measured=[], missing=[missing("cost", "no_record")]),
    ],
)
_ENTRY, _FIRST = ("entries", 0), ("entries", 0, "measured", 0)
_STATED, _LOST = ("statement", "attempts", 0), ("entries", 0, "missing", 0)
_INVALID, _TYPE = "invalid_value", "wrong_type"
#: A change of ``FULL``, the refusal of the reader, and whether the schema refuses it as well.
BROKEN: dict[str, tuple[tuple[str | int, ...], Any, str, bool]] = {
    "another schema": (("schema_id",), "probantia.spend_entry.v2", "wrong_schema", True),
    "an unknown record": (("record",), "account", "wrong_schema", True),
    "an entry of another schema": ((*_ENTRY, "schema_id"), "other.v1", "wrong_schema", True),
    "a ledger as an entry": ((*_ENTRY, "record"), "ledger", "wrong_schema", True),
    "a digest in capitals": (("request_sha256",), "A" * 64, _INVALID, True),
    "a digest with a line end": (("request_sha256",), REQUEST + "\n", _INVALID, True),
    "no component": (("components",), [], "empty_set", True),
    "a component twice": (("components", 1, "component"), "cost", "duplicate_member", False),
    "a kind that is no word": (("components", 0, "kind"), "sum", _INVALID, True),
    "money without a currency": (("components", 0, "unit"), "euro", "field_state_mismatch", True),
    "a count in a currency": (("components", 1, "unit"), "EUR", "field_state_mismatch", True),
    "a unit in mixed letters": (("components", 1, "unit"), "Token", _INVALID, True),
    "a component name with a space": (("components", 0, "component"), "a cost", _INVALID, True),
    "no attempt": (("roster",), [], "empty_set", True),
    "an attempt twice": (("roster", 2, "attempt_id"), "attempt-a", "duplicate_member", False),
    "an attempt named by a sentence": (("roster", 0, "attempt_id"), "It failed", _INVALID, True),
    "an attempt with an open state": (("roster", 0, "terminal_state"), "running", _INVALID, True),
    "an entry with a sentence": ((*_ENTRY, "attempt_id"), "It failed", _INVALID, True),
    "an entry with an open state": ((*_ENTRY, "terminal_state"), "running", _INVALID, True),
    "an entry of no request": ((*_ENTRY, "request_sha256"), "", _INVALID, True),
    "an entry that states nothing": (("entries", 1, "missing"), [], "empty_set", True),
    "a measurement twice": (
        (*_ENTRY, "measured", 1, "component"),
        "cost",
        "duplicate_member",
        False,
    ),
    "a missing component twice": (
        (*_ENTRY, "missing", 1),
        missing("energy"),
        "duplicate_member",
        True,
    ),
    "a quantity as a number": ((*_FIRST, "quantity"), 4, _TYPE, True),
    "a quantity below zero": ((*_FIRST, "quantity"), "-4", _INVALID, True),
    "a quantity with a last zero": ((*_FIRST, "quantity"), "4.50", _INVALID, True),
    "a quantity with a first zero": ((*_FIRST, "quantity"), "04", _INVALID, True),
    "a quantity with an exponent": ((*_FIRST, "quantity"), "4E2", _INVALID, True),
    "a quantity of 31 digits": ((*_FIRST, "quantity"), "1" * 31, _INVALID, True),
    "a quantity of 31 decimals": ((*_FIRST, "quantity"), "0." + "1" * 31, _INVALID, True),
    "a measured unit in mixed letters": ((*_FIRST, "unit"), "Eur", _INVALID, True),
    "a measured component in capitals": ((*_FIRST, "component"), "COST", _INVALID, True),
    "a source with a space": ((*_FIRST, "source"), "host a", _INVALID, True),
    "a method in a sentence": ((*_FIRST, "method"), "We asked.", _INVALID, True),
    "an interval without its end": (
        (*_FIRST, "interval", "ended_utc"),
        GONE,
        "missing_field",
        True,
    ),
    "an interval of no length": (
        (*_FIRST, "interval", "ended_utc"),
        HOUR["started_utc"],
        _INVALID,
        False,
    ),
    "a time without a zone": (
        (*_FIRST, "interval", "started_utc"),
        "2026-12-27T09:00:00",
        _INVALID,
        True,
    ),
    "a day that no month has": (
        (*_FIRST, "interval", "started_utc"),
        "2026-02-30T09:00:00Z",
        _INVALID,
        False,
    ),
    "an hour past the day": (
        (*_FIRST, "interval", "ended_utc"),
        "2026-12-27T24:00:00Z",
        _INVALID,
        True,
    ),
    "a missing component in capitals": ((*_LOST, "component"), "ENERGY", _INVALID, True),
    "a missing source with a space": ((*_LOST, "source"), "host a", _INVALID, True),
    "a reason that is no word": ((*_LOST, "reason"), "forgotten", _INVALID, True),
    "a record of the owner without the reason": (
        (*_LOST, "owner_record"),
        {"owner": "facility-b", "sha256": REQUEST},
        "field_state_mismatch",
        True,
    ),
    "another owner without the record": (
        (*_ENTRY, "missing", 1, "owner_record"),
        None,
        "field_state_mismatch",
        True,
    ),
    "an owner in capitals": ((*_ENTRY, "missing", 1, "owner_record", "owner"), "B", _INVALID, True),
    "an owner without a digest": (
        (*_ENTRY, "missing", 1, "owner_record", "sha256"),
        "invoice",
        _INVALID,
        True,
    ),
    "a limit twice": (("budget",), [LIMIT, {**LIMIT, "quantity": "9"}], "duplicate_member", False),
    "a limit below zero": (("budget", 0, "quantity"), "-1", _INVALID, True),
    "a limit in mixed letters": (("budget", 0, "unit"), "Eur", _INVALID, True),
    "a limit of a sentence": (("budget", 0, "component"), "The cost", _INVALID, True),
    "a limit of 31 digits": (("budget", 0, "quantity"), "1" * 31, _INVALID, True),
    "a stated attempt twice": (
        ("statement", "attempts", 2, "attempt", "attempt_id"),
        "attempt-a",
        "duplicate_member",
        False,
    ),
    "a stated amount twice": (
        (*_STATED, "amounts", 1, "component"),
        "cost",
        "duplicate_member",
        False,
    ),
    "a stated total twice": (
        ("statement", "totals", 1, "component"),
        "cost",
        "duplicate_member",
        False,
    ),
    "a stated limit twice": (
        ("statement", "budget"),
        [{"limit": LIMIT, "disposition": word} for word in ("within", "exceeded")],
        "duplicate_member",
        False,
    ),
    "a stated name in capitals": ((*_STATED, "amounts", 0, "component"), "COST", _INVALID, True),
    "a stated unit in mixed letters": ((*_STATED, "amounts", 0, "unit"), "Eur", _INVALID, True),
    "a stated total of 41 digits": (
        ("statement", "totals", 0, "quantity"),
        "1" * 41,
        _INVALID,
        True,
    ),
    "a complete amount of nothing": (
        ("statement", "totals", 0, "quantity"),
        None,
        "field_state_mismatch",
        True,
    ),
    "a stated word for complete": (("statement", "totals", 0, "complete"), "yes", _TYPE, True),
    "a disposition that is no word": (
        ("statement", "budget", 0, "disposition"),
        "fine",
        _INVALID,
        True,
    ),
}
#: Other documents that are sound.
SOUND: dict[str, dict[str, Any]] = {
    "all forms": FULL,
    "an entry alone": FULL["entries"][0],
    "no statement and no budget": ledger(statement=None, budget=[]),
    "no entry at all": ledger(entries=[]),
    "an entry twice": ledger(entries=[entry("attempt-a", "completed", "4")] * 2),
    "the longest measurement": changed(FULL, (*_FIRST, "quantity"), "9" * 30 + "." + "9" * 30),
    "the longest total": changed(FULL, ("statement", "totals", 0, "quantity"), "9" * 40),
    "a total of nothing": changed(
        FULL, ("statement", "totals", 0), amount("cost", None, "EUR", complete=False)
    ),
    "a part of a total": changed(FULL, ("statement", "totals", 0, "complete"), value=False),
}
