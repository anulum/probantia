# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — account of a ledger and its differences
"""Check the account that the entries give, and every difference that a ledger can have."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

import pytest

from probantia.spend import Finding, account, findings
from probantia.spend_ledger import Account, Ledger
from probantia.spend_record import parse_ledger
from spend_documents import (
    COSTS,
    LIMIT,
    STATES,
    amount,
    amounts,
    changed,
    digest,
    entry,
    ledger,
    measured,
    missing,
)
from spend_documents import account as stated


def _read(document: dict[str, Any]) -> Ledger:
    return parse_ledger(json.dumps(document).encode())


def _found(document: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Return the findings of a document as plain rows."""
    return [(item.attempt_id, item.component, item.code) for item in findings(_read(document))]


def _totals(result: Account) -> dict[str, tuple[str | None, bool]]:
    """Return the quantity of each total as a text, and whether it is complete."""
    return {
        item.component: (None if item.quantity is None else str(item.quantity), item.complete)
        for item in result.totals
    }


def test_every_attempt_counts_the_failed_one_included() -> None:
    """Add what all three attempts used, and agree with the account that says the same."""
    document = ledger()
    result = account(_read(document))
    assert _totals(result) == {"cost": ("11", True), "output_tokens": ("120", True)}
    assert {
        item.attempt.attempt_id: (item.attempt.terminal_state, str(item.amounts[0].quantity))
        for item in result.attempts
    } == {name: (STATES[name], COSTS[name]) for name in STATES}
    assert [item.disposition for item in result.budget] == ["exceeded"]
    assert result == _read(document).statement
    assert _found(document) == []


PARTIAL = {"attempt-a": "4", "attempt-b": "4"}
CROSSED = {"attempt-a": "3", "attempt-b": "4", "attempt-f": "4"}
FIVE: dict[str, tuple[dict[str, Any], list[tuple[str, str, str]]]] = {
    "amounts of two attempts exchanged under the same total": (
        stated(CROSSED, "11", "exceeded"),
        [
            ("attempt-a", "cost", "stated_quantity_differs"),
            ("attempt-f", "cost", "stated_quantity_differs"),
        ],
    ),
    "the failed attempt left out": (
        {
            **stated(PARTIAL, "8", "within"),
            "totals": amounts("8", "80"),
        },
        [
            ("", "cost", "stated_disposition_differs"),
            ("", "cost", "stated_quantity_differs"),
            ("", "output_tokens", "stated_quantity_differs"),
            ("attempt-f", "", "attempt_not_stated"),
        ],
    ),
    "a wrong total": (
        stated(COSTS, "9", "exceeded"),
        [("", "cost", "stated_quantity_differs")],
    ),
    "a wrong word for the budget": (
        stated(COSTS, "11", "within"),
        [("", "cost", "stated_disposition_differs")],
    ),
}


@pytest.mark.parametrize("name", FIVE)
def test_a_wrong_account_is_a_difference(name: str) -> None:
    """Report each line of a stated account that the entries do not give."""
    statement, expected = FIVE[name]
    assert _found(ledger(statement=statement)) == expected


def test_a_stated_account_in_another_currency_is_a_difference() -> None:
    """Report the currency at every amount and at the limit, although the numbers agree."""
    text = json.dumps(stated(COSTS, "11", "exceeded")).replace("EUR", "USD")
    assert _found(ledger(statement=json.loads(text))) == [
        ("", "cost", "stated_limit_differs"),
        ("", "cost", "stated_unit_differs"),
        ("attempt-a", "cost", "stated_unit_differs"),
        ("attempt-b", "cost", "stated_unit_differs"),
        ("attempt-f", "cost", "stated_unit_differs"),
    ]


def test_two_currencies_are_never_added() -> None:
    """Leave a cost in another currency out, say so, and decide nothing about the budget."""
    document = ledger(statement=None)
    document["entries"][2]["measured"][0]["unit"] = "USD"
    result = account(_read(document))
    assert _totals(result)["cost"] == ("8", False)
    assert result.budget[0].disposition == "undecided"
    assert _found(document) == [("attempt-f", "cost", "unit_differs")]


