# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — command that checks a ledger
"""Check a ledger file and print its account.

.. code-block:: text

    probantia spend check LEDGER

The report holds the account that the entries give, in the form in which a ledger states one, the
methods behind each component, everything that is missing with its reason, and the findings. The
command changes no file.

Examples
--------
>>> main(["check"])
{"code": "invalid_arguments", "status": "invalid_invocation"}
4
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from probantia._command_report import emit, invalid_invocation, report
from probantia._spend_form import document
from probantia._strict_json import JsonValue, canonical_bytes
from probantia.spend import account, findings
from probantia.spend_error import SpendError
from probantia.spend_ledger import Ledger
from probantia.spend_record import ledger_sha256, read_ledger_file

__all__ = ["main"]

_USAGE = (
    "usage: probantia spend check LEDGER\n"
    "Print the account of a ledger file as one JSON report, with everything that is missing and\n"
    "everything that does not agree.\n"
    "Exit 0 consistent, 2 no valid ledger, 3 unavailable file, 4 invalid invocation,\n"
    "5 differences. An exceeded budget is no difference; the report states it.\n"
)


def _missing(ledger: Ledger) -> list[JsonValue]:
    """Return every gap with the attempt that has it, in an order that no file decides."""
    gaps: list[JsonValue] = [
        {
            "attempt_id": entry.attempt_id,
            "component": item.component,
            "source": item.source,
            "reason": item.reason,
            "owner_record": document(item.owner_record),
        }
        for entry in ledger.entries
        for item in entry.missing
    ]
    return sorted(gaps, key=canonical_bytes)


def _methods(ledger: Ledger) -> dict[str, JsonValue]:
    """Return the methods by which each component was measured."""
    measured = [item for entry in ledger.entries for item in entry.measured]
    return {
        name: [*sorted({item.method for item in measured if item.component == name})]
        for name in sorted({item.component for item in measured})
    }


def _check(output: TextIO, path: Path) -> int:
    try:
        ledger, full_byte_sha256 = read_ledger_file(path)
    except SpendError as error:
        if error.code == "file_unavailable":
            return report(output, {"status": "unavailable", "code": error.code}, 3)
        refused = {"status": "refused", "code": error.code, "detail": error.detail}
        return report(output, {**refused}, 2)
    found = findings(ledger)
    content: dict[str, JsonValue] = {
        "status": "different" if found else "consistent",
        "ledger_sha256": ledger_sha256(ledger),
        "full_byte_sha256": full_byte_sha256,
        "request_sha256": ledger.request_sha256,
        "statement_compared": ledger.statement is not None,
        "account": document(account(ledger)),
        "methods": _methods(ledger),
        "missing": _missing(ledger),
        "findings": document(found),
    }
    return report(output, content, 5 if found else 0)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the spend command and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``check LEDGER``; the process arguments when omitted. ``--help``, alone or after
        ``check``, prints the usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero for a ledger in which everything agrees and 5 for one with differences. 2 when the
        file holds no valid ledger, 3 when it cannot be read and 4 for an invalid invocation. A
        report that cannot be written turns a lower code into 3. Help exits zero.
    """
    stream = sys.stdout if output is None else output
    match list(sys.argv[1:] if argv is None else argv):
        case ["--help" | "-h"] | ["check", "--help" | "-h"]:
            return emit(stream, _USAGE, 0)
        case ["check", path]:
            return _check(stream, Path(path))
        case _:
            return invalid_invocation(stream)
