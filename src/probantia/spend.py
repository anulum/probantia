# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — account of a ledger and its differences
"""Derive the account of a ledger from its entries, and report what does not agree.

An amount is known only as far as it was measured. When a part is missing, the amount says that it
is not complete, and when nothing was measured it has no quantity: it is never zero for want of a
measurement. The budget follows from the totals alone. A known part above the limit exceeds it,
whatever else is missing; a complete total up to the limit is within it; everything else is
undecided. A stated account is compared line by line, because equal totals can hide entries that
were exchanged.

Examples
--------
>>> from decimal import Decimal
>>> from probantia.spend_entry import Entry, Interval, Measurement, Missing
>>> from probantia.spend_ledger import Attempt, Component, Ledger, Limit
>>> hour = Interval("2026-12-27T09:00:00Z", "2026-12-27T10:00:00Z")
>>> cost = Measurement("cost", "invoice", Decimal("4.10"), "EUR", "invoice_line", hour)
>>> ledger = Ledger(
...     request_sha256="0" * 64,
...     components=(Component("cost", "money", "EUR"),),
...     roster=(Attempt("run-1", "completed"), Attempt("run-2", "failed")),
...     entries=(
...         Entry("run-1", "completed", "0" * 64, (cost,), ()),
...         Entry("run-2", "failed", "0" * 64, (), (Missing("cost", "invoice", "no_record"),)),
...     ),
...     budget=(Limit("cost", Decimal(5), "EUR"),),
... )
>>> account(ledger).totals
(Amount(component='cost', quantity=Decimal('4.1'), unit='EUR', complete=False),)
>>> account(ledger).budget[0].disposition
'undecided'
>>> findings(ledger)
()
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from decimal import Context, Decimal
from functools import reduce
from typing import Literal

from probantia._spend_rules import SUMMED_DIGITS
from probantia.spend_entry import Entry, Measurement
from probantia.spend_ledger import (
    Account,
    Amount,
    AttemptAmounts,
    Component,
    Disposition,
    Ledger,
    Limit,
    LimitResult,
)

__all__ = ["Finding", "account", "findings"]

type FindingCode = Literal[
    "amount_not_stated",
    "attempt_not_in_roster",
    "attempt_not_stated",
    "attempt_with_several_entries",
    "attempt_without_entry",
    "component_not_declared",
    "component_not_stated",
    "count_not_whole",
    "entry_of_another_request",
    "limit_not_stated",
    "stated_amount_unknown",
    "stated_attempt_unknown",
    "stated_completeness_differs",
    "stated_disposition_differs",
    "stated_limit_differs",
    "stated_limit_unknown",
    "stated_quantity_differs",
    "stated_state_differs",
    "stated_unit_differs",
    "terminal_state_differs",
    "unit_differs",
]

#: Digits enough for every sum of a document: none is rounded.
_EXACT = Context(prec=4 * SUMMED_DIGITS)


@dataclass(frozen=True, slots=True, order=True)
class Finding:
    """One thing in a ledger that does not agree.

    Attributes
    ----------
    attempt_id : str
        The attempt it concerns, or an empty text for the totals and the budget.
    component : str
        The component it concerns, or an empty text for the whole attempt.
    code : FindingCode
        What does not agree.
    """

    attempt_id: str
    component: str
    code: FindingCode


def _counted(ledger: Ledger) -> dict[str, Entry]:
    """Return the entries that count: the only one of an attempt of the roster of this request."""
    own = [entry for entry in ledger.entries if entry.request_sha256 == ledger.request_sha256]
    several = Counter(entry.attempt_id for entry in own)
    roster = {attempt.attempt_id for attempt in ledger.roster}
    return {
        entry.attempt_id: entry
        for entry in own
        if several[entry.attempt_id] == 1 and entry.attempt_id in roster
    }


def _fault(component: Component, item: Measurement) -> FindingCode | None:
    """Say why a measurement cannot be added to its component."""
    if item.unit != component.unit:
        return "unit_differs"
    whole = item.quantity == item.quantity.to_integral_value(context=_EXACT)
    return None if whole or component.kind != "count" else "count_not_whole"


def _joined(component: Component, known: Iterable[Decimal | None]) -> Decimal | None:
    """Return the sum or the peak of what is known, or nothing when nothing is."""
    values = [value for value in known if value is not None]
    if not values:
        return None
    return max(values) if component.kind == "peak" else reduce(_EXACT.add, values)


def _amount(component: Component, entry: Entry | None) -> Amount:
    """Return what the entry of one attempt says about one component."""
    name, unit = component.component, component.unit
    if entry is None:
        return Amount(name, None, unit, complete=False)
    measured = [item for item in entry.measured if item.component == name]
    fitting = [item.quantity for item in measured if _fault(component, item) is None]
    lost = any(item.component == name for item in entry.missing)
    complete = bool(fitting) and len(fitting) == len(measured) and not lost
    return Amount(name, _joined(component, fitting), unit, complete=complete)


def _disposition(limit: Limit, totals: Mapping[str, Amount]) -> Disposition:
    """Derive what a limit says about the total of its component."""
    total = totals.get(limit.component)
    if total is None or total.unit != limit.unit or total.quantity is None:
        return "undecided"
    if total.quantity > limit.quantity:
        return "exceeded"
    return "within" if total.complete else "undecided"


def account(ledger: Ledger) -> Account:
    """Derive the amounts of every attempt, the totals and the budget from the entries.

    Every attempt of the roster has its amounts, also one without an entry. An entry counts when it
    is the only one for an attempt of the roster under the request of the ledger. An entry that
    does not count leaves every total incomplete, because what it states was used somewhere.

    Parameters
    ----------
    ledger : Ledger
        The ledger. Its stated account is not read.

    Returns
    -------
    Account
        The derived account.
    """
    counted = _counted(ledger)
    attempts = tuple(
        AttemptAmounts(
            attempt,
            tuple(_amount(item, counted.get(attempt.attempt_id)) for item in ledger.components),
        )
        for attempt in ledger.roster
    )
    all_count = len(counted) == len(ledger.entries)
    totals: dict[str, Amount] = {}
    for component in ledger.components:
        name = component.component
        parts = [part for item in attempts for part in item.amounts if part.component == name]
        quantity = _joined(component, (part.quantity for part in parts))
        complete = all_count and all(part.complete for part in parts)
        totals[name] = Amount(name, quantity, component.unit, complete=complete)
    budget = tuple(LimitResult(limit, _disposition(limit, totals)) for limit in ledger.budget)
    return Account(attempts, tuple(totals.values()), budget)


def _entry_findings(ledger: Ledger) -> Iterator[Finding]:
    """Compare the entries with the roster and the request."""
    states = {attempt.attempt_id: attempt.terminal_state for attempt in ledger.roster}
    several = Counter[str]()
    for entry in ledger.entries:
        name = entry.attempt_id
        if entry.request_sha256 != ledger.request_sha256:
            yield Finding(name, "", "entry_of_another_request")
            continue
        several[name] += 1
        if name not in states:
            yield Finding(name, "", "attempt_not_in_roster")
        elif entry.terminal_state != states[name]:
            yield Finding(name, "", "terminal_state_differs")
    for name in states:
        if several[name] > 1:
            yield Finding(name, "", "attempt_with_several_entries")
        elif not several[name]:
            yield Finding(name, "", "attempt_without_entry")


def _component_findings(ledger: Ledger) -> Iterator[Finding]:
    """Compare the statements of the entries and the limits with the declared components."""
    components = {item.component: item for item in ledger.components}
    for entry in ledger.entries:
        name = entry.attempt_id
        stated = {item.component for item in entry.measured}
        stated.update(item.component for item in entry.missing)
        for component in stated - components.keys():
            yield Finding(name, component, "component_not_declared")
        for component in components.keys() - stated:
            yield Finding(name, component, "component_not_stated")
        for item in entry.measured:
            declared = components.get(item.component)
            fault = None if declared is None else _fault(declared, item)
            if fault is not None:
                yield Finding(name, item.component, fault)
    for limit in ledger.budget:
        declared = components.get(limit.component)
        if declared is None:
            yield Finding("", limit.component, "component_not_declared")
        elif declared.unit != limit.unit:
            yield Finding("", limit.component, "unit_differs")


def _amount_findings(
    attempt_id: str, derived: tuple[Amount, ...], stated: tuple[Amount, ...]
) -> Iterator[Finding]:
    """Compare the stated amounts of one attempt, or the stated totals, with the derived ones."""
    ours = {item.component: item for item in derived}
    theirs = {item.component: item for item in stated}
    for name in ours.keys() - theirs.keys():
        yield Finding(attempt_id, name, "amount_not_stated")
    for name in theirs.keys() - ours.keys():
        yield Finding(attempt_id, name, "stated_amount_unknown")
    for name in ours.keys() & theirs.keys():
        if theirs[name].unit != ours[name].unit:
            yield Finding(attempt_id, name, "stated_unit_differs")
        if theirs[name].quantity != ours[name].quantity:
            yield Finding(attempt_id, name, "stated_quantity_differs")
        if theirs[name].complete != ours[name].complete:
            yield Finding(attempt_id, name, "stated_completeness_differs")


def _attempt_findings(derived: Account, stated: Account) -> Iterator[Finding]:
    """Compare the stated amounts of every attempt with the derived ones."""
    ours = {item.attempt.attempt_id: item for item in derived.attempts}
    theirs = {item.attempt.attempt_id: item for item in stated.attempts}
    for name in ours.keys() - theirs.keys():
        yield Finding(name, "", "attempt_not_stated")
    for name in theirs.keys() - ours.keys():
        yield Finding(name, "", "stated_attempt_unknown")
    for name in ours.keys() & theirs.keys():
        if theirs[name].attempt != ours[name].attempt:
            yield Finding(name, "", "stated_state_differs")
        yield from _amount_findings(name, ours[name].amounts, theirs[name].amounts)


def _budget_findings(derived: Account, stated: Account) -> Iterator[Finding]:
    """Compare the stated limits and their dispositions with the derived ones."""
    ours = {item.limit.component: item for item in derived.budget}
    theirs = {item.limit.component: item for item in stated.budget}
    for name in ours.keys() - theirs.keys():
        yield Finding("", name, "limit_not_stated")
    for name in theirs.keys() - ours.keys():
        yield Finding("", name, "stated_limit_unknown")
    for name in ours.keys() & theirs.keys():
        if theirs[name].limit != ours[name].limit:
            yield Finding("", name, "stated_limit_differs")
        if theirs[name].disposition != ours[name].disposition:
            yield Finding("", name, "stated_disposition_differs")


def findings(ledger: Ledger) -> tuple[Finding, ...]:
    """Report everything in a ledger that does not agree.

    The entries are compared with the roster, the request and the components, and a stated account
    with the one that :func:`account` derives. A missing measurement with its reason, an incomplete
    total and an exceeded budget are no findings: the ledger states them as they are.

    Parameters
    ----------
    ledger : Ledger
        The ledger.

    Returns
    -------
    tuple[Finding, ...]
        Each finding once, ordered by attempt, component and code.
    """
    found = {*_entry_findings(ledger), *_component_findings(ledger)}
    if ledger.statement is not None:
        derived = account(ledger)
        found.update(_attempt_findings(derived, ledger.statement))
        found.update(_amount_findings("", derived.totals, ledger.statement.totals))
        found.update(_budget_findings(derived, ledger.statement))
    return tuple(sorted(found))
