# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the experiment command
"""Run ``probantia experiment`` on installed packages and real folders."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from probantia.command import main
from probantia.experiment_command import main as experiment
from weighings import FORECASTS, WEIGHTS, bundle, installed

SOUND = "empty pan,1\nsample 1,5\nsample 2,8\n"
SCHEMA = "probantia_admission.adapter_protocol.v1"
DECLARATION: dict[str, Any] = {
    "decided_by": "experiment",
    "document_kind": "declaration",
    "freeze_sha256s": ["1" * 64],
    "name": "weighings",
    "outcome_words": ["supported", "not_supported"],
    "refusal_grounds": ["no_weights"],
    "schema_id": SCHEMA,
    "scorer_sha256": "2" * 64,
    "units": [{"name": name, "parent": None} for name in ("empty pan", "sample 1", "sample 2")],
}
INVALID = {"code": "invalid_arguments", "status": "invalid_invocation"}
EXPERIMENTS = {
    "weighings": "Weighings",
    "talk": "Talks",
    "break": "NeedsWeights",
}


def asked(*arguments: object) -> tuple[int, dict[str, Any]]:
    """Run the command in this process and return its exit code and parsed report."""
    stream = io.StringIO()
    code = main(["experiment", *map(str, arguments)], output=stream)
    return code, json.loads(stream.getvalue())


def named(name: str) -> dict[str, str]:
    """Return an experiment of the installed package as the report names it."""
    target = f"scale_command:{EXPERIMENTS[name]}"
    return {"name": name, "package": "scale", "version": "1.2", "target": target}


def files(folder: Path) -> list[dict[str, str]]:
    """Return the files of a bundle as the report names them."""
    return [
        {"name": path.name, "sha256": sha256(path.read_bytes()).hexdigest()}
        for path in sorted(folder.iterdir())
    ]


@pytest.fixture
def site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Install a package with three experiments, and put it on the path of this process."""
    place = tmp_path / "site"
    installed(place, "scale", "1.2", EXPERIMENTS, "scale_command")
    monkeypatch.syspath_prepend(place)
    return place


@pytest.mark.usefixtures("site")
def test_the_installed_experiments_are_listed() -> None:
    """Print each with its package and version, and end with 0."""
    code, report = asked("list")
    assert (code, report["status"]) == (0, "listed")
    found = [one for one in report["experiments"] if one["package"] == "scale"]
    assert found == [named("break"), named("talk"), named("weighings")]


@pytest.mark.usefixtures("site")
def test_an_accepted_bundle_is_reported_with_everything_that_was_found(tmp_path: Path) -> None:
    """Print the documents of the answers, the files that they are about, and the counts."""
    folder = bundle(tmp_path / "bundle", weights="empty pan,1\nsample 1,5\n")
    inspection = {
        "document_kind": "inspection",
        "ground": None,
        "schema_id": SCHEMA,
        "units": [
            {
                "reason": "The empty pan shows the drift of the scale.",
                "state": "excluded",
                "unit": "empty pan",
            },
            {"reason": None, "state": "scored", "unit": "sample 1"},
            {"reason": "It was not weighed.", "state": "missing", "unit": "sample 2"},
        ],
    }
    canonical = json.dumps(inspection, separators=(",", ":"), sort_keys=True).encode()
    assert asked("ask", "weighings", folder) == (
        0,
        {
            "status": "accepted",
            "experiment": named("weighings"),
            "declaration": DECLARATION,
            "files": files(folder),
            "inspection": inspection,
            "outcome": {
                "decided_by": "experiment",
                "document_kind": "outcome",
                "schema_id": SCHEMA,
                "scored_zero": 1,
                "word": "supported",
            },
            "counts": {
                "record_sha256": sha256(canonical).hexdigest(),
                "enrolled": 3,
                "observed": 2,
                "missing_acquisition": 1,
                "candidate_abstained": 0,
                "excluded_by_protocol": 1,
                "scored_zero": 1,
                "paired": 1,
                "without_reason": 0,
            },
        },
    )


@pytest.mark.usefixtures("site")
def test_a_refused_bundle_has_a_ground_and_no_counts(tmp_path: Path) -> None:
    """End with 5, because the experiment has said no."""
    folder = bundle(tmp_path / "bundle", weights=None)
    code, report = asked("ask", "weighings", folder)
    assert (code, report["status"], report["files"]) == (5, "refused", files(folder))
    assert (report["inspection"]["ground"], report["inspection"]["units"]) == ("no_weights", [])
    assert (report["outcome"], report["counts"]) == (None, None)


@pytest.mark.usefixtures("site")
def test_an_experiment_with_a_fault_has_said_nothing(tmp_path: Path) -> None:
    """End with 2, name the faults and print no answer beside them."""
    folder = bundle(tmp_path / "bundle", weights=None)
    faults = [
        {"code": "raised", "where": where, "detail": "FileNotFoundError"}
        for where in ("inspect(0)", "outcome(0)")
    ]
    report = {"status": "faulty", "experiment": named("break"), "faults": faults}
    assert asked("ask", "break", folder) == (2, report)


