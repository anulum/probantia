# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the command that checks a stored run
"""Run the command on real stored runs and read its reports."""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from probantia import command
from probantia.folder_image import folder_image, image_sha256
from probantia.run_command import main
from probantia.run_folder import close_run, end_run, open_run
from probantia.run_record import Harness
from real_runs import FRAME, TOO_MUCH, child_environment, closed_run, plan, sources, spent


def _report(*arguments: str) -> tuple[int, dict[str, Any]]:
    """Run the command through the entry point of the project."""
    output = io.StringIO()
    code = command.main(["run", *arguments], output=output)
    assert output.getvalue().count("\n") == 1
    return code, json.loads(output.getvalue())


def test_a_sound_run_is_reported_with_its_identities(tmp_path: Path) -> None:
    """Print who ran, under which frame, what was read, how it ended and the kept digest."""
    run = closed_run(tmp_path, Harness("steps", "a-harness", "1.0", "a_harness:run"))
    kept = hashlib.sha256((run / "manifest.json").read_bytes()).hexdigest()
    code, report = _report("check", str(run), kept)
    start, end = report.pop("start"), report.pop("end")
    assert (code, report) == (
        0,
        {"status": "sound", "state": "complete", "manifest_sha256": kept, "findings": []},
    )
    assert start == {
        "recorded_utc": json.loads((run / "before.json").read_bytes())["recorded_utc"],
        "attempt_id": "add-1",
        "frame_sha256": FRAME,
        "harness": {
            "name": "steps",
            "package": "a-harness",
            "version": "1.0",
            "target": "a_harness:run",
        },
        "shortfalls": [],
        "reads": {name: image_sha256(folder_image(tmp_path / name)) for name in ("data", "tools")},
    }
    assert end == {
        "recorded_utc": json.loads((run / "after.json").read_bytes())["recorded_utc"],
        "ending": "exited",
        "code": 0,
        "output": image_sha256(folder_image(run / "output")),
        "reads_changed": [],
    }
    assert _report("check", str(run)) == (0, {**report, "start": start, "end": end})


def test_an_altered_run_is_reported_with_each_finding(tmp_path: Path) -> None:
    """Name each path with its code and its reason, and answer no."""
    run = closed_run(tmp_path)
    (run / "output" / "sum.txt").unlink()
    code, report = _report("check", str(run), "0" * 64)
    assert (code, report["status"]) == (5, "altered")
    assert report["findings"] == [
        {"path": "output/sum.txt", "code": "missing", "detail": ""},
        {
            "path": "manifest.json",
            "code": "wrong_digest",
            "detail": "the caller names another digest",
        },
    ]


def test_a_run_that_changed_its_sources_names_them(tmp_path: Path) -> None:
    """List the folders that are no longer the same, and why the output has no image."""
    reads, run = sources(tmp_path), tmp_path / "run"
    open_run(run, plan(reads), reads)
    (reads["data"] / "numbers").write_bytes(b"1\n")
    (run / "output" / "link").symlink_to("nowhere")
    end_run(run, reads, "signalled", 9)
    code, report = _report("check", str(run))
    assert (code, report["status"], report["state"]) == (5, "unfinished", None)
    assert report["manifest_sha256"] is None
    assert (report["end"]["ending"], report["end"]["code"]) == ("signalled", 9)
    assert report["end"]["reads_changed"] == ["data"]
    assert report["end"]["output"] == {"code": "unsupported_file", "detail": "link"}
    close_run(run, spent("failed"))
    code, report = _report("check", str(run))
    assert (code, report["status"], report["state"]) == (0, "sound", "failed")


def test_a_refused_start_is_reported_with_every_reason(tmp_path: Path) -> None:
    """Print in what the machine offered too little, and that nothing ended."""
    reads, run = sources(tmp_path), tmp_path / "run"
    open_run(run, plan(reads, TOO_MUCH), reads)
    code, report = _report("check", str(run))
    assert (code, report["status"], report["end"]) == (5, "not_admitted", None)
    assert report["start"]["shortfalls"] == ["processors", "memory", "free_space"]


def test_a_path_that_holds_no_run_is_told_apart(tmp_path: Path) -> None:
    """Tell a file from a path that is not there, and an empty folder from both."""
    (tmp_path / "file").write_bytes(b"")
    (tmp_path / "empty").mkdir()
    assert _report("check", str(tmp_path / "file")) == (
        2,
        {"status": "refused", "code": "not_a_folder", "detail": "the path is itself no folder"},
    )
    unavailable = {"status": "unavailable", "code": "unavailable"}
    assert _report("check", str(tmp_path / "nowhere")) == (3, unavailable)
    code, report = _report("check", str(tmp_path / "empty"))
    assert (code, report["status"], report["start"]) == (5, "unfinished", None)


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["check"],
        ["verify", "run"],
        ["check", "run", "0" * 63],
        ["check", "run", "0" * 64 + "\n"],
        ["check", "run", "0" * 64, "more"],
    ],
)
def test_another_invocation_is_refused(arguments: list[str]) -> None:
    """Refuse what the usage does not know, also a digest that is none."""
    refused = {"status": "invalid_invocation", "code": "invalid_arguments"}
    assert _report(*arguments) == (4, refused)


@pytest.mark.parametrize("arguments", [["--help"], ["-h"], ["check", "--help"], ["check", "-h"]])
def test_the_usage_names_every_exit_code(
    arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """Print the usage on the standard output when no other one is given."""
    assert main(arguments) == 0
    usage = capsys.readouterr().out
    assert usage.startswith("usage: probantia run check FOLDER [MANIFEST_SHA256]\n")
    assert all(f"{code} " in usage for code in (0, 2, 3, 4, 5))


def test_the_arguments_of_the_process_are_the_default(tmp_path: Path) -> None:
    """Read the command line of a real process when no arguments are given."""
    program = "import sys; from probantia.run_command import main; sys.exit(main())"
    completed = subprocess.run(
        [sys.executable, "-c", program, "check", str(tmp_path)],
        env=child_environment(),
        capture_output=True,
        check=False,
    )
    assert (completed.returncode, completed.stderr) == (5, b"")
    assert json.loads(completed.stdout)["status"] == "unfinished"
