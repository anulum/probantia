# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — files of a stored run
"""Read the members that several documents about a run have in common.

A reader takes a value and its place, and returns the typed value or refuses the place.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from itertools import pairwise

from probantia._closed_object import Members, array, matching
from probantia._strict_json import I_JSON_MAX, JsonValue
from probantia.events import EventError
from probantia.run_record import Bounds, Need, Variable

LABEL = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")
SOME_TEXT = re.compile(r"[^\0]+")
TEXT = re.compile(r"[^\0]*")
PATH = re.compile(r"(?!\.{1,2}(?:/|\Z))[^/\0]+(?:/(?!\.{1,2}(?:/|\Z))[^/\0]+)*")
SYSTEM_WORD = re.compile(r"[!-~]{1,128}")
_VARIABLE = re.compile(r"[^\0=]+")


def text(pattern: re.Pattern[str]) -> Callable[[JsonValue, str], str]:
    """Return a reader of strings of the given form."""
    return lambda value, where: matching(value, where, pattern)


def flag(value: JsonValue, where: str) -> bool:
    """Return a truth value."""
    if not isinstance(value, bool):
        raise EventError("wrong_type", f"{where} must be true or false")
    return value


def listed[T](read: Callable[[JsonValue, str], T]) -> Callable[[JsonValue, str], tuple[T, ...]]:
    """Return a reader of an array whose order is its author's."""
    return lambda value, where: tuple(
        read(item, f"{where}[{at}]") for at, item in enumerate(array(value, where))
    )


def ordered[T](
    read: Callable[[JsonValue, str], T], name: Callable[[T], str]
) -> Callable[[JsonValue, str], tuple[T, ...]]:
    """Return a reader of an array in the order of the UTF-8 bytes of its names, each once."""

    def read_all(value: JsonValue, where: str) -> tuple[T, ...]:
        items = listed(read)(value, where)
        names = [name(item).encode() for item in items]
        if any(first >= second for first, second in pairwise(names)):
            raise EventError("invalid_value", f"{where} is not in the order of its names")
        return items

    return read_all


#: Reads paths below a folder.
paths = ordered(text(PATH), str)


def size(members: Members, name: str) -> int:
    """Return a count that is not negative."""
    return members.number(name, 0, I_JSON_MAX)


def _variable(value: JsonValue, where: str) -> Variable:
    members = Members(value, where)
    variable = Variable(members.part("name", text(_VARIABLE)), members.part("value", text(TEXT)))
    members.close()
    return variable


def bounds(value: JsonValue, where: str) -> Bounds:
    """Return the time and the output that a program may use."""
    members = Members(value, where)
    stated = Bounds(members.number("seconds", 1, I_JSON_MAX), size(members, "output_bytes"))
    members.close()
    return stated


def need(value: JsonValue, where: str) -> Need:
    """Return the least that a machine must offer."""
    members = Members(value, where)
    stated = Need(
        size(members, "processors"),
        size(members, "memory_bytes"),
        size(members, "free_bytes"),
        members.part("root_filesystem", flag),
    )
    members.close()
    return stated


def command(value: JsonValue, where: str) -> tuple[str, ...]:
    """Return a program and its arguments."""
    stated = listed(text(TEXT))(value, where)
    if not stated or not stated[0]:
        raise EventError("empty_set", f"{where} names no program")
    return stated


#: Reads the environment of a program.
variables = ordered(_variable, lambda variable: variable.name)