ROWS: dict[str, tuple[tuple[str | int, ...], Any, list[tuple[str, str, str]]]] = {
    "another state of the entry": (
        ("entries", 0, "terminal_state"),
        "abandoned",
        [("attempt-a", "", "terminal_state_differs")],
    ),
    "a stated state": (
        ("statement", "attempts", 2, "attempt", "terminal_state"),
        "completed",
        [("attempt-f", "", "stated_state_differs")],
    ),
    "a stated attempt that nobody made": (
        ("statement", "attempts", 2, "attempt", "attempt_id"),
        "attempt-x",
        [
            ("attempt-f", "", "attempt_not_stated"),
            ("attempt-x", "", "stated_attempt_unknown"),
        ],
    ),
    "a stated amount that is not complete": (
        ("statement", "attempts", 0, "amounts", 1, "complete"),
        False,
        [("attempt-a", "output_tokens", "stated_completeness_differs")],
    ),
    "a stated component that nobody declared": (
        ("statement", "attempts", 0, "amounts", 1, "component"),
        "input_tokens",
        [
            ("attempt-a", "input_tokens", "stated_amount_unknown"),
            ("attempt-a", "output_tokens", "amount_not_stated"),
        ],
    ),
    "a total that is not stated": (
        ("statement", "totals"),
        [amount("cost", "11", "EUR")],
        [("", "output_tokens", "amount_not_stated")],
    ),
    "a limit that is not stated": (
        ("statement", "budget"),
        [],
        [("", "cost", "limit_not_stated")],
    ),
    "a stated limit that the budget lacks": (
        ("budget",),
        [],
        [("", "cost", "stated_limit_unknown")],
    ),
    "a stated limit of another size": (
        ("statement", "budget", 0, "limit", "quantity"),
        "10.5",
        [("", "cost", "stated_limit_differs")],
    ),
}


@pytest.mark.parametrize("name", ROWS)
def test_each_difference_has_its_code(name: str) -> None:
    """Name the attempt, the component and the kind of one difference."""
    place, value, expected = ROWS[name]
    assert _found(changed(ledger(), place, value)) == expected


def _of_attempt_a(**changes: Any) -> dict[str, Any]:
    """Return a ledger without a statement whose first entry is changed."""
    document = ledger(statement=None)
    document["entries"][0].update(changes)
    return document


def test_an_attempt_without_an_entry_leaves_the_totals_open() -> None:
    """Give the attempt its amounts without a quantity, and never a zero."""
    document = ledger(statement=None)
    del document["entries"][2]
    result = account(_read(document))
    lost = result.attempts[2]
    assert lost.attempt.attempt_id == "attempt-f"
    assert [(item.quantity, item.complete) for item in lost.amounts] == [(None, False)] * 2
    assert _totals(result) == {"cost": ("8", False), "output_tokens": ("80", False)}
    assert result.budget[0].disposition == "undecided"
    assert _found(document) == [("attempt-f", "", "attempt_without_entry")]


@pytest.mark.parametrize(
    ("changes", "finding"),
    [
        ({"attempt_id": "attempt-x"}, ("attempt-x", "", "attempt_not_in_roster")),
        ({"request_sha256": digest("another")}, ("attempt-f", "", "entry_of_another_request")),
    ],
)
def test_a_foreign_entry_is_not_counted(
    changes: dict[str, str], finding: tuple[str, str, str]
) -> None:
    """Leave an entry out that belongs elsewhere, and call no total complete because of it."""
    document = ledger(statement=None)
    document["entries"].append({**entry("attempt-f", "failed", "90"), **changes})
    result = account(_read(document))
    assert _totals(result) == {"cost": ("11", False), "output_tokens": ("120", False)}
    assert all(item.complete for part in result.attempts for item in part.amounts)
    assert _found(document) == [finding]


def test_two_entries_of_one_attempt_are_not_counted() -> None:
    """Count neither of two entries for one attempt, also when they are equal."""
    document = ledger(statement=None)
    document["entries"].append(document["entries"][0])
    result = account(_read(document))
    assert _totals(result)["cost"] == ("7", False)
    assert result.attempts[0].amounts[0].quantity is None
    assert _found(document) == [("attempt-a", "", "attempt_with_several_entries")]


def test_a_missing_part_is_said_and_is_no_finding() -> None:
    """Add the known parts, and say that the sum is not complete."""
    known = [measured("cost", "1.5", "EUR"), measured("cost", "2.5", "EUR", source="host-b")]
    tokens = [measured("output_tokens", "0", "token")]
    document = _of_attempt_a(measured=known + tokens, missing=[missing("cost", source="host-c")])
    result = account(_read(document))
    assert [(str(item.quantity), item.complete) for item in result.attempts[0].amounts] == [
        ("4", False),
        ("0", True),
    ]
    assert _totals(result) == {"cost": ("11", False), "output_tokens": ("80", True)}
    assert _found(document) == []


def test_a_part_in_another_unit_leaves_the_amount_open() -> None:
    """Count what fits, and do not call the amount complete because of it."""
    costs = [measured("cost", "4", "EUR"), measured("cost", "9", "USD", source="host-b")]
    document = _of_attempt_a(measured=[*costs, measured("output_tokens", "40", "token")])
    result = account(_read(document))
    assert [(str(item.quantity), item.complete) for item in result.attempts[0].amounts] == [
        ("4", False),
        ("40", True),
    ]
    assert _found(document) == [("attempt-a", "cost", "unit_differs")]


