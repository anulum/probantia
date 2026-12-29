# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — values of a spend entry and a ledger
"""Check what the values of an entry and of a ledger refuse and in which order they stand."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import FrozenInstanceError
from decimal import Decimal
from multiprocessing import get_context
from typing import cast

import pytest
from typeguard import suppress_type_checks

from probantia.spend_entry import Entry, Interval, Measurement, Missing, Reading
from probantia.spend_error import SpendError
from probantia.spend_ledger import (
    Account,
    Amount,
    Attempt,
    AttemptAmounts,
    Component,
    Ledger,
    Limit,
    LimitResult,
)

REQUEST = "a" * 64


def _cost(quantity: Decimal, source: str = "invoice", component: str = "cost") -> Measurement:
    hour = Interval("2026-12-27T09:00:00Z", "2026-12-27T10:00:00Z")
    return Measurement(component, source, quantity, "EUR", "invoice_line", hour)


@pytest.mark.parametrize(
    ("given", "kept"),
    [
        ("12.50", "12.5"),
        ("1E+2", "100"),
        ("0.000", "0"),
        ("0E+5", "0"),
        ("1E-30", "0." + "0" * 29 + "1"),
        ("9" * 30 + ".5", "9" * 30 + ".5"),
        ("1." + "0" * 60, "1"),
    ],
)
def test_equal_quantities_have_one_spelling(given: str, kept: str) -> None:
    """Keep an exact decimal in the one form that the document states."""
    assert format(_cost(Decimal(given)).quantity, "f") == kept


@pytest.mark.parametrize(
    "given",
    ["-1", "-0", "NaN", "sNaN", "Infinity", "-Infinity", "1E+30", "1E-31", "1E+999999999"],
)
def test_a_quantity_out_of_bounds_is_refused(given: str) -> None:
    """Refuse what is negative, not finite or too long, without writing it out."""
    with pytest.raises(SpendError) as caught:
        _cost(Decimal(given))
    assert caught.value.args == (
        "invalid_value",
        "quantity is negative, not finite, or has more than 30 digits before the point"
        " or 30 after it",
    )


@pytest.mark.parametrize("given", [0.1, 1, True, "1", None])
def test_only_an_exact_decimal_is_a_quantity(given: object) -> None:
    """Refuse a binary fraction and everything else that is no exact decimal."""
    with suppress_type_checks(), pytest.raises(SpendError) as caught:
        _cost(cast("Decimal", given))
    assert str(caught.value) == "wrong_type: quantity must be an exact decimal"


def test_a_total_may_be_longer_than_a_measurement() -> None:
    """Bound a limit like a measurement, and a sum of many measurements more widely."""
    long = Decimal("9" * 40)
    assert Amount("cost", long, "EUR", complete=True).quantity == long
    for make in (lambda: Limit("cost", long, "EUR"), lambda: _cost(long)):
        with pytest.raises(SpendError, match="quantity"):
            make()
    with pytest.raises(SpendError, match="40 digits"):
        Amount("cost", Decimal("1E+40"), "EUR", complete=True)


def test_a_value_cannot_be_changed() -> None:
    """Refuse to change a measurement after it was checked."""
    cost = _cost(Decimal(4))
    name = "quantity"
    with pytest.raises(FrozenInstanceError):
        setattr(cost, name, Decimal(3))
    assert cost == _cost(Decimal("4.0"))


def test_a_refusal_crosses_to_another_process() -> None:
    """Keep the code and the detail when a process of a pool refuses a value."""
    with ProcessPoolExecutor(1, get_context("spawn")) as pool:
        there = pool.submit(Attempt, "two words", "failed").exception(timeout=300)
    assert isinstance(there, SpendError)
    assert (there.code, there.detail) == ("invalid_value", "attempt_id has an invalid form")
    assert str(there) == "invalid_value: attempt_id has an invalid form"


def test_the_order_of_a_set_makes_no_difference() -> None:
    """Order every set of an entry, a reading, an account and a ledger."""
    costs = (_cost(Decimal(1), "b"), _cost(Decimal(2), "a"), _cost(Decimal(3), "a", "fee"))
    lost = (
        Missing("energy", "a", "no_record"),
        Missing("energy", "a", "no_meter"),
        Missing("cost", "b", "no_meter"),
    )
    assert Reading(costs, lost) == Reading(costs[::-1], lost[::-1])
    first = Entry("run-1", "failed", REQUEST, costs, lost)
    assert first == Entry("run-1", "failed", REQUEST, costs[::-1], lost[::-1])
    assert [(item.component, item.source) for item in first.measured] == [
        ("cost", "a"),
        ("cost", "b"),
        ("fee", "a"),
    ]
    assert [item.reason for item in first.missing] == ["no_meter", "no_meter", "no_record"]
    totals = (Amount("fee", Decimal(1), "EUR", True), Amount("cost", None, "EUR", complete=False))
    runs = (Attempt("run-2", "completed"), Attempt("run-1", "failed"))
    stated = tuple(AttemptAmounts(run, totals) for run in runs)
    limits = (Limit("fee", Decimal(1), "EUR"), Limit("cost", Decimal(1), "EUR"))
    results = tuple(LimitResult(limit, "undecided") for limit in limits)
    account = Account(stated, totals, results)
    assert account == Account(
        tuple(AttemptAmounts(run, totals[::-1]) for run in runs[::-1]), totals[::-1], results[::-1]
    )
    assert [item.attempt.attempt_id for item in account.attempts] == ["run-1", "run-2"]
    assert [item.component for item in account.totals] == ["cost", "fee"]
    components = (Component("fee", "money", "EUR"), Component("cost", "money", "EUR"))
    assert Ledger(REQUEST, components, runs, (first,), limits, account) == Ledger(
        REQUEST, components[::-1], runs[::-1], (first,), limits[::-1], account
    )
