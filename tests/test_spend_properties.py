# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — laws of the account of a ledger
"""Hold the account of generated ledgers to its laws."""

from __future__ import annotations

from dataclasses import replace
from decimal import Context, Decimal
from fractions import Fraction
from pathlib import Path
from random import Random

from hypothesis import assume, given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir

from probantia.spend import account, findings
from probantia.spend_entry import (
    MISSING_REASONS,
    TERMINAL_STATES,
    Entry,
    Interval,
    Measurement,
    Missing,
)
from probantia.spend_ledger import Attempt, Component, Ledger, Limit
from probantia.spend_record import ledger_bytes, ledger_sha256, parse_ledger

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run.
PROFILE = settings(database=None, deadline=None, max_examples=200)
HOUR = Interval("2026-12-27T09:00:00Z", "2026-12-27T10:00:00Z")
REQUEST = "b" * 64
COMPONENTS = (Component("cost", "money", "EUR"), Component("energy", "amount", "joule"))
SOURCES = ("host-a", "host-b")
QUANTITIES = st.decimals(min_value=0, max_value=10**9, places=4, allow_nan=False)
REASONS = st.sampled_from([word for word in MISSING_REASONS if word != "held_by_another_owner"])


@st.composite
def _entry(draw: st.DrawFn, attempt: Attempt) -> Entry:
    """Draw an entry that states every component, measured or missing at each source."""
    measured: list[Measurement] = []
    missing: list[Missing] = []
    for part in COMPONENTS:
        for source in draw(st.lists(st.sampled_from(SOURCES), min_size=1, unique=True)):
            quantity = draw(st.none() | QUANTITIES)
            if quantity is None:
                missing.append(Missing(part.component, source, draw(REASONS)))
            else:
                measured.append(
                    Measurement(part.component, source, quantity, part.unit, "invoice_line", HOUR)
                )
    return Entry(
        attempt.attempt_id, attempt.terminal_state, REQUEST, tuple(measured), tuple(missing)
    )


@st.composite
def ledgers(draw: st.DrawFn) -> Ledger:
    """Draw a ledger whose entries fit its roster."""
    states = draw(st.lists(st.sampled_from(TERMINAL_STATES), min_size=1, max_size=5))
    roster = tuple(Attempt(f"run-{at}", state) for at, state in enumerate(states))
    entries = tuple(draw(_entry(attempt)) for attempt in roster)
    limit = Limit("cost", draw(QUANTITIES), "EUR")
    return Ledger(REQUEST, COMPONENTS, roster, entries, (limit,))


@PROFILE
@given(ledgers())
def test_a_total_is_the_sum_of_what_was_measured(ledger: Ledger) -> None:
    """Add exact fractions apart from the account, and find the same totals and gaps."""
    for total in account(ledger).totals:
        known = [
            Fraction(item.quantity)
            for entry in ledger.entries
            for item in entry.measured
            if item.component == total.component
        ]
        lost = [
            item
            for entry in ledger.entries
            for item in entry.missing
            if item.component == total.component
        ]
        assert (total.quantity is None) == (not known)
        assert total.quantity is None or Fraction(total.quantity) == sum(known)
        assert total.complete == (not lost)


@PROFILE
@given(ledgers())
def test_the_derived_account_agrees_with_itself(ledger: Ledger) -> None:
    """Find nothing in a ledger that states its own account, before and after a file."""
    whole = replace(ledger, statement=account(ledger))
    assert findings(whole) == ()
    again = parse_ledger(ledger_bytes(whole))
    assert again.statement == whole.statement
    assert ledger_sha256(again) == ledger_sha256(whole)


@PROFILE
@given(ledgers(), st.randoms(use_true_random=False))
def test_the_order_of_the_entries_makes_no_difference(ledger: Ledger, order: Random) -> None:
    """Give one account and one digest to every order of the entries."""
    entries = tuple(sorted(ledger.entries, key=lambda _: order.random()))
    moved = replace(ledger, entries=entries)
    assert account(moved) == account(ledger)
    assert ledger_sha256(moved) == ledger_sha256(ledger)


@PROFILE
@given(ledgers(), st.data())
def test_less_knowledge_never_brings_a_ledger_within_its_budget(
    ledger: Ledger, data: st.DataObject
) -> None:
    """Turn one measurement into a gap: the budget is then exceeded or undecided."""
    measured = [item for item in ledger.entries if item.measured]
    assume(measured)
    whose = data.draw(st.sampled_from(measured))
    lost = data.draw(st.sampled_from(whose.measured))
    poorer = replace(
        whose,
        measured=tuple(item for item in whose.measured if item != lost),
        missing=(*whose.missing, Missing(lost.component, lost.source, "not_recorded")),
    )
    entries = tuple(poorer if item is whose else item for item in ledger.entries)
    before, after = account(ledger), account(replace(ledger, entries=entries))
    at = [item.component for item in after.totals].index(lost.component)
    assert not after.totals[at].complete
    assert (after.totals[at].quantity or Decimal(0)) <= (before.totals[at].quantity or Decimal(0))
    if lost.component == "cost":
        assert after.budget[0].disposition != "within"


@PROFILE
@given(ledgers(), st.data())
def test_one_changed_quantity_is_found(ledger: Ledger, data: st.DataObject) -> None:
    """Report a stated amount that differs, wherever it stands and by however little."""
    derived = account(ledger)
    at = data.draw(st.integers(0, len(derived.attempts) - 1))
    attempt = derived.attempts[at]
    amount = data.draw(st.sampled_from(attempt.amounts))
    more = Context(prec=60).add(amount.quantity or Decimal(0), Decimal("1E-30"))
    other = replace(amount, quantity=more)
    changed = replace(
        attempt, amounts=tuple(other if item is amount else item for item in attempt.amounts)
    )
    attempts = tuple(changed if item is attempt else item for item in derived.attempts)
    found = findings(replace(ledger, statement=replace(derived, attempts=attempts)))
    assert [(item.attempt_id, item.component, item.code) for item in found] == [
        (attempt.attempt.attempt_id, amount.component, "stated_quantity_differs")
    ]
