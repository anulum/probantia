# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the steps of a run on the command line
"""Open, start and close runs with the command, and read its reports."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import Any

import pytest

from cycle_documents import events, legal
from launches import install, launch
from probantia import command


@pytest.fixture(autouse=True)
def _installed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Install the harnesses of the tests."""
    install(monkeypatch, tmp_path / "site")


def _report(*arguments: str) -> tuple[int, dict[str, Any]]:
    """Run the command through the entry point of the project."""
    output = io.StringIO()
    code = command.main(["run", *arguments], output=output)
    assert output.getvalue().count("\n") == 1
    return code, json.loads(output.getvalue())


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_command_goes_through_a_run_with_its_cycle(tmp_path: Path) -> None:
    """Record exactly the events that the reports hold, and let the cycle take both."""
    one = launch(tmp_path / "place")
    code, report = _report("open", *one.files("grant_compute"))
    witness = {"kind": "pre_execution_witness", "sha256": _sha256(one.run / "before.json")}
    assert (code, report["status"]) == (0, "opened")
    assert report["event"] == {"act": "start_run", "outcome": "recorded", "records": [witness]}
    assert (report["run"]["status"], report["run"]["end"]) == ("unfinished", None)
    assert report["run"]["start"]["harness"]["name"] == "start"
    told = one.told("start_run")
    told[-1] |= report["event"]
    history = tmp_path / "events.json"
    history.write_text(json.dumps(told), encoding="utf-8")
    order, _, folder = one.files()
    code, report = _report("start", order, str(history), folder)
    assert (code, report["status"]) == (0, "complete")
    kept = _sha256(one.run / "manifest.json")
    assert report["event"] == {
        "act": "finish_run",
        "outcome": "complete",
        "records": [
            {"kind": "final_image_witness", "sha256": _sha256(one.run / "after.json")},
            {"kind": "run_manifest", "sha256": kept},
            {"kind": "spend_entry", "sha256": _sha256(one.run / "spend.json")},
        ],
    }
    run = report["run"]
    assert (run["status"], run["state"], run["findings"]) == ("sound", "complete", [])
    assert (run["manifest_sha256"], run["end"]["code"]) == (kept, 0)
    legal(events([*told, one.told("finish_run")[-1] | report["event"]]))
    assert _report("check", folder, kept) == (0, run)


def test_a_failed_run_is_an_answer_of_no(tmp_path: Path) -> None:
    """Report the event of a failure with its two records."""
    one = launch(tmp_path / "place")
    (tmp_path / "place" / "tools" / "add").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    one.opened()
    code, report = _report("start", *one.files())
    assert (code, report["status"], report["event"]["outcome"]) == (5, "failed", "failed")
    assert [one["kind"] for one in report["event"]["records"]] == ["run_manifest", "spend_entry"]
    assert (report["run"]["status"], report["run"]["end"]["code"]) == ("sound", 1)


def test_a_run_that_its_launcher_left_is_closed(tmp_path: Path) -> None:
    """Report the end of a run that never began."""
    one = launch(tmp_path / "place").opened()
    code, report = _report("close", *one.files())
    assert (code, report["status"], report["event"]["outcome"]) == (5, "failed", "failed")
    assert report["run"]["end"]["ending"] == "not_started"


def test_a_run_without_a_sufficient_machine_has_no_event(tmp_path: Path) -> None:
    """Say no, name every shortfall and give nothing to record."""
    need = {"processors": 2**40, "memory_bytes": 0, "free_bytes": 0, "root_filesystem": True}
    one = launch(tmp_path / "place", need=need)
    code, report = _report("open", *one.files("grant_compute"))
    assert (code, report["status"], report["event"]) == (5, "not_admitted", None)
    assert report["run"]["start"]["shortfalls"] == ["processors"]


@pytest.mark.parametrize("step", ["open", "start", "close"])
def test_a_refused_step_says_why(tmp_path: Path, step: str) -> None:
    """Name the code and the place, and store nothing."""
    one = launch(tmp_path / "place", host="Host A")
    refused = {
        "status": "refused",
        "code": "invalid_value",
        "detail": "order.host has an invalid form",
    }
    assert _report(step, *one.files()) == (2, refused)
    order, history, folder = one.files()
    unavailable = {"status": "unavailable", "code": "unavailable"}
    assert _report(step, str(tmp_path / "nowhere"), history, folder) == (3, unavailable)
    (tmp_path / "link").symlink_to(order)
    code, report = _report(step, str(tmp_path / "link"), history, folder)
    assert (code, report["code"]) == (2, "not_regular_file")
    one.document["host"] = "host-a"
    order, history, folder = one.files()
    assert _report(step, order, str(tmp_path / "nowhere"), folder) == (3, unavailable)
    Path(history).write_bytes(b" " * (16 * 1024 * 1024 + 2))
    code, report = _report(step, order, history, folder)
    assert (code, report["code"]) == (
        (2, "document_too_large") if step == "open" else (2, "not_a_folder")
    )
    assert not one.run.exists()


def test_the_offered_harnesses_are_listed() -> None:
    """Print each harness with its package, its version and its target."""
    code, report = _report("harnesses")
    assert (code, report["status"]) == (0, "listed")
    assert {
        "name": "start",
        "package": "plain-harness",
        "version": "1.0",
        "target": "plain_harness:start",
    } in report["harnesses"]


@pytest.mark.parametrize(
    "arguments",
    [["open"], ["start", "a", "b"], ["close", "a", "b", "c", "d"], ["harnesses", "a"]],
)
def test_a_step_needs_its_three_paths(arguments: list[str]) -> None:
    """Refuse fewer paths and more."""
    refused = {"status": "invalid_invocation", "code": "invalid_arguments"}
    assert _report(*arguments) == (4, refused)
