# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — lines of a source as JSON objects
"""Read a file of newline-separated JSON objects line by line, whatever else its members hold.

The files belong to other programs, so a member that nobody asked for is passed over. The line
itself must be strict: UTF-8, one JSON object, no member twice, no number that is not finite. A
refusal names the line by its number and the member by the name that the caller gave. It never
repeats what the line holds.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from io import BufferedReader
from itertools import count
from pathlib import Path
from typing import NoReturn

from probantia._spend_files import open_regular
from probantia.spend_error import SpendError

type SourceValue = None | bool | int | str | Decimal | list[SourceValue] | dict[str, SourceValue]
type MemberPath = tuple[str, ...]

#: The most bytes that one line may have, with its end.
MAX_LINE_BYTES = 16 * 1024 * 1024
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


class SourceLine:
    """One line of a source, whose members are read by path; a null member counts as absent."""

    def __init__(self, number: int, members: dict[str, SourceValue]) -> None:
        self.number = number
        self._members = members

    def _refuse(self, path: MemberPath, rule: str) -> NoReturn:
        place = f"line {self.number}: {'.'.join(path)}"
        raise SpendError("member_of_another_form", f"{place} {rule}")

    def _at(self, path: MemberPath) -> SourceValue:
        value: SourceValue = self._members
        for name in path:
            if value is None:
                return None
            if not isinstance(value, dict):
                self._refuse(path, "is not in an object")
            value = value.get(name)
        return value

    def text(self, path: MemberPath) -> str | None:
        """Return a text."""
        value = self._at(path)
        if value is None or isinstance(value, str):
            return value
        self._refuse(path, "is no text")

    def key(self, path: MemberPath) -> str | int | None:
        """Return a text or an integer that names a record."""
        value = self._at(path)
        if value is None or isinstance(value, str) or type(value) is int:
            return value
        self._refuse(path, "is neither a text nor an integer")

    def count(self, path: MemberPath) -> int | None:
        """Return an integer that is not negative."""
        value = self._at(path)
        if value is None or (type(value) is int and value >= 0):
            return value
        self._refuse(path, "is no count")

    def number_at(self, path: MemberPath) -> int | Decimal | None:
        """Return an exact number."""
        value = self._at(path)
        if value is None or type(value) is int or isinstance(value, Decimal):
            return value
        self._refuse(path, "is no number")

    def microseconds(self, path: MemberPath) -> int | None:
        """Return the time that an ISO 8601 text with an offset states, since 1970 in UTC."""
        stated = self.text(path)
        if stated is None:
            return None
        try:
            moment = datetime.fromisoformat(stated)
        except ValueError:
            moment = None
        if moment is None or moment.tzinfo is None:
            self._refuse(path, "is no time with an offset from UTC")
        return (moment - _EPOCH) // timedelta(microseconds=1)


def _once(pairs: list[tuple[str, SourceValue]]) -> dict[str, SourceValue]:
    members = dict(pairs)
    if len(members) != len(pairs):
        raise ValueError
    return members


def _refuse_constant(_: str) -> NoReturn:
    raise ValueError


def _parsed(line: bytes, number: int) -> SourceLine:
    try:
        value: SourceValue = json.loads(
            line.decode("utf-8"),
            object_pairs_hook=_once,
            parse_float=Decimal,
            parse_constant=_refuse_constant,
        )
    except (ValueError, ArithmeticError, RecursionError):
        raise SpendError("not_json", f"line {number} is not strict JSON") from None
    if not isinstance(value, dict):
        raise SpendError("line_not_an_object", f"line {number} is not a JSON object")
    return SourceLine(number, value)


def _next(handle: BufferedReader, number: int) -> bytes:
    try:
        line = handle.readline(MAX_LINE_BYTES + 1)
    except OSError:
        raise SpendError("file_unavailable", "the file cannot be read") from None
    if len(line) > MAX_LINE_BYTES:
        raise SpendError("line_too_long", f"line {number} exceeds {MAX_LINE_BYTES} bytes")
    return line


def source_lines(path: Path, max_bytes: int) -> Iterator[SourceLine]:
    """Return the lines of a regular file, one after the other."""
    left = max_bytes
    with open_regular(path) as handle:
        for number in count(1):
            line = _next(handle, number)
            if not line:
                return
            left -= len(line)
            if left < 0:
                raise SpendError("source_too_large", f"the source exceeds {max_bytes} bytes")
            yield _parsed(line, number)
