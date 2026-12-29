# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — command that starts and checks recorded runs
"""Open, start and close a run that a cycle allows, and check a stored one.

.. code-block:: text

    probantia run harnesses
    probantia run open ORDER EVENTS FOLDER
    probantia run start ORDER EVENTS FOLDER
    probantia run close ORDER EVENTS FOLDER
    probantia run check FOLDER [MANIFEST_SHA256]

``open`` stores what is known before the start. Its report holds the event that is to be recorded
then, and only a run whose start is on record can be started. ``start`` starts the program through
the ordered harness, waits for its end and closes the run; ``close`` closes a run whose launcher
ended before that. Both report the event of the end.

``check`` compares a stored run with its own documents. With the digest of the manifest, as the
cycle keeps it, a run that somebody replaced as a whole is found as well. It changes no file and
executes nothing.

Examples
--------
>>> main(["check"])
{"code": "invalid_arguments", "status": "invalid_invocation"}
4
"""

from __future__ import annotations

import re
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TextIO

from probantia._closed_object import plain
from probantia._command_report import emit, invalid_invocation, report
from probantia._regular_files import open_regular_file
from probantia._strict_json import JsonValue
from probantia.event_json import MAX_HISTORY_BYTES
from probantia.events import Citation
from probantia.folder_image import FolderImage, image_sha256
from probantia.harnesses import installed_harnesses
from probantia.run_check import RunCheck, check_run
from probantia.run_error import RunError
from probantia.run_json import record_sha256
from probantia.run_launch import (
    close_ordered_run,
    finish_records,
    open_ordered_run,
    start_ordered_run,
)
from probantia.run_order import MAX_ORDER_BYTES, RunOrder, parse_order
from probantia.run_record import Manifest
from probantia.steps import ActName, OutcomeName

__all__ = ["main"]

_USAGE = (
    "usage: probantia run harnesses\n"
    "       probantia run open ORDER EVENTS FOLDER\n"
    "       probantia run start ORDER EVENTS FOLDER\n"
    "       probantia run close ORDER EVENTS FOLDER\n"
    "       probantia run check FOLDER [MANIFEST_SHA256]\n"
    "harnesses  print the harnesses that installed packages offer\n"
    "open       store what is known before the start of a run that the cycle waits for\n"
    "start      start an opened run whose start is on record, wait for its end and close it\n"
    "close      close a run whose launcher ended before it had closed it\n"
    "check      compare a stored run with its own documents; the digest of the manifest, when it\n"
    "           was kept elsewhere, also shows a run that was replaced as a whole\n"
    "Exit 0 listed, opened, complete or sound, 2 refused, 3 unavailable, 4 invalid invocation,\n"
    "5 not admitted by the machine, failed, incomplete, altered or unfinished.\n"
)
_DIGEST = re.compile(r"[0-9a-f]{64}")


def _content(check: RunCheck) -> dict[str, JsonValue]:
    before, after, manifest = check.before, check.after, check.manifest
    content: dict[str, JsonValue] = {
        "status": check.status,
        "manifest_sha256": check.manifest_sha256,
        "state": None if manifest is None else manifest.state,
        "findings": plain(check.findings),
        "start": None,
        "end": None,
    }
    if before is not None:
        content["start"] = {
            "recorded_utc": before.recorded_utc,
            "attempt_id": before.plan.attempt_id,
            "frame_sha256": before.plan.frame_sha256,
            "harness": plain(before.plan.harness),
            "shortfalls": plain(before.shortfalls),
            "reads": {one.name: image_sha256(one.image) for one in before.reads},
        }
    if after is not None:
        left = after.output
        content["end"] = {
            "recorded_utc": after.recorded_utc,
            "ending": after.ending,
            "code": after.code,
            "output": image_sha256(left) if isinstance(left, FolderImage) else plain(left),
            "reads_changed": [one.name for one in after.reads if one.differences != ()],
        }
    return content