def test_nothing_measured_is_never_zero() -> None:
    """Give no quantity to a total of which every part is missing."""
    lost = [missing("cost", "not_collected"), missing("output_tokens", "no_record")]
    entries = [entry(name, state, "0", measured=[], missing=lost) for name, state in STATES.items()]
    document = ledger(entries=entries, statement=None)
    result = account(_read(document))
    assert _totals(result) == {"cost": (None, False), "output_tokens": (None, False)}
    assert result.budget[0].disposition == "undecided"
    assert _found(document) == []


@pytest.mark.parametrize(
    ("cost", "lost", "disposition"),
    [
        ("2", False, "within"),
        ("2.000000000000000000000000000001", False, "exceeded"),
        ("2", True, "undecided"),
        ("3", True, "exceeded"),
    ],
)
def test_the_budget_follows_from_the_entries(cost: str, lost: bool, disposition: str) -> None:
    """Hold a complete total up to the limit within it, and a known part above it exceeded."""
    document = ledger(statement=None)
    document["entries"][2] = entry(
        "attempt-f", "failed", cost, missing=[missing("cost", source="host-b")] if lost else []
    )
    assert account(_read(document)).budget[0].disposition == disposition


def test_a_limit_that_fits_no_component_decides_nothing() -> None:
    """Report a limit in another unit, and one for a component that nobody declared."""
    limits = [{**LIMIT, "unit": "USD"}, {"component": "energy", "quantity": "0", "unit": "joule"}]
    document = ledger(budget=limits, statement=None)
    assert [item.disposition for item in account(_read(document)).budget] == ["undecided"] * 2
    assert _found(document) == [
        ("", "cost", "unit_differs"),
        ("", "energy", "component_not_declared"),
    ]


def test_an_entry_states_every_declared_component_and_no_other() -> None:
    """Report a component that an entry passes over, and one that nobody declared."""
    document = _of_attempt_a(
        measured=[measured("cost", "4", "EUR"), measured("disk", "1", "byte")],
        missing=[missing("energy")],
    )
    assert _totals(account(_read(document)))["output_tokens"] == ("80", False)
    assert _found(document) == [
        ("attempt-a", "disk", "component_not_declared"),
        ("attempt-a", "energy", "component_not_declared"),
        ("attempt-a", "output_tokens", "component_not_stated"),
    ]


def test_a_count_is_whole() -> None:
    """Leave half a token out of the sum, and keep a fraction of any other kind."""
    half = [measured("cost", "4", "EUR"), measured("output_tokens", "40.5", "token")]
    document = _of_attempt_a(measured=half)
    assert _totals(account(_read(document)))["output_tokens"] == ("80", False)
    assert _found(document) == [("attempt-a", "output_tokens", "count_not_whole")]
    document["components"][1]["kind"] = "amount"
    assert _totals(account(_read(document)))["output_tokens"] == ("120.5", True)
    assert _found(document) == []


def test_a_peak_is_the_largest_value() -> None:
    """Take the largest value of one attempt and of all, where a sum would mean nothing."""
    document = ledger(statement=None, budget=[])
    document["components"][1] = {"component": "peak_memory", "kind": "peak", "unit": "byte"}
    for item, sizes in zip(document["entries"], (("5", "7"), ("6",), ("2",)), strict=True):
        item["measured"][1:] = [
            measured("peak_memory", size, "byte", source=f"host-{at}")
            for at, size in enumerate(sizes)
        ]
    result = account(_read(document))
    assert [str(item.amounts[1].quantity) for item in result.attempts] == ["7", "6", "2"]
    assert _totals(result)["peak_memory"] == ("7", True)


def test_long_sums_are_exact() -> None:
    """Add amounts of 30 digits and of 30 decimals without rounding."""
    document = ledger(statement=None)
    costs = ("9" * 30, "0." + "0" * 29 + "1", "1")
    for item, cost in zip(document["entries"], costs, strict=True):
        item["measured"][0]["quantity"] = cost
    total = account(_read(document)).totals[0]
    assert total.quantity == Decimal("1" + "0" * 30 + "." + "0" * 29 + "1")


def test_findings_stand_in_one_order_and_once() -> None:
    """Order the findings by attempt, component and code, and repeat none."""
    document = ledger(statement=None)
    for item in document["entries"]:
        item["measured"] = [
            measured("disk", "1", "byte", source=source) for source in ("host-a", "host-b")
        ]
    found = findings(_read(document))
    assert found == tuple(sorted(set(found)))
    assert found[0] == Finding("attempt-a", "cost", "component_not_stated")
    assert len(found) == 9
