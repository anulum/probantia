# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the cycle command
"""Run ``probantia cycle`` on real files and in processes of its own."""

from __future__ import annotations

import io
import json
import os
import socket
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

import probantia
from cycle_documents import WHOLE, changed, draft, encode, party, text, until
from probantia.command import main
from probantia.cycle_command import main as cycle
from probantia.cycle_folder import read_cycle
from probantia.dry_cycle import DRY_SCENARIOS
from probantia.event_json import MAX_HISTORY_BYTES, event_value, history_sha256, read_events
from probantia.roster import ROSTER_SCHEMA_ID

NOW = "2026-03-20T08:00:00Z"
NAME = "example-cycle"
#: A program that nobody has installed.
PERFORMER = {
    "act": "propose_hypothesis",
    "program": "nobody",
    "party": party("helper"),
    "seconds": 60,
}
INVALID = {"code": "invalid_arguments", "status": "invalid_invocation"}


def _run(*arguments: object) -> tuple[int, dict[str, Any]]:
    """Run the command in process and return its exit code and parsed report."""
    stream = io.StringIO()
    code = main(["cycle", *map(str, arguments)], output=stream)
    return code, json.loads(stream.getvalue())


def _draft(folder: Path, place: int) -> Path:
    path = folder / "event.json"
    path.write_bytes(encode(draft(WHOLE[place])))
    return path


def _file(folder: Path, documents: list[dict[str, Any]]) -> str:
    path = folder / "events.json"
    path.write_bytes(encode(documents))
    return str(path)


def test_the_state_of_a_file_is_printed(tmp_path: Path) -> None:
    """Print where the hand-written cycle stands and end with 0."""
    path = _file(tmp_path, until("grant_compute"))
    code, report = _run("state", path, NOW)
    assert (code, report["status"]) == (0, "legal")
    state = report["state"]
    assert (state["cycle"], state["now"], state["current_step"]) == ("example-cycle", NOW, 8)
    assert state["completed_steps"] == [1, 2, 3, 4, 5, 6, 7]
    assert state["overdue"] == ["start_run"]
    assert state["history_sha256"] == history_sha256(read_events(Path(path).read_bytes()))
    awaited = [act for act in state["next_acts"] if act["awaited"]]
    assert awaited == [
        {
            "act": "start_run",
            "authority": "agent",
            "awaited": True,
            "due": "2026-03-03T06:00:00Z",
            "party": {"name": "runner", "vendor": "vendor-one"},
            "role": "executor",
            "since": "2026-03-02T18:00:00Z",
            "step": 8,
        }
    ]
    assert sum(count["events"] for count in state["counts"]) == 10


def test_a_refused_event_is_reported(tmp_path: Path) -> None:
    """Name the event, the reasons and what is missing, and end with 5."""
    documents = until("freeze_protocol")
    documents[-1] = changed(documents[-1], ("word",), None)
    code, report = _run("state", _file(tmp_path, documents), NOW)
    assert (code, report) == (
        5,
        {
            "status": "refused",
            "refusal": {
                "act": "freeze_protocol",
                "in_the_way": [],
                "missing": [],
                "reasons": ["owner_word_missing"],
                "sequence": 5,
            },
        },
    )


def test_a_file_without_valid_events_is_unreadable(tmp_path: Path) -> None:
    """Say with code and place what is wrong with a document, never repeat it, and end with 2."""
    documents = until("draft_frame")
    documents[1] = changed(documents[1], ("act",), "a planted sentence")
    code, report = _run("state", _file(tmp_path, documents), NOW)
    assert (code, report["status"], report["code"]) == (2, "unreadable", "invalid_value")
    assert report["detail"] == "events[1].act is not a known word"
    path = tmp_path / "events.json"
    path.write_bytes(b"[]" + b" " * MAX_HISTORY_BYTES)
    assert _run("state", str(path), NOW)[1]["code"] == "document_too_large"


