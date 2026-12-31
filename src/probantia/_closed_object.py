# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — reading a closed object
"""Take the members of a closed JSON object by name, and write typed values as such objects.

What a reader does not find, what has another type or form, and what is left over are refused with
the place and never with the content.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import fields, is_dataclass
from datetime import datetime
from typing import cast

from probantia._strict_json import JsonValue, canonical_bytes
from probantia.events import EventError

_HEX64 = re.compile(r"[0-9a-f]{64}")
# The years from 2000 to 2999, so that no window can lead out of the calendar.
_UTC_SECOND = re.compile(r"2[0-9]{3}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3])(?::[0-5][0-9]){2}Z")


def _string(value: JsonValue, where: str) -> str:
    if not isinstance(value, str):
        raise EventError("wrong_type", f"{where} must be a string")
    return value


def plain(value: object) -> JsonValue:
    """Return a typed value as JSON: a dataclass as an object of its fields, a tuple as an array."""
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, tuple):
        return [plain(member) for member in cast("tuple[object, ...]", value)]
    if is_dataclass(value):
        return {field.name: plain(getattr(value, field.name)) for field in fields(value)}
    raise EventError("wrong_type", "a value has no strict JSON form")


def matching(value: JsonValue, where: str, pattern: re.Pattern[str]) -> str:
    """Return a string of the given form."""
    text = _string(value, where)
    if pattern.fullmatch(text) is None:
        raise EventError("invalid_value", f"{where} has an invalid form")
    return text


def utc_second(value: JsonValue, where: str) -> str:
    """Return a time in whole seconds of UTC that the calendar knows."""
    text = matching(value, where, _UTC_SECOND)
    try:
        datetime.fromisoformat(text)
    except ValueError:
        raise EventError("invalid_value", f"{where} is not a time of the calendar") from None
    return text


def flag(value: JsonValue, where: str) -> bool:
    """Return a boolean."""
    if not isinstance(value, bool):
        raise EventError("wrong_type", f"{where} must be a boolean")
    return value


def digest(value: JsonValue, where: str) -> str:
    """Return a SHA-256 in lowercase hexadecimal."""
    return matching(value, where, _HEX64)


def number(value: JsonValue, where: str, minimum: int, maximum: int) -> int:
    """Return an integer within its bounds."""
    if type(value) is not int:
        raise EventError("wrong_type", f"{where} must be an integer")
    if not minimum <= value <= maximum:
        raise EventError("invalid_value", f"{where} is not from {minimum} to {maximum}")
    return value


def array(value: JsonValue, where: str) -> list[JsonValue]:
    """Return an array."""
    if not isinstance(value, list):
        raise EventError("wrong_type", f"{where} must be an array")
    return value


class Members:
    """The members of one closed object; :meth:`close` refuses what no reader has taken."""

    def __init__(self, value: JsonValue, where: str) -> None:
        if not isinstance(value, dict):
            raise EventError("wrong_type", f"{where} must be an object")
        self._left = dict(value)
        self._where = where

    def close(self) -> None:
        """Refuse a member that no reader has taken."""
        if self._left:
            raise EventError("unexpected_field", f"{self._where} has an unexpected field")

    def part[T](self, name: str, read: Callable[[JsonValue, str], T]) -> T:
        """Return what a reader makes of the member and its place."""
        if name not in self._left:
            raise EventError("missing_field", f"{self._where} lacks {name}")
        return read(self._left.pop(name), f"{self._where}.{name}")

    def maybe[T](self, name: str, read: Callable[[JsonValue, str], T]) -> T | None:
        """Return ``None`` for a null member and what the reader makes of any other."""
        return self.part(name, lambda value, at: None if value is None else read(value, at))

    def choice[T: str](self, name: str, options: tuple[T, ...]) -> T:
        """Return the member as one of a closed list of words."""
        text = self.part(name, _string)
        for option in options:
            if text == option:
                return option
        raise EventError("invalid_value", f"{self._where}.{name} is not a known word")

    def number(self, name: str, minimum: int, maximum: int) -> int:
        """Return an integer within its bounds."""
        return self.part(name, lambda value, at: number(value, at, minimum, maximum))

    def set_of[T](
        self, name: str, read: Callable[[JsonValue, str], T], *, minimum: int = 0
    ) -> tuple[T, ...]:
        """Return a set in the order of its canonical bytes and refuse a repeated member."""
        items = self.part(name, array)
        where = f"{self._where}.{name}"
        if len(items) < minimum:
            raise EventError("empty_set", f"{where} has no member")
        found = {
            canonical_bytes(item): read(item, f"{where}[{at}]") for at, item in enumerate(items)
        }
        if len(found) != len(items):
            raise EventError("duplicate_member", f"{where} repeats a member")
        return tuple(found[key] for key in sorted(found))
