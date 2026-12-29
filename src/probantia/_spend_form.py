# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — strict JSON form of the spend values
"""Read the spend values from JSON values and turn them back into them.

One reader takes the members of a closed object by name. What it does not find, what has another
type, and what is left over are refused with the place and the rule, never with what stands there.
An array of the form is a set: its order says nothing, so the canonical bytes put it in order.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import fields, is_dataclass
from decimal import Decimal
from typing import Literal, cast

from probantia._spend_rules import choice, placed, quantity_text, read_quantity
from probantia._strict_json import JsonValue, canonical_bytes
from probantia.spend_entry import (
    MISSING_REASONS,
    TERMINAL_STATES,
    Entry,
    Interval,
    Measurement,
    Missing,
    MissingReason,
    OwnerRecord,
    TerminalState,
)
from probantia.spend_error import SpendError
from probantia.spend_ledger import (
    DISPOSITIONS,
    KINDS,
    Account,
    Amount,
    Attempt,
    AttemptAmounts,
    Component,
    Disposition,
    Kind,
    Ledger,
    Limit,
    LimitResult,
)

#: The one schema of both documents, which their member ``record`` tells apart.
SCHEMA_ID = "probantia.spend_entry.v1"


class _Members:
    """The members of one closed object, taken by name; :meth:`close` refuses what is left."""

    def __init__(self, value: JsonValue, where: str) -> None:
        if not isinstance(value, dict):
            raise SpendError("wrong_type", f"{where} must be an object")
        self._left = dict(value)
        self._where = where

    def take(self, name: str) -> tuple[JsonValue, str]:
        """Return a member, which must exist, with its place."""
        if name not in self._left:
            raise SpendError("missing_field", f"{self._where} lacks {name}")
        return self._left.pop(name), f"{self._where}.{name}"

    def close(self) -> None:
        """Refuse a member that no reader has taken."""
        if self._left:
            raise SpendError("unexpected_field", f"{self._where} has an unexpected field")

    def text(self, name: str) -> str:
        """Return a string."""
        value, where = self.take(name)
        if not isinstance(value, str):
            raise SpendError("wrong_type", f"{where} must be a string")
        return value

    def choice[T: str](self, name: str, options: tuple[T, ...]) -> T:
        """Return a string as one word of a closed list."""
        return choice(self.text(name), f"{self._where}.{name}", options)

    def quantity(self, name: str) -> Decimal:
        """Return the exact decimal that a string states."""
        return read_quantity(self.text(name), f"{self._where}.{name}")

    def flag(self, name: str) -> bool:
        """Return a boolean."""
        value, where = self.take(name)
        if not isinstance(value, bool):
            raise SpendError("wrong_type", f"{where} must be a boolean")
        return value

    def part[T](self, name: str, read: Callable[[JsonValue, str], T]) -> T:
        """Return what a reader makes of the member and its place."""
        return read(*self.take(name))

    def maybe[T](self, name: str, read: Callable[[str], T]) -> T | None:
        """Return ``None`` for a null member and what the reader makes of any other."""
        if name in self._left and self._left[name] is None:
            del self._left[name]
            return None
        return read(name)

    def each[T](self, name: str, read: Callable[[JsonValue, str], T]) -> tuple[T, ...]:
        """Return what a reader makes of each member of an array."""
        value, where = self.take(name)
        if not isinstance(value, list):
            raise SpendError("wrong_type", f"{where} must be an array")
        return tuple(read(item, f"{where}[{at}]") for at, item in enumerate(value))


def _interval(value: JsonValue, where: str) -> Interval:
    members = _Members(value, where)
    started, ended = members.text("started_utc"), members.text("ended_utc")
    members.close()
    with placed(where):
        return Interval(started, ended)


def _measurement(value: JsonValue, where: str) -> Measurement:
    members = _Members(value, where)
    component, source = members.text("component"), members.text("source")
    quantity, unit = members.quantity("quantity"), members.text("unit")
    method, interval = members.text("method"), members.part("interval", _interval)
    members.close()
    with placed(where):
        return Measurement(component, source, quantity, unit, method, interval)


def _owner_record(value: JsonValue, where: str) -> OwnerRecord:
    members = _Members(value, where)
    owner, sha256 = members.text("owner"), members.text("sha256")
    members.close()
    with placed(where):
        return OwnerRecord(owner, sha256)


def _missing(value: JsonValue, where: str) -> Missing:
    members = _Members(value, where)
    component, source = members.text("component"), members.text("source")
    reason: MissingReason = members.choice("reason", MISSING_REASONS)
    record = members.maybe("owner_record", lambda name: members.part(name, _owner_record))
    members.close()
    with placed(where):
        return Missing(component, source, reason, record)


def _attempt(value: JsonValue, where: str) -> Attempt:
    members = _Members(value, where)
    attempt_id = members.text("attempt_id")
    terminal_state: TerminalState = members.choice("terminal_state", TERMINAL_STATES)
    members.close()
    with placed(where):
        return Attempt(attempt_id, terminal_state)


def _component(value: JsonValue, where: str) -> Component:
    members = _Members(value, where)
    component = members.text("component")
    kind: Kind = members.choice("kind", KINDS)
    unit = members.text("unit")
    members.close()
    with placed(where):
        return Component(component, kind, unit)


def _limit(value: JsonValue, where: str) -> Limit:
    members = _Members(value, where)
    component, quantity = members.text("component"), members.quantity("quantity")
    unit = members.text("unit")
    members.close()
    with placed(where):
        return Limit(component, quantity, unit)


def _amount(value: JsonValue, where: str) -> Amount:
    members = _Members(value, where)
    component, quantity = members.text("component"), members.maybe("quantity", members.quantity)
    unit, complete = members.text("unit"), members.flag("complete")
    members.close()
    with placed(where):
        return Amount(component, quantity, unit, complete)


def _attempt_amounts(value: JsonValue, where: str) -> AttemptAmounts:
    members = _Members(value, where)
    attempt, amounts = members.part("attempt", _attempt), members.each("amounts", _amount)
    members.close()
    with placed(where):
        return AttemptAmounts(attempt, amounts)


def _limit_result(value: JsonValue, where: str) -> LimitResult:
    members = _Members(value, where)
    limit = members.part("limit", _limit)
    disposition: Disposition = members.choice("disposition", DISPOSITIONS)
    members.close()
    return LimitResult(limit, disposition)


def _account(value: JsonValue, where: str) -> Account:
    members = _Members(value, where)
    attempts = members.each("attempts", _attempt_amounts)
    totals, budget = members.each("totals", _amount), members.each("budget", _limit_result)
    members.close()
    with placed(where):
        return Account(attempts, totals, budget)


def _heading(value: JsonValue, where: str, record: Literal["entry", "ledger"]) -> _Members:
    """Return the members of a document after its schema and its kind."""
    members = _Members(value, where)
    if members.text("schema_id") != SCHEMA_ID:
        raise SpendError("wrong_schema", f"{where}.schema_id is not {SCHEMA_ID}")
    if members.text("record") != record:
        raise SpendError("wrong_schema", f"{where}.record is not {record}")
    return members


def read_entry(value: JsonValue, where: str) -> Entry:
    """Read an entry, which has the same form alone and in a ledger."""
    members = _heading(value, where, "entry")
    attempt_id = members.text("attempt_id")
    terminal_state: TerminalState = members.choice("terminal_state", TERMINAL_STATES)
    request_sha256 = members.text("request_sha256")
    measured, missing = members.each("measured", _measurement), members.each("missing", _missing)
    members.close()
    with placed(where):
        return Entry(attempt_id, terminal_state, request_sha256, measured, missing)


def read_ledger(value: JsonValue, where: str) -> Ledger:
    """Read a ledger with its entries."""
    members = _heading(value, where, "ledger")
    request_sha256 = members.text("request_sha256")
    components, roster = members.each("components", _component), members.each("roster", _attempt)
    entries, budget = members.each("entries", read_entry), members.each("budget", _limit)
    statement = members.maybe("statement", lambda name: members.part(name, _account))
    members.close()
    with placed(where):
        return Ledger(request_sha256, components, roster, entries, budget, statement)


def document(value: object) -> JsonValue:
    """Return the JSON value of a spend value, with its sets in the order that the value has."""
    if isinstance(value, Decimal):
        return quantity_text(value)
    if isinstance(value, tuple):
        return [document(item) for item in cast("tuple[object, ...]", value)]
    if not is_dataclass(value) or isinstance(value, type):
        return cast("None | bool | str", value)
    heading: dict[str, JsonValue] = {}
    if isinstance(value, Entry | Ledger):
        record = "entry" if isinstance(value, Entry) else "ledger"
        heading = {"schema_id": SCHEMA_ID, "record": record}
    stated = {field.name: document(getattr(value, field.name)) for field in fields(value)}
    return {**heading, **stated}


def _in_order(value: JsonValue) -> JsonValue:
    """Return a value whose arrays are in the order of the canonical bytes of their members."""
    if isinstance(value, list):
        return sorted((_in_order(item) for item in value), key=canonical_bytes)
    if isinstance(value, dict):
        return {name: _in_order(item) for name, item in value.items()}
    return value


def set_bytes(value: Entry | Ledger) -> bytes:
    """Return the canonical bytes of a document, which the order of its sets does not change."""
    return canonical_bytes(_in_order(document(value)))
