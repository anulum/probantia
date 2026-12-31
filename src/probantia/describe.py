# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — declared design
"""Describe the repository's declared state, as the package ships it, and claim nothing more.

The package carries the repository descriptor ``repository-domain.json`` as the data file
``descriptor.json``. :func:`describe` reads it strictly and checks the fields that bound what the
package may say: this repository, the prototype maturity, the implemented capabilities with the
schemas they own, and no claim. The description adds the planned record schemas, the public remote
and the concept DOI, and says what the package does not do.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import TextIO

from probantia import __version__
from probantia._strict_json import JsonValue, StrictJsonError, parse_strict

__all__ = ["CONCEPT_DOI", "DISTRIBUTION", "REPOSITORY", "DescriptorError", "describe", "main"]

#: The repository whose state the package describes.
REPOSITORY = "PROBANTIA"
#: The distribution and command name.
DISTRIBUTION = "probantia"
#: The concept DOI of the repository's Zenodo archive; it resolves to the newest archived release.
CONCEPT_DOI = "10.5281/zenodo.24905877"
#: The implemented capabilities and the schemas they own; a descriptor that names others is refused.
CAPABILITIES = (
    "act-programs",
    "admission-program",
    "blocker-messages",
    "child-process-meter",
    "cycle-folder",
    "cycle-roster",
    "discovery-cycle",
    "installed-experiments",
    "installed-harnesses",
    "model-update-proposals",
    "planted-cycles",
    "report-programs",
    "run-check",
    "run-launch",
    "run-order",
    "run-programs",
    "run-record",
    "run-witnesses",
    "spend-accounting",
    "spend-collectors",
    "spend-record",
    "study-terms",
    "unattended-steps",
)
QUALIFIED_SCHEMA_IDS = (
    "probantia.act_record.v1",
    "probantia.blocker.v1",
    "probantia.cycle_roster.v1",
    "probantia.model_update.v1",
    "probantia.run_order.v1",
    "probantia.run_record.v1",
    "probantia.spend_entry.v1",
    "probantia.stage_transition.v1",
    "probantia.study_terms.v1",
)
MATURITY = "computational_prototype"
MAX_DESCRIPTOR_BYTES = 65_536
STATEMENT = (
    "Prototype: this package keeps the events of a discovery cycle, says from them in which step it "
    "is and who may act next, takes the steps that need no person with the programs that a roster "
    "names, has a messenger tell whoever lets a window pass, brings programs for the acts after a run, starts a run that these events allow through an installed harness, writes down "
    "and checks runs, asks an installed experiment about folders of files, adds up what attempts used, "
    "measures finished child processes, and holds a proposed change of a model against the receipts of "
    "its evidence. It does not check who wrote an event, and makes no claim."
)
_USAGE = (
    "usage: probantia describe\n"
    "Print the declared state as one JSON report; it takes no arguments.\n"
    "Exit 0 described, 2 refused, 3 unavailable input, 4 invalid invocation.\n"
)


class DescriptorError(Exception):
    """Carry one controlled refusal of the packaged descriptor.

    Parameters
    ----------
    code : str
        Authored diagnostic identifier.
    exit_code : int
        Refusal (2) or unavailable input (3).
    """

    def __init__(self, code: str, exit_code: int) -> None:
        super().__init__(code, exit_code)
        self.code = code
        self.exit_code = exit_code

    def __str__(self) -> str:
        """Return the code."""
        return self.code


def _capability_ids(value: JsonValue | None) -> list[JsonValue]:
    """Return the identifier of each declared capability, and null for what is no capability."""
    entries = value if isinstance(value, list) else [None]
    return [entry.get("capability_id") if isinstance(entry, dict) else None for entry in entries]


def describe(data: bytes) -> dict[str, object]:
    """Check one descriptor document and return the description the command prints.

    Parameters
    ----------
    data : bytes
        The descriptor document, strict JSON.

    Returns
    -------
    dict[str, object]
        The repository, distribution, version, lifecycle, evidence maturity, the identifiers of
        the capabilities, the claims, the qualified and the planned record schemas, the public
        remote, the concept DOI and a statement of what the package does.

    Raises
    ------
    DescriptorError
        When the document is not strict JSON or is not this package's descriptor.

    Examples
    --------
    >>> from importlib import resources
    >>> packaged = resources.files("probantia").joinpath("descriptor.json").read_bytes()
    >>> "discovery-cycle" in describe(packaged)["capabilities"]
    True
    >>> describe(b"[]")
    Traceback (most recent call last):
    ...
    probantia.describe.DescriptorError: descriptor_not_selected
    """
    try:
        value = parse_strict(data, max_bytes=MAX_DESCRIPTOR_BYTES)
    except StrictJsonError as error:
        raise DescriptorError("descriptor_not_strict_json", 2) from error
    if not isinstance(value, dict):
        raise DescriptorError("descriptor_not_selected", 2)
    planned = value.get("planned_owned_schema_ids")
    lifecycle = value.get("lifecycle")
    remote = value.get("public_remote")
    bounded = (
        value.get("repository_name") == REPOSITORY
        and value.get("evidence_maturity") == MATURITY
        and _capability_ids(value.get("capabilities")) == list(CAPABILITIES)
        and value.get("qualified_owned_schema_ids") == list(QUALIFIED_SCHEMA_IDS)
        and value.get("claims") == []
    )
    typed = (
        isinstance(planned, list)
        and all(isinstance(item, str) for item in planned)
        and isinstance(lifecycle, str)
        and isinstance(remote, str)
    )
    if not (bounded and typed):
        raise DescriptorError("descriptor_not_selected", 2)
    return {
        "repository": REPOSITORY,
        "distribution": DISTRIBUTION,
        "version": __version__,
        "lifecycle": lifecycle,
        "evidence_maturity": MATURITY,
        "capabilities": list(CAPABILITIES),
        "claims": [],
        "qualified_owned_schema_ids": list(QUALIFIED_SCHEMA_IDS),
        "planned_owned_schema_ids": planned,
        "public_remote": remote,
        "concept_doi": CONCEPT_DOI,
        "statement": STATEMENT,
    }


def _packaged(package: Traversable | Path) -> bytes:
    try:
        return package.joinpath("descriptor.json").read_bytes()
    except OSError as error:
        raise DescriptorError("descriptor_unavailable", 3) from error


def _emit(output: TextIO, text: str, code: int) -> int:
    try:
        output.write(text)
        output.flush()
    except (OSError, ValueError):
        return max(3, code)
    return code


def main(
    argv: Sequence[str] | None = None,
    *,
    output: TextIO | None = None,
    package: Traversable | Path | None = None,
) -> int:
    """Print the declared state and return the exit code.

    Parameters
    ----------
    argv : Sequence[str] | None
        The group's arguments; ``describe`` takes none. ``--help`` prints the usage.
    output : TextIO | None
        Report destination, defaulting to standard output.
    package : Traversable | Path | None
        Directory that holds the descriptor, defaulting to the installed package.

    Returns
    -------
    int
        0 described, 2 when the packaged descriptor is refused, 3 when it is unavailable or the
        report cannot be written, 4 for an invalid invocation. Help exits zero.
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"]):
        return _emit(stream, _USAGE, 0)
    if arguments:
        report: dict[str, object] = {"code": "invalid_arguments", "status": "invalid_invocation"}
        return _emit(
            stream,
            json.dumps(report, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n",
            4,
        )
    try:
        source = resources.files("probantia") if package is None else package
        report = {"status": "described", **describe(_packaged(source))}
        code = 0
    except DescriptorError as error:
        report = {"code": error.code, "status": {2: "refused", 3: "unavailable"}[error.exit_code]}
        code = error.exit_code
    return _emit(
        stream, json.dumps(report, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n", code
    )
