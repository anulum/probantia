# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — command that checks a ledger
"""Check ledger files with the ``spend`` command and read its reports."""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from probantia.spend_command import main
from probantia.spend_record import ledger_sha256, parse_ledger
from real_runs import child_environment
from spend_documents import (
    COSTS,
    FULL,
    REQUEST,
    account,
    amounts,
    changed,
    encode,
    entry,
    ledger,
    missing,
)

INVALID = {"code": "invalid_arguments", "status": "invalid_invocation"}


def _run(*arguments: str) -> tuple[int, dict[str, Any]]:
    """Run the command and return its exit code and its one report."""
    stream = io.StringIO()
    code = main(arguments, output=stream)
    assert stream.getvalue().count("\n") == 1
    return code, json.loads(stream.getvalue())


def _check(folder: Path, document: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    path = folder / "ledger.json"
    path.write_bytes(encode(document))
    return _run("check", str(path))


def test_a_consistent_ledger_exits_zero(tmp_path: Path) -> None:
    """Print the account, the methods and the digests, although the budget is exceeded."""
    document = ledger()
    code, report = _check(tmp_path, document)
    data = encode(document)
    assert code == 0
    assert report == {
        "status": "consistent",
        "full_byte_sha256": hashlib.sha256(data).hexdigest(),
        "ledger_sha256": ledger_sha256(parse_ledger(data)),
        "request_sha256": REQUEST,
        "statement_compared": True,
        "account": account(COSTS, "11", "exceeded"),
        "methods": {"cost": ["invoice_line"], "output_tokens": ["invoice_line"]},
        "missing": [],
        "findings": [],
    }


def test_a_ledger_with_differences_exits_five(tmp_path: Path) -> None:
    """Report each difference with its attempt and its component."""
    crossed = {"attempt-a": "3", "attempt-b": "4", "attempt-f": "4"}
    code, report = _check(tmp_path, ledger(statement=account(crossed, "11", "exceeded")))
    assert (code, report["status"]) == (5, "different")
    assert report["findings"] == [
        {"attempt_id": name, "component": "cost", "code": "stated_quantity_differs"}
        for name in ("attempt-a", "attempt-f")
    ]


def test_the_printed_account_can_be_stated(tmp_path: Path) -> None:
    """Take the account of the report into the ledger, where it agrees with the entries."""
    code, report = _check(tmp_path, ledger(statement=None))
    assert (code, report["statement_compared"]) == (0, False)
    code, again = _check(tmp_path, ledger(statement=report["account"]))
    assert (code, again["statement_compared"]) == (0, True)
    assert again["account"] == report["account"]


def test_everything_that_is_missing_is_listed(tmp_path: Path) -> None:
    """Name the attempt, the source and the reason of each gap, and the record of an owner."""
    document = ledger(statement=None)
    document["entries"][2]["missing"] = [missing("cost", source="host-b")]
    document["entries"][2]["measured"][0]["method"] = "price_list"
    owned = FULL["entries"][0]["missing"][1]
    document["entries"][0]["missing"] = [owned, missing("cost", source="host-c")]
    code, report = _check(tmp_path, document)
    assert code == 0
    assert report["missing"] == [
        {"attempt_id": "attempt-a", **missing("cost", source="host-c")},
        {"attempt_id": "attempt-a", **owned},
        {"attempt_id": "attempt-f", **missing("cost", source="host-b")},
    ]
    assert report["methods"] == {
        "cost": ["invoice_line", "price_list"],
        "output_tokens": ["invoice_line"],
    }
    assert report["account"]["totals"] == [
        {**amounts("11", "120")[0], "complete": False},
        amounts("11", "120")[1],
    ]


def test_the_order_of_a_file_does_not_change_the_report(tmp_path: Path) -> None:
    """Print the same for every order of the entries, also when one attempt has several."""
    gaps = [("host-b", "no_record"), ("host-a", "no_record"), ("host-a", "no_meter")]
    entries = [
        entry("attempt-a", "completed", "4", missing=[missing("energy", reason, source=source)])
        for source, reason in gaps
    ]
    reports = []
    for order in (entries, entries[::-1]):
        code, report = _check(tmp_path, ledger(entries=order, statement=None))
        assert (code, report.pop("full_byte_sha256") is not None) == (5, True)
        reports.append(report)
    assert reports[0] == reports[1]
    assert [(item["source"], item["reason"]) for item in reports[0]["missing"]] == [
        ("host-a", "no_meter"),
        ("host-a", "no_record"),
        ("host-b", "no_record"),
    ]


def test_a_file_that_is_no_ledger_exits_two(tmp_path: Path) -> None:
    """Report the code and the place, and never what stands there."""
    planted = "Nobody may ever read this sentence"
    code, report = _check(tmp_path, changed(ledger(), ("roster", 0, "terminal_state"), planted))
    assert (code, report) == (
        2,
        {
            "status": "refused",
            "code": "invalid_value",
            "detail": "ledger.roster[0].terminal_state is none of: completed, failed, refused, abandoned",
        },
    )
    code, report = _run("check", str(tmp_path))
    assert (code, report["code"]) == (2, "not_regular_file")


def test_a_file_that_cannot_be_read_exits_three(tmp_path: Path) -> None:
    """Tell an unavailable file from a refused one."""
    unavailable = (3, {"status": "unavailable", "code": "file_unavailable"})
    assert _run("check", str(tmp_path / "absent")) == unavailable
    assert _run("check", "/proc/self/mem") == unavailable


@pytest.mark.parametrize(
    "arguments", [[], ["check"], ["check", "a", "b"], ["verify", "a"], ["--help", "check"]]
)
def test_an_unknown_invocation_exits_four(arguments: list[str]) -> None:
    """Refuse arguments that the usage does not name."""
    assert _run(*arguments) == (4, INVALID)


@pytest.mark.parametrize("arguments", [["--help"], ["-h"], ["check", "--help"], ["check", "-h"]])
def test_help_names_every_exit_code(arguments: list[str]) -> None:
    """Print the usage and exit zero."""
    stream = io.StringIO()
    assert main(arguments, output=stream) == 0
    usage = stream.getvalue()
    assert usage.startswith("usage: probantia spend check LEDGER\n")
    assert "Exit 0 consistent, 2 no valid ledger, 3 unavailable file, 4 invalid" in usage
    assert "5 differences." in usage


def test_the_group_runs_in_a_process_of_its_own(tmp_path: Path) -> None:
    """Read the arguments of the process, and print the report where a shell expects it."""
    path = tmp_path / "ledger.json"
    path.write_bytes(encode(ledger()))
    program = "import sys; from probantia.spend_command import main; sys.exit(main())"
    for arguments, code, status in ((["check", str(path)], 0, "consistent"), ([], 4, None)):
        completed = subprocess.run(
            [sys.executable, "-c", program, *arguments],
            env=child_environment(),
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        assert (completed.returncode, completed.stderr) == (code, "")
        printed = json.loads(completed.stdout)
        assert printed["status"] == (status or INVALID["status"])


def test_a_report_that_cannot_be_written_is_not_a_result(tmp_path: Path) -> None:
    """Turn a zero into three on a closed output, and keep a higher code."""
    path = tmp_path / "ledger.json"
    closed = io.StringIO()
    closed.close()
    for statement, code in (("11", 3), ("9", 5)):
        path.write_bytes(encode(ledger(statement=account(COSTS, statement, "exceeded"))))
        assert main(["check", str(path)], output=closed) == code
