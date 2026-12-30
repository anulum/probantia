# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the experiment command
"""Ask an installed experiment about bundles of files.

.. code-block:: text

    probantia experiment list
    probantia experiment ask NAME FOLDER
    probantia experiment compare NAME FIRST SECOND

``NAME`` is one that ``list`` prints. Each folder is a bundle: all the files that the experiment
needs to answer. The experiment sees copies and is asked everything twice, so the report holds
either answers that passed the check or the faults of the experiment.

Examples
--------
>>> main(["ask", "no such experiment", "bundle"])
{"code": "unknown_experiment", "detail": "no installed package has it", "status": "unavailable"}
3
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Sequence
from contextlib import redirect_stdout
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from typing import TextIO

from probantia_admission.adapter import (
    Examination,
    ExaminedBundle,
    Inspection,
    Outcome,
    answer_bytes,
    cohort,
)
from probantia_admission.payload import RecordError

from probantia._command_report import emit, invalid_invocation, report
from probantia._strict_json import JsonValue
from probantia.experiments import (
    ExperimentError,
    examine_experiment,
    find_experiment,
    installed_experiments,
)

__all__ = ["main"]

type _Report = tuple[dict[str, JsonValue], int]

_USAGE = (
    "usage: probantia experiment list\n"
    "       probantia experiment ask NAME FOLDER\n"
    "       probantia experiment compare NAME FIRST SECOND\n"
    "list     print the experiments that installed packages name\n"
    "ask      say whether an experiment accepts the files of a folder, and what it finds in them\n"
    "compare  say whether the files of a second folder agree with those of a first\n"
    "Exit 0 listed, accepted or agreeing, 2 the experiment has a fault or a folder holds more than\n"
    "files, 3 no such experiment or folder, 4 invalid invocation, 5 refused, differing or undecided.\n"
)


def _bundle(examined: ExaminedBundle) -> dict[str, JsonValue]:
    """Return the answers about one bundle as their documents, with the counts of its units."""
    document = answer_bytes(examined.inspection)
    outcome = examined.outcome
    return {
        "files": [asdict(file) for file in examined.files],
        "inspection": json.loads(document),
        "outcome": None if outcome is None else json.loads(answer_bytes(outcome)),
        "counts": None if outcome is None else _counts(examined.inspection, outcome, document),
    }


def _counts(inspection: Inspection, outcome: Outcome, document: bytes) -> JsonValue:
    """Count the units; the document of the inspection is the record that states the counts."""
    record_sha256 = sha256(document).hexdigest()
    return asdict(cohort(inspection, scored_zero=outcome.scored_zero, record_sha256=record_sha256))


def _asked(examination: Examination) -> _Report:
    (bundle,) = examination.bundles
    accepted = bundle.outcome is not None
    return {
        "status": "accepted" if accepted else "refused",
        **_bundle(bundle),
    }, 0 if accepted else 5


def _compared(examination: Examination) -> _Report:
    comparison = examination.comparisons[0][1]
    content: dict[str, JsonValue] = {
        "status": comparison.result,
        "comparison": json.loads(answer_bytes(comparison)),
        "bundles": [_bundle(bundle) for bundle in examination.bundles],
    }
    return content, 0 if comparison.result == "agrees" else 5


def _nothing(output: TextIO, status: str, error: ExperimentError | RecordError, code: int) -> int:
    """Report why nobody was asked."""
    return report(output, {"status": status, "code": error.code, "detail": error.detail}, code)


def _examined(
    output: TextIO, name: str, folders: Sequence[Path], tell: Callable[[Examination], _Report]
) -> int:
    """Ask the experiment of a name and report what ``tell`` makes of its answers."""
    try:
        experiment = find_experiment(name)
        with redirect_stdout(sys.stderr):  # what an experiment prints is no part of the report
            found = examine_experiment(experiment, folders)
    except ExperimentError as error:
        return _nothing(output, "unavailable", error, 3)
    except RecordError as error:
        return _nothing(output, "unreadable", error, 2)
    except OSError:
        return report(output, {"status": "unavailable", "code": "file_unavailable"}, 3)
    asked: dict[str, JsonValue] = {"experiment": asdict(experiment)}
    if not isinstance(found, Examination):
        faults: list[JsonValue] = [asdict(fault) for fault in found]
        return report(output, {"status": "faulty", **asked, "faults": faults}, 2)
    content, code = tell(found)
    asked["declaration"] = json.loads(answer_bytes(found.declaration))
    return report(output, {**asked, **content}, code)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run ``experiment list``, ``experiment ask`` or ``experiment compare``.

    Parameters
    ----------
    argv : Sequence[str] | None
        The group's arguments, defaulting to the process arguments. ``--help`` prints the usage.
    output : TextIO | None
        Report destination, defaulting to standard output. What the experiment prints goes to
        standard error.

    Returns
    -------
    int
        0 when the experiments are listed, the bundle is accepted or the bundles agree. 5 when the
        bundle is refused, or the bundles differ or cannot be compared. 2 when the experiment has a
        fault, so that nothing was said about a bundle, or when a folder holds more than regular
        files. 3 when no experiment or more than one has the name, a folder cannot be read or the
        report cannot be written, and 4 for an invalid invocation. Help exits zero.
    """
    stream = sys.stdout if output is None else output
    match list(sys.argv[1:] if argv is None else argv):
        case ["--help" | "-h"]:
            return emit(stream, _USAGE, 0)
        case ["list"]:
            listed: list[JsonValue] = [asdict(one) for one in installed_experiments()]
            return report(stream, {"status": "listed", "experiments": listed}, 0)
        case ["ask", name, folder]:
            return _examined(stream, name, [Path(folder)], _asked)
        case ["compare", name, first, second]:
            return _examined(stream, name, [Path(first), Path(second)], _compared)
        case _:
            return invalid_invocation(stream)
