# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the order of a run
"""Read the order of a run: what somebody wants to start, and where everything lies.

An order names the program, what it reads, its bounds, the least that the machine must offer and
the harness. It does not name the frozen frame by its digest, nor the request that allows the run:
both come from the events of the cycle.

Unlike the documents of a stored run, an order is written by hand. Any layout of its JSON is taken.

Examples
--------
>>> parse_order(b"{}")
Traceback (most recent call last):
...
probantia.run_error.RunError: missing_field: order lacks schema_id
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from probantia._closed_object import Members, matching
from probantia._run_form import (
    IDENTIFIER,
    LABEL,
    PATH,
    SYSTEM_WORD,
    bounds,
    command,
    need,
    ordered,
    paths,
    text,
    variables,
)
from probantia._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia.events import EventError
from probantia.run_error import RunError
from probantia.run_record import Bounds, Need, Variable

__all__ = ["FilePlace", "OrderedFolder", "RunOrder", "parse_order"]

#: The name of the form of an order.
ORDER_SCHEMA_ID = "probantia.run_order.v1"
#: The most bytes that an order may have.
MAX_ORDER_BYTES = 1024 * 1024

#: The most seconds that a program may be given: 366 days.
MAX_SECONDS = 366 * 24 * 3600

_ABSOLUTE = re.compile(r"/[^\0]*")


@dataclass(frozen=True, slots=True)
class OrderedFolder:
    """A folder that the program reads: its short name and where it lies."""

    name: str
    path: Path


@dataclass(frozen=True, slots=True)
class FilePlace:
    """A file in one of the folders that the program reads."""

    folder: str
    path: str


@dataclass(frozen=True, slots=True)
class RunOrder:
    """What is to be started.

    Attributes
    ----------
    attempt_id : str
        The name of the attempt.
    command : tuple[str, ...]
        The program, by its absolute path, and its arguments.
    environment : tuple[Variable, ...]
        Every variable that the program sees, in the order of the names. A secret does not belong
        here.
    bounds : Bounds
        The time and the output that the program may use.
    expected_files : tuple[str, ...]
        The files that a complete run leaves, by their path in the working folder of the program.
    need : Need
        The least that the machine must offer.
    harness : str
        The name of the harness that starts the program.
    host : str
        The public label of the machine, under which its use is accounted.
    reads : tuple[OrderedFolder, ...]
        The folders that the program reads, in the order of their names.
    frame : FilePlace
        Where the frozen frame lies.
    release : FilePlace | None
        Where the release of the frame's secret lies, when it has one.
    """

    attempt_id: str
    command: tuple[str, ...]
    environment: tuple[Variable, ...]
    bounds: Bounds
    expected_files: tuple[str, ...]
    need: Need
    harness: str
    host: str
    reads: tuple[OrderedFolder, ...]
    frame: FilePlace
    release: FilePlace | None

    def place(self, file: FilePlace) -> Path:
        """Return where a file of the order lies.

        Parameters
        ----------
        file : FilePlace
            The frame or the release.

        Returns
        -------
        Path
            Its path on this machine.
        """
        return self.folders()[file.folder] / file.path

    def folders(self) -> dict[str, Path]:
        """Return the folders that the program reads by their names.

        Returns
        -------
        dict[str, Path]
            The path of each folder.
        """
        return {one.name: one.path for one in self.reads}


def _program(value: JsonValue, where: str) -> tuple[str, ...]:
    stated = command(value, where)
    matching(stated[0], f"{where}[0]", _ABSOLUTE)
    return stated


def _bounds(value: JsonValue, where: str) -> Bounds:
    stated = bounds(value, where)
    if stated.seconds > MAX_SECONDS:
        raise EventError("invalid_value", f"{where}.seconds is more than {MAX_SECONDS}")
    return stated


def _folder(value: JsonValue, where: str) -> OrderedFolder:
    members = Members(value, where)
    folder = OrderedFolder(
        members.part("name", text(LABEL)), Path(members.part("path", text(_ABSOLUTE)))
    )
    members.close()
    return folder


def _file(value: JsonValue, where: str) -> FilePlace:
    members = Members(value, where)
    file = FilePlace(members.part("folder", text(LABEL)), members.part("path", text(PATH)))
    members.close()
    return file


def _file_or_none(value: JsonValue, where: str) -> FilePlace | None:
    return None if value is None else _file(value, where)


def _order(members: Members) -> RunOrder:
    if members.part("schema_id", lambda value, _: value) != ORDER_SCHEMA_ID:
        raise EventError("wrong_schema", f"order.schema_id is not {ORDER_SCHEMA_ID}")
    order = RunOrder(
        members.part("attempt_id", text(IDENTIFIER)),
        members.part("command", _program),
        members.part("environment", variables),
        members.part("bounds", _bounds),
        members.part("expected_files", paths),
        members.part("need", need),
        members.part("harness", text(SYSTEM_WORD)),
        members.part("host", text(LABEL)),
        members.part("reads", ordered(_folder, lambda folder: folder.name)),
        members.part("frame", _file),
        members.part("release", _file_or_none),
    )
    members.close()
    named = {place.folder for place in (order.frame, order.release) if place is not None}
    if not named.issubset(order.folders()):
        raise EventError("invalid_value", "order names a file in a folder that is not read")
    return order


def parse_order(data: bytes) -> RunOrder:
    """Read an order.

    Parameters
    ----------
    data : bytes
        The JSON text of the order, at most ``MAX_ORDER_BYTES``.

    Returns
    -------
    RunOrder
        The order.

    Raises
    ------
    RunError
        When the text is not of the form. The error names the place.
    """
    try:
        return _order(Members(parse_strict(data, max_bytes=MAX_ORDER_BYTES), "order"))
    except (EventError, StrictJsonError) as error:
        raise RunError(error.code, error.detail) from None
