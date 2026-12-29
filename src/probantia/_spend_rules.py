# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — rules of the single values of a spend entry
"""The rules for the texts and the amounts of a spend entry.

An amount is an exact decimal with one spelling: no sign, no exponent, no leading zero and no zero
at the end of a fraction. A time is a whole second in UTC. Everything else is a word of a closed
list or a short identifier in which no sentence can stand.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal

from probantia.spend_error import SpendError

#: The most digits before the point: of one measurement or limit, and of a sum of them.
MEASURED_DIGITS = 30
SUMMED_DIGITS = 40
#: The most digits after the point, which no sum increases.
_FRACTION_DIGITS = 30

_QUANTITY = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]{0,29}[1-9])?")
WORD = re.compile(r"[a-z][a-z0-9_]{0,63}")
LABEL = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")
CURRENCY = re.compile(r"[A-Z]{3}")
UNIT = re.compile(rf"{WORD.pattern}|{CURRENCY.pattern}")
DIGEST = re.compile(r"[0-9a-f]{64}")
# A day ends at 23:59:59. Python 3.14 also reads 24:00:00, a second spelling of the next midnight.
_UTC_SECOND = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3])(?::[0-5][0-9]){2}Z")


@contextmanager
def placed(where: str) -> Generator[None]:
    """Put the place of an object in front of the field that a refusal names."""
    try:
        yield
    except SpendError as error:
        raise SpendError(error.code, f"{where}.{error.detail}") from None


def matching(text: str, name: str, pattern: re.Pattern[str]) -> str:
    """Return a text of the given form."""
    if pattern.fullmatch(text) is None:
        raise SpendError("invalid_value", f"{name} has an invalid form")
    return text


def choice[T: str](text: str, name: str, options: tuple[T, ...]) -> T:
    """Return a text as one word of a closed list."""
    for option in options:
        if text == option:
            return option
    raise SpendError("invalid_value", f"{name} is none of: {', '.join(options)}")


def utc_second(text: str, name: str) -> datetime:
    """Return the time that a text such as ``2026-12-27T09:00:00Z`` states."""
    stated = matching(text, name, _UTC_SECOND)
    try:
        return datetime.fromisoformat(stated)
    except ValueError:
        raise SpendError("invalid_value", f"{name} is not a time of the calendar") from None


def quantity_text(value: Decimal) -> str:
    """Return the one spelling of an exact decimal."""
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def read_quantity(text: str, name: str) -> Decimal:
    """Return the amount that a text states in its one spelling."""
    return Decimal(matching(text, name, _QUANTITY))


def exact_quantity(value: object, name: str, digits: int) -> Decimal:
    """Return an amount in the form in which equal amounts are written alike.

    A binary fraction is refused, because it is seldom the number that its author wrote.
    """
    if not isinstance(value, Decimal):
        raise SpendError("wrong_type", f"{name} must be an exact decimal")
    # The size comes first: an exponent can state a number that is too long to be written out.
    if value.is_finite() and -_FRACTION_DIGITS <= value.adjusted() < digits:
        text = quantity_text(value)
        if _QUANTITY.fullmatch(text) is not None:
            return Decimal(text)
    raise SpendError(
        "invalid_value",
        f"{name} is negative, not finite, or has more than {digits} digits before the point"
        f" or {_FRACTION_DIGITS} after it",
    )


def once[T](items: Iterable[T], name: str, key: Callable[[T], tuple[str, ...]]) -> tuple[T, ...]:
    """Return a set in the order of its keys and refuse it when two members have one key."""
    listed = sorted(items, key=key)
    if len({key(item) for item in listed}) != len(listed):
        raise SpendError("duplicate_member", f"{name} names one thing twice")
    return tuple(listed)


def filled[T](items: tuple[T, ...], name: str) -> tuple[T, ...]:
    """Return a set that has a member."""
    if not items:
        raise SpendError("empty_set", f"{name} has no member")
    return items