def test_only_a_regular_file_is_read(tmp_path: Path) -> None:
    """Refuse a link, a folder, a pipe, a socket and a device, and wait for none of them."""
    target = _file(tmp_path, [])
    link, pipe, address = (tmp_path / name for name in ("link", "pipe", "socket"))
    link.symlink_to(target)
    os.mkfifo(pipe)
    folder = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
    try:  # the path of a socket may have no more than about a hundred characters
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(f"/proc/self/fd/{folder}/socket")
            for path in (link, pipe, address, Path("/dev/null")):
                code, report = _run("state", str(path), NOW)
                assert (code, report["code"]) == (2, "not_regular_file"), path
    finally:
        os.close(folder)
    assert _run("state", target, NOW)[0] == 0
    code, report = _run("state", str(tmp_path), NOW)
    assert (code, report["status"], report["code"]) == (2, "unreadable", "not_a_cycle")


def test_a_missing_file_is_unavailable(tmp_path: Path) -> None:
    """End with 3 when there is no file, or none that may be opened."""
    report = {"code": "file_unavailable", "status": "unavailable"}
    assert _run("state", str(tmp_path / "nothing.json"), NOW) == (3, report)
    assert _run("state", str(tmp_path / "events.json/below"), NOW) == (3, report)


def test_the_time_belongs_to_the_question(tmp_path: Path) -> None:
    """Refuse a time that is none before the file is read, and one before the last event."""
    path = _file(tmp_path, list(WHOLE))
    for now in ("now", "2026-02-30T08:00:00Z", ""):
        assert _run("state", str(tmp_path / "nothing.json"), now) == (4, INVALID)
    early = {"code": "time_before_last_event", "status": "invalid_invocation"}
    assert _run("state", path, "2026-03-02T09:00:00Z") == (4, early)


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["state"],
        ["state", "events.json"],
        ["state", "events.json", NOW, "more"],
        ["steps"],
        ["dry", "nothing of the kind"],
        ["--help", "state"],
    ],
    ids=" ".join,
)
def test_other_arguments_are_an_invalid_invocation(arguments: list[str]) -> None:
    """End with 4 for everything that the usage does not know."""
    assert _run(*arguments) == (4, INVALID)


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_help_names_the_uses_and_the_scenarios(flag: str) -> None:
    """Print the usage with every use, every scenario and the exit codes."""
    stream = io.StringIO()
    assert main(["cycle", flag], output=stream) == 0
    usage = stream.getvalue()
    assert usage.startswith("usage: probantia cycle open FOLDER CYCLE\n")
    for use in ("record FOLDER EVENT", "advance FOLDER ROSTER", "state EVENTS NOW"):
        assert f"       probantia cycle {use}\n" in usage
    assert "probantia cycle dry [SCENARIO ...]" in usage
    assert all(name in usage for name in DRY_SCENARIOS)


def test_the_dry_cycle_ends_with_what_it_reached() -> None:
    """End with 0 when everything was reached, and with 5 and a list when something is missing."""
    code, report = _run("dry")
    assert (code, report["status"], report["result"]["missing"]) == (0, "complete", [])
    assert report["result"]["cycles"] == len(DRY_SCENARIOS)
    assert _run("dry", *DRY_SCENARIOS) == (code, report)
    code, report = _run("dry", "review", "early opening")
    assert (code, report["status"], report["result"]["cycles"]) == (5, "incomplete", 2)
    assert "step 16" in report["result"]["missing"]
    assert "freeze_protocol: refused" not in report["result"]["missing"]


def test_a_failing_destination_is_unavailable(tmp_path: Path) -> None:
    """End with 3 or higher when the report cannot be written, whatever the answer is."""
    closed = io.StringIO()
    closed.close()
    path = _file(tmp_path, [])
    assert cycle(["state", path, NOW], output=closed) == 3
    assert cycle(["dry", "review"], output=closed) == 5
    assert cycle(["--help"], output=closed) == 3
    assert cycle([], output=closed) == 4


def test_the_group_runs_in_a_process_of_its_own(tmp_path: Path) -> None:
    """Give a shell the exit codes for legal, refused, unreadable, unavailable and invalid."""
    legal = _file(tmp_path, list(WHOLE))
    broken = tmp_path / "refused.json"
    broken.write_bytes(encode([WHOLE[1]]))
    nothing = tmp_path / "empty.json"
    nothing.write_bytes(b"")
    program = "import sys; from probantia.cycle_command import main; sys.exit(main())"
    codes = []
    for path in (legal, str(broken), str(nothing), str(tmp_path / "none.json"), None):
        completed = subprocess.run(
            [sys.executable, "-c", program, *(["state", path, NOW] if path else [])],
            env={**os.environ, "PYTHONPATH": str(Path(probantia.__file__).parents[1])},
            capture_output=True,
            text=True,
            check=False,
            timeout=600,
        )
        assert completed.stderr == ""
        assert json.loads(completed.stdout)["status"]
        codes.append(completed.returncode)
    assert codes == [0, 5, 2, 3, 4]