def _nothing(output: TextIO, error: RunError) -> int:
    """Report why there is no answer."""
    if error.code == "unavailable":
        return report(output, {"status": "unavailable", "code": error.code}, 3)
    refused = {"status": "refused", "code": error.code, "detail": error.detail}
    return report(output, {**refused}, 2)


def _check(output: TextIO, folder: Path, manifest_sha256: str | None) -> int:
    try:
        check = check_run(folder, manifest_sha256)
    except RunError as error:
        return _nothing(output, error)
    return report(output, _content(check), 0 if check.status == "sound" else 5)


def _input(name: str, max_bytes: int) -> bytes:
    """Read at most one byte more than an order or a history may have."""
    try:
        handle = open_regular_file(Path(name))
        if handle is None:
            raise RunError("not_regular_file", f"{name} is no regular file")
        with handle:
            return handle.read(max_bytes + 1)
    except OSError:
        raise RunError("unavailable", f"{name} cannot be read") from None


def _event(act: ActName, outcome: OutcomeName, records: Iterable[Citation]) -> JsonValue:
    """Return what the event of a step is to say."""
    return {"act": act, "outcome": outcome, "records": plain(tuple(records))}


def _opened(folder: Path, order: RunOrder, history: bytes) -> tuple[str, JsonValue, str | None]:
    before = open_ordered_run(folder, order, history)
    if before.shortfalls:
        return "not_admitted", None, None
    witness = Citation("pre_execution_witness", record_sha256(before))
    return "opened", _event("start_run", "recorded", [witness]), None


def _ended(manifest: Manifest) -> tuple[str, JsonValue, str | None]:
    event = _event("finish_run", manifest.state, finish_records(manifest))
    return manifest.state, event, record_sha256(manifest)


def _step(output: TextIO, step: str, inputs: Sequence[str], folder: Path) -> int:
    """Open, start or close a run, and report the event to record and what the check then says."""
    try:
        order = parse_order(_input(inputs[0], MAX_ORDER_BYTES))
        history = _input(inputs[1], MAX_HISTORY_BYTES)
        match step:
            case "open":
                status, event, kept = _opened(folder, order, history)
            case "start":
                status, event, kept = _ended(start_ordered_run(folder, order, history))
            case _:
                status, event, kept = _ended(close_ordered_run(folder, order, history))
        run = _content(check_run(folder, kept))
    except RunError as error:
        return _nothing(output, error)
    code = 0 if status in ("opened", "complete") else 5
    return report(output, {"status": status, "event": event, "run": run}, code)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the command for recorded runs and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``harnesses``, a step with the files of the order and the events and the folder of the run,
        or ``check`` with the folder and, if wanted, the digest of the manifest; the process
        arguments when omitted. ``--help``, alone or after ``check``, prints the usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero for the list, an opened run, a complete one and a sound one. 5 for a run that is
        failed, incomplete, altered or unfinished or was not admitted by the machine. 2 when the
        step or the path is refused, 3 when something cannot be read, stored or started, and 4 for
        an invalid invocation. A report that cannot be written turns a lower code into 3. Help
        exits zero.
    """
    stream = sys.stdout if output is None else output
    match list(sys.argv[1:] if argv is None else argv):
        case ["--help" | "-h"] | ["check", "--help" | "-h"]:
            return emit(stream, _USAGE, 0)
        case ["harnesses"]:
            listed = plain(installed_harnesses())
            return report(stream, {"status": "listed", "harnesses": listed}, 0)
        case ["open" | "start" | "close" as step, *inputs, folder] if len(inputs) == 2:
            return _step(stream, step, inputs, Path(folder))
        case ["check", folder]:
            return _check(stream, Path(folder), None)
        case ["check", folder, digest] if _DIGEST.fullmatch(digest):
            return _check(stream, Path(folder), digest)
        case _:
            return invalid_invocation(stream)
