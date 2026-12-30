# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — command for a proposed model change and its answer
"""Propose a change of a model to its owner, and record the answer.

.. code-block:: text

    probantia proposal check DRAFT RECORD...
    probantia proposal write DRAFT FOLDER RECORD...
    probantia proposal answer ANSWER FOLDER PROPOSAL [DECISION...]

``DRAFT`` and ``ANSWER`` are documents of the schema ``probantia.model_update.v1``. A ``RECORD`` is a
file with a receipt that the draft names, or with a disposition of one. The records are written as
files named by their digest, so a repeated command finds what it wrote before.

Examples
--------
>>> main(["check"])
{"code": "invalid_arguments", "status": "invalid_invocation"}
4
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

from probantia_admission.payload import RecordError
from probantia_admission.record import (
    Edge,
    Node,
    load_record,
    record_sha256,
    store_record,
)

from probantia._command_report import emit, invalid_invocation, report
from probantia._regular_files import open_regular_file
from probantia._strict_json import JsonValue
from probantia.model_update import expected_effect, proposal_faults, propose, record_answer
from probantia.update_error import UpdateError
from probantia.update_json import MAX_DOCUMENT_BYTES, parse_answer, parse_draft

__all__ = ["main"]

_USAGE = (
    "usage: probantia proposal check DRAFT RECORD...\n"
    "       probantia proposal write DRAFT FOLDER RECORD...\n"
    "       probantia proposal answer ANSWER FOLDER PROPOSAL [DECISION...]\n"
    "check   say whether the receipts carry the proposed change of a model\n"
    "write   store the proposal and its edges in a folder\n"
    "answer  store what the owner of the model decided, with every known earlier decision given\n"
    "Exit 0 carried or stored, 2 no valid file, 3 unavailable file, 4 invalid invocation, 5 refused.\n"
)


class _UnreadableError(Exception):
    """A file among the arguments that gives no document; it holds the report and the exit code."""

    def __init__(self, content: dict[str, JsonValue], code: int) -> None:
        super().__init__(code)
        self.content = content
        self.code = code


def _read[T](path: Path, at: int, read: Callable[[Path], T]) -> T:
    """Return what a file holds, or refuse it by its place among the arguments."""
    try:
        return read(path)
    except (RecordError, UpdateError) as error:
        content: dict[str, JsonValue] = {"code": error.code, "detail": error.detail}
        raise _UnreadableError({"status": "unreadable", "argument": at, **content}, 2) from None
    except OSError:
        content = {"status": "unavailable", "argument": at, "code": "file_unavailable"}
        raise _UnreadableError(content, 3) from None


def _document(path: Path) -> bytes:
    """Return the bytes of a document, at most one more than it may have."""
    handle = open_regular_file(path)
    if handle is None:
        raise UpdateError("not_regular_file", "the path is no regular file")
    with handle:
        return handle.read(MAX_DOCUMENT_BYTES + 1)


def _records(paths: Iterable[str], first: int) -> list[Node | Edge]:
    return [_read(Path(path), at, load_record) for at, path in enumerate(paths, first)]


def _refused(error: UpdateError) -> dict[str, JsonValue]:
    return {"status": "refused", "code": error.code, "detail": error.detail}


def _store(folder: Path, record: Node | Edge) -> dict[str, JsonValue]:
    """Store a record under its digest; one that is there already stays as it is."""
    sha256 = record_sha256(record)
    path = folder / f"{sha256}.json"
    try:
        store_record(record, path)
    except RecordError:  # the name is taken, and only by this record or by a broken file
        if record_sha256(load_record(path)) != sha256:
            raise
        return {"sha256": sha256, "written": False}
    return {"sha256": sha256, "written": True}


def _stored(output: TextIO, folder: Path, node: Node, edges: Iterable[Edge]) -> int:
    """Store the statement first, so that no edge ever stands without it."""
    try:
        content: dict[str, JsonValue] = {
            "status": "stored",
            "node": _store(folder, node),
            "edges": [_store(folder, edge) for edge in edges],
        }
    except RecordError as error:
        refused: dict[str, JsonValue] = {"code": error.code, "detail": error.detail}
        return report(output, {"status": "occupied", **refused}, 2)
    except OSError:
        return report(output, {"status": "unavailable", "code": "folder_unavailable"}, 3)
    return report(output, content, 0)


def _check(output: TextIO, draft_path: str, records: Sequence[str]) -> int:
    draft = _read(Path(draft_path), 1, lambda path: parse_draft(_document(path)))
    evidence = _records(records, 2)
    faults = proposal_faults(draft, evidence)
    content: dict[str, JsonValue] = {
        "status": "refused" if faults else "carried",
        "faults": [asdict(fault) for fault in faults],
        "expected_effect": expected_effect(draft.effects),
        "proposal_sha256": None if faults else record_sha256(propose(draft, evidence)[0]),
    }
    return report(output, content, 5 if faults else 0)


def _write(output: TextIO, draft_path: str, folder: str, records: Sequence[str]) -> int:
    draft = _read(Path(draft_path), 1, lambda path: parse_draft(_document(path)))
    proposal, edges = propose(draft, _records(records, 3))
    return _stored(output, Path(folder), proposal, edges)


def _answer(
    output: TextIO, answer_path: str, folder: str, proposal: str, earlier: Sequence[str]
) -> int:
    answer = _read(Path(answer_path), 1, lambda path: parse_answer(_document(path)))
    (asked,) = _records([proposal], 3)
    decision, edge = record_answer(answer, asked, _records(earlier, 4))
    return _stored(output, Path(folder), decision, [edge])


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run ``proposal check``, ``proposal write`` or ``proposal answer``.

    Parameters
    ----------
    argv : Sequence[str] | None
        The group's arguments, defaulting to the process arguments. ``--help`` prints the usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        0 when the receipts carry the proposal or the records are stored. 5 when the proposal or
        the answer is refused; nothing is stored then. 2 when a file holds no valid document or
        record, or when another file has the name of a record. 3 when a file or the folder cannot
        be used or the report cannot be written, and 4 for an invalid invocation. Help exits zero.
    """
    stream = sys.stdout if output is None else output
    try:
        match list(sys.argv[1:] if argv is None else argv):
            case ["--help" | "-h"]:
                return emit(stream, _USAGE, 0)
            case ["check", draft, first, *others]:
                return _check(stream, draft, [first, *others])
            case ["write", draft, folder, first, *others]:
                return _write(stream, draft, folder, [first, *others])
            case ["answer", answer, folder, proposal, *earlier]:
                return _answer(stream, answer, folder, proposal, earlier)
            case _:
                return invalid_invocation(stream)
    except _UnreadableError as error:
        return report(stream, error.content, error.code)
    except UpdateError as error:
        return report(stream, _refused(error), 5)
