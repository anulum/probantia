# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — ledger of all attempts of one request
"""State the spend of all attempts of one request, with its budget and a stated account.

The roster names every attempt that was made, and the components say what is accounted for and in
which unit. The entries say what each attempt used. A ledger may carry an account that someone
stated; :mod:`probantia.spend` derives the account from the entries and compares the two.

Examples
--------
>>> Component("cost", "money", "EUR").unit
'EUR'
>>> Component("cost", "money", "euro")
Traceback (most recent call last):
...
probantia.spend_error.SpendError: field_state_mismatch: unit of money must be a currency, and only of money
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from probantia._spend_rules import (
    CURRENCY,
    DIGEST,
    IDENTIFIER,
    MEASURED_DIGITS,
    SUMMED_DIGITS,
    UNIT,
    WORD,
    choice,
    exact_quantity,
    filled,
    matching,
    once,
)
from probantia.spend_entry import TERMINAL_STATES, Entry, TerminalState
from probantia.spend_error import SpendError

__all__ = [
    "DISPOSITIONS",
    "KINDS",
    "Account",
    "Amount",
    "Attempt",
    "AttemptAmounts",
    "Component",
    "Ledger",
    "Limit",
    "LimitResult",
]

type Kind = Literal["amount", "count", "money", "peak"]
type Disposition = Literal["within", "exceeded", "undecided"]

#: What kind of quantity a component is.
KINDS: tuple[Kind, ...] = ("amount", "count", "money", "peak")
#: What a limit of the budget says about the total.
DISPOSITIONS: tuple[Disposition, ...] = ("within", "exceeded", "undecided")


@dataclass(frozen=True, slots=True)
class Attempt:
    """An attempt that was made, as the roster names it.

    Attributes
    ----------
    attempt_id : str
        The identity of the attempt.
    terminal_state : TerminalState
        How the attempt ended.

    Raises
    ------
    SpendError
        When a text has another form.
    """

    attempt_id: str
    terminal_state: TerminalState

    def __post_init__(self) -> None:
        """Check the identity and the state."""
        matching(self.attempt_id, "attempt_id", IDENTIFIER)
        choice(self.terminal_state, "terminal_state", TERMINAL_STATES)


@dataclass(frozen=True, slots=True)
class Component:
    """Something that is accounted for.

    Attributes
    ----------
    component : str
        The name that measurements use.
    kind : Kind
        ``count`` for whole numbers that are added, ``amount`` for other quantities that are added,
        ``money`` for one currency, and ``peak`` for a quantity of which the largest value counts.
    unit : str
        The one unit in which the component is added up. Nothing is converted.

    Raises
    ------
    SpendError
        When a text has another form, or a unit is a currency where the kind is not money.
    """

    component: str
    kind: Kind
    unit: str

    def __post_init__(self) -> None:
        """Check each word, and that money and a currency go together."""
        matching(self.component, "component", WORD)
        choice(self.kind, "kind", KINDS)
        matching(self.unit, "unit", UNIT)
        if (CURRENCY.fullmatch(self.unit) is not None) != (self.kind == "money"):
            raise SpendError(
                "field_state_mismatch", "unit of money must be a currency, and only of money"
            )


@dataclass(frozen=True, slots=True)
class Limit:
    """The most that a budget allows of one component, over all attempts.

    Attributes
    ----------
    component : str
        The component.
    quantity : Decimal
        The largest total that is still within the budget.
    unit : str
        The unit of the limit.

    Raises
    ------
    SpendError
        When a text has another form, or the quantity is negative, not exact or too long.
    """

    component: str
    quantity: Decimal
    unit: str

    def __post_init__(self) -> None:
        """Check each text and keep the quantity in its one spelling."""
        matching(self.component, "component", WORD)
        exact = exact_quantity(self.quantity, "quantity", MEASURED_DIGITS)
        object.__setattr__(self, "quantity", exact)
        matching(self.unit, "unit", UNIT)


@dataclass(frozen=True, slots=True)
class Amount:
    """The part of a component that is known, and whether it is all of it.

    Attributes
    ----------
    component : str
        The component.
    quantity : Decimal | None
        The sum or the peak of what was measured, or ``None`` when nothing was.
    unit : str
        The unit of the component.
    complete : bool
        ``False`` when something is missing, so that the true amount may be larger.

    Raises
    ------
    SpendError
        When a text has another form, the quantity is negative, not exact or too long, or an
        amount without a quantity is called complete.
    """

    component: str
    quantity: Decimal | None
    unit: str
    complete: bool

    def __post_init__(self) -> None:
        """Check each text, and that nothing measured is never called complete."""
        matching(self.component, "component", WORD)
        matching(self.unit, "unit", UNIT)
        if self.quantity is not None:
            exact = exact_quantity(self.quantity, "quantity", SUMMED_DIGITS)
            object.__setattr__(self, "quantity", exact)
        elif self.complete:
            raise SpendError("field_state_mismatch", "complete is true without a quantity")


@dataclass(frozen=True, slots=True)
class AttemptAmounts:
    """The amounts of one attempt.

    Attributes
    ----------
    attempt : Attempt
        The attempt with its state.
    amounts : tuple[Amount, ...]
        One amount for each component.

    Raises
    ------
    SpendError
        When a component stands twice.
    """

    attempt: Attempt
    amounts: tuple[Amount, ...]

    def __post_init__(self) -> None:
        """Order the amounts, so that their first order makes no difference."""
        object.__setattr__(self, "amounts", _by_component(self.amounts, "amounts"))


@dataclass(frozen=True, slots=True)
class LimitResult:
    """What one limit of the budget says about the total.

    Attributes
    ----------
    limit : Limit
        The limit.
    disposition : Disposition
        ``within``, ``exceeded``, or ``undecided`` when something is missing.

    Raises
    ------
    SpendError
        When the disposition is another word.
    """

    limit: Limit
    disposition: Disposition

    def __post_init__(self) -> None:
        """Check the word."""
        choice(self.disposition, "disposition", DISPOSITIONS)


def _by_component[T: (Amount, Component, Limit)](items: tuple[T, ...], name: str) -> tuple[T, ...]:
    return once(items, name, lambda item: (item.component,))


@dataclass(frozen=True, slots=True)
class Account:
    """The amounts of every attempt, their totals and what the budget says.

    Attributes
    ----------
    attempts : tuple[AttemptAmounts, ...]
        The amounts of each attempt.
    totals : tuple[Amount, ...]
        One amount for each component, over all attempts.
    budget : tuple[LimitResult, ...]
        One result for each limit.

    Raises
    ------
    SpendError
        When an attempt or a component stands twice.
    """

    attempts: tuple[AttemptAmounts, ...]
    totals: tuple[Amount, ...]
    budget: tuple[LimitResult, ...]

    def __post_init__(self) -> None:
        """Order each set, so that its first order makes no difference."""
        attempts = once(self.attempts, "attempts", lambda item: (item.attempt.attempt_id,))
        object.__setattr__(self, "attempts", attempts)
        object.__setattr__(self, "totals", _by_component(self.totals, "totals"))
        budget = once(self.budget, "budget", lambda item: (item.limit.component,))
        object.__setattr__(self, "budget", budget)


@dataclass(frozen=True, slots=True)
class Ledger:
    """The entries of one request with its roster, its components and its budget.

    Attributes
    ----------
    request_sha256 : str
        The SHA-256 of the request.
    components : tuple[Component, ...]
        What is accounted for, at least one component.
    roster : tuple[Attempt, ...]
        Every attempt that was made, at least one, whatever its end was.
    entries : tuple[Entry, ...]
        What the attempts used. An entry that is missing, stands twice or belongs elsewhere is
        kept, because it is a difference to report and no fault of the form.
    budget : tuple[Limit, ...]
        The limits, at most one for each component.
    statement : Account | None
        The account that somebody stated, or ``None``.

    Raises
    ------
    SpendError
        When the digest has another form, a component, an attempt or a limit stands twice, or
        there is no component or no attempt.
    """

    request_sha256: str
    components: tuple[Component, ...]
    roster: tuple[Attempt, ...]
    entries: tuple[Entry, ...]
    budget: tuple[Limit, ...] = ()
    statement: Account | None = None

    def __post_init__(self) -> None:
        """Check the digest and order each set except the entries, which may repeat."""
        matching(self.request_sha256, "request_sha256", DIGEST)
        components = filled(_by_component(self.components, "components"), "components")
        object.__setattr__(self, "components", components)
        roster = filled(once(self.roster, "roster", lambda item: (item.attempt_id,)), "roster")
        object.__setattr__(self, "roster", roster)
        object.__setattr__(self, "budget", _by_component(self.budget, "budget"))