@pytest.mark.usefixtures("site")
def test_two_bundles_are_compared_in_their_order(tmp_path: Path) -> None:
    """End with 0 only when they agree, and say what the experiment found in each."""
    first = bundle(tmp_path / "first", weights=SOUND)
    again = bundle(tmp_path / "again", weights=SOUND)
    (again / "notes.txt").write_text("It rained.\n", encoding="utf-8")
    other = bundle(tmp_path / "other", weights=SOUND.replace("8", "7"))
    bare = bundle(tmp_path / "bare", weights=None)
    for second, status, deciding, reported in (
        (again, "agrees", [], ["The second has 1 more files."]),
        (other, "differs", ["sample 2 differs."], []),
        (bare, "undecided", ["One bundle has no weights."], []),
    ):
        code, report = asked("compare", "weighings", first, second)
        assert (code, report["status"]) == (0 if status == "agrees" else 5, status)
        assert (report["experiment"], report["declaration"]) == (named("weighings"), DECLARATION)
        assert report["comparison"] == {
            "deciding": deciding,
            "document_kind": "comparison",
            "reported": reported,
            "result": status,
            "schema_id": SCHEMA,
        }
        assert [one["files"] for one in report["bundles"]] == [files(first), files(second)]
        grounds = [one["inspection"]["ground"] for one in report["bundles"]]
        assert grounds == [None, "no_weights" if second == bare else None]


@pytest.mark.usefixtures("site")
def test_what_cannot_be_asked_is_reported(tmp_path: Path) -> None:
    """Tell an unknown name, a name of two packages, a missing folder and a link in a folder apart."""
    folder = bundle(tmp_path / "bundle", weights=SOUND)
    unknown = {"code": "unknown_experiment", "detail": "no installed package has it"}
    assert asked("ask", "scale", folder) == (3, {"status": "unavailable", **unknown})
    installed(tmp_path / "site", "balance", "0.1", {"talk": "Talks"}, "balance_command")
    both = "more than one has it: balance, scale"
    ambiguous = {"code": "ambiguous_experiment", "detail": both}
    assert asked("ask", "talk", folder) == (3, {"status": "unavailable", **ambiguous})
    unavailable = {"status": "unavailable", "code": "file_unavailable"}
    assert asked("ask", "weighings", tmp_path / "nothing") == (3, unavailable)
    assert asked("compare", "weighings", folder, tmp_path / "nothing") == (3, unavailable)
    (folder / "link").symlink_to(folder / WEIGHTS)
    unreadable = {
        "status": "unreadable",
        "code": "not_regular_file",
        "detail": "the bundle holds more than regular files",
    }
    assert asked("ask", "weighings", folder) == (2, unreadable)


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["ask"],
        ["ask", "weighings"],
        ["ask", "weighings", "one", "two"],
        ["compare", "weighings", "one"],
        ["list", "weighings"],
        ["--help", "list"],
        ["find"],
    ],
)
def test_other_arguments_are_an_invalid_invocation(arguments: list[str]) -> None:
    """End with 4 before any experiment is looked for."""
    assert asked(*arguments) == (4, INVALID)


@pytest.mark.parametrize("option", ["--help", "-h"])
def test_the_usage_names_every_subcommand_and_exit_code(option: str) -> None:
    """Print the usage and end with 0."""
    stream = io.StringIO()
    assert experiment([option], output=stream) == 0
    usage = stream.getvalue()
    for line in ("list", "ask NAME FOLDER", "compare NAME FIRST SECOND"):
        assert f"probantia experiment {line}\n" in usage
    assert [code for code in "0123456789" if f" {code} " in usage] == ["0", "2", "3", "4", "5"]


def test_the_arguments_and_the_output_default_to_those_of_the_process(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Read the arguments after the name of the program, and print to standard output."""
    monkeypatch.setattr(sys, "argv", ["probantia", "find"])
    assert experiment() == 4
    assert json.loads(capsys.readouterr().out) == INVALID
    monkeypatch.setattr(sys, "argv", ["probantia", "list"])
    assert experiment() == 0
    assert json.loads(capsys.readouterr().out)["status"] == "listed"


def test_a_report_that_cannot_be_written_is_no_success() -> None:
    """End with 3 when the destination is closed, and keep a higher code."""
    closed = io.StringIO()
    closed.close()
    assert experiment(["list"], output=closed) == 3
    assert experiment(["find"], output=closed) == 4


@pytest.mark.usefixtures("site")
def test_what_an_experiment_prints_goes_to_standard_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Leave nothing but the report on standard output."""
    folder = bundle(tmp_path / "bundle", weights=SOUND)
    assert experiment(["ask", "talk", str(folder)]) == 0
    printed = capsys.readouterr()
    assert json.loads(printed.out)["status"] == "accepted"
    assert {*printed.err.splitlines()} == {f"weights of {FORECASTS} {WEIGHTS}"}


def test_the_command_runs_in_a_process_of_its_own(tmp_path: Path) -> None:
    """Keep what the experiment prints out of the report, and leave the bundle as it was."""
    installed(tmp_path / "site", "scale", "1.2", EXPERIMENTS, "scale_command")
    folder = bundle(tmp_path / "bundle", weights=SOUND)
    before = files(folder)
    path = os.pathsep.join([str(tmp_path / "site"), *filter(None, sys.path)])
    done = subprocess.run(
        [sys.executable, "-c", "import sys, probantia.command as c; sys.exit(c.run())"]
        + ["experiment", "ask", "talk", str(folder)],
        env={**os.environ, "PYTHONPATH": path},
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["status"] == "accepted"
    assert f"weights of {FORECASTS} {WEIGHTS}" in done.stderr
    assert files(folder) == before