def test_the_command_records_with_its_own_clock(tmp_path: Path) -> None:
    """Open, record and ask from the command line, and tell each end by its exit code."""
    folder, path = tmp_path / "cycle", tmp_path / "event.json"
    assert _run("open", folder, NAME) == (0, {"status": "opened", "cycle": NAME})
    code, report = _run("open", folder, NAME)
    assert (code, report["status"], report["code"]) == (2, "unreadable", "already_there")
    code, report = _run("open", tmp_path / "other", "An Example")
    assert (code, report["status"], report["code"]) == (2, "unreadable", "invalid_value")
    _draft(tmp_path, 0)
    before = datetime.now(UTC).replace(microsecond=0)
    code, report = _run("record", folder, path)
    after = datetime.now(UTC)
    assert (code, report["status"]) == (0, "recorded")
    assert before <= datetime.fromisoformat(report["event"]["recorded_utc"]) <= after
    [event] = read_cycle(folder).events
    assert report["event"] == event_value(event)
    assert report["state"]["current_step"] == 2
    code, report = _run("record", folder, path)
    assert (code, report["status"]) == (5, "refused")
    assert report["refusal"]["reasons"] == ["already_recorded", "record_used_before"]
    path.unlink()
    code, report = _run("record", folder, path)
    assert (code, report["status"], report["code"]) == (3, "unavailable", "file_unavailable")
    now = text(datetime.now(UTC) + timedelta(hours=1))
    code, report = _run("state", folder, now)
    assert (code, report["state"]["history_sha256"]) == (0, history_sha256([event]))
    (folder / "events/notes.txt").write_text("Look here first.")
    code, report = _run("state", folder, now)
    assert (code, report["status"], report["code"]) == (2, "unreadable", "unexpected_entry")
    for wrong in (["open", folder], ["record", folder], ["record", folder, path, "now"]):
        assert _run(*wrong)[0] == 4


def test_the_command_goes_on_with_what_needs_nobody(tmp_path: Path) -> None:
    """Tell a cycle that waits from one that stopped, and name only the acts it waits for."""
    folder, path = tmp_path / "cycle", tmp_path / "roster.json"
    _run("open", folder, NAME)
    roster: dict[str, Any] = {
        "schema_id": ROSTER_SCHEMA_ID,
        "programs": [],
        "run": None,
        "messenger": None,
    }
    path.write_bytes(encode(roster))
    code, report = _run("advance", folder, path)
    assert (code, report["status"], report["stopped"], report["taken"]) == (0, "waiting", None, [])
    assert [one["act"] for one in report["waits_for"]] == ["propose_hypothesis"]
    _run("record", folder, _draft(tmp_path, 0))
    _run("record", folder, _draft(tmp_path, 1))
    code, report = _run("advance", folder, path)
    assert [one["act"] for one in report["waits_for"]] == ["domain_review", "second_vendor_review"]
    # A new draft is possible, and nobody waits for it.
    assert "draft_frame" in [one["act"] for one in report["state"]["next_acts"]]
    path.write_bytes(encode({**roster, "programs": [PERFORMER]}))
    _run("open", tmp_path / "second", NAME)
    code, report = _run("advance", tmp_path / "second", path)
    assert (code, report["status"], report["taken"]) == (5, "stopped", [])
    assert (report["stopped"]["act"], report["stopped"]["code"]) == (
        "propose_hypothesis",
        "unknown_program",
    )
    path.write_text("{}")
    code, report = _run("advance", folder, path)
    assert (code, report["status"], report["code"]) == (2, "unreadable", "missing_field")
    path.unlink()
    code, report = _run("advance", folder, path)
    assert (code, report["status"], report["code"]) == (3, "unavailable", "file_unavailable")
