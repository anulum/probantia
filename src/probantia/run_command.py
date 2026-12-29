# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — command that checks a stored run
"""Check the folder of a stored run and print what it shows.

.. code-block:: text

    probantia run check FOLDER [MANIFEST_SHA256]

The report holds the status, the attempt, how it ended, the images of what the program read, and
every finding. With the digest of the manifest, as the cycle keeps it, a run that somebody replaced
as a whole is found as well. The command changes no file and executes nothing of the run.

Examples
--------
>>> main(["check"])
{"code": "invalid_arguments", "status": "invalid_invocation"}
4
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from probantia._closed_object import plain
from probantia._command_report import emit, invalid_invocation, report
from probantia._strict_json import JsonValue
from probantia.folder_image import FolderImage, image_sha256
from probantia.run_check import RunCheck, check_run
from probantia.run_error import RunError

__all__ = ["main"]

_USAGE = (
    "usage: probantia run check FOLDER [MANIFEST_SHA256]\n"
    "Compare a stored run with its own documents and print one JSON report. The digest of the\n"
    "manifest, when it was kept elsewhere, also shows a run that was replaced as a whole.\n"
    "Exit 0 sound, 2 no folder, 3 unavailable, 4 invalid invocation, 5 altered, unfinished or\n"
    "not admitted by the machine.\n"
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


def _check(output: TextIO, folder: Path, manifest_sha256: str | None) -> int:
    try:
        check = check_run(folder, manifest_sha256)
    except RunError as error:
        if error.code == "unavailable":
            return report(output, {"status": "unavailable", "code": error.code}, 3)
        refused = {"status": "refused", "code": error.code, "detail": error.detail}
        return report(output, {**refused}, 2)
    return report(output, _content(check), 0 if check.status == "sound" else 5)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the command for stored runs and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``check FOLDER`` and, if wanted, the digest of the manifest; the process arguments when
        omitted. ``--help``, alone or after ``check``, prints the usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero for a sound run and 5 for one that is altered, unfinished or was not admitted by the
        machine. 2 when the path is no folder, 3 when something cannot be read and 4 for an invalid
        invocation. A report that cannot be written turns a lower code into 3. Help exits zero.
    """
    stream = sys.stdout if output is None else output
    match list(sys.argv[1:] if argv is None else argv):
        case ["--help" | "-h"] | ["check", "--help" | "-h"]:
            return emit(stream, _USAGE, 0)
        case ["check", folder]:
            return _check(stream, Path(folder), None)
        case ["check", folder, digest] if _DIGEST.fullmatch(digest):
            return _check(stream, Path(folder), digest)
        case _:
            return invalid_invocation(stream)
