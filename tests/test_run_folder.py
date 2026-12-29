# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the record of a run
"""Run a real program between the documents, and break off at every step of the writing."""

from __future__ import annotations

import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from cycle_documents import FRAME as CYCLE_FRAME
from cycle_documents import events, legal, until
from probantia.folder_image import folder_image
from probantia.run_check import check_run
from probantia.run_error import RunError, RunErrorCode
from probantia.run_folder import close_run, end_run, open_run
from probantia.run_json import parse_after, parse_before, parse_manifest, record_sha256
from probantia.run_record import Ending, ReadAfter, RunState, Unreadable, run_state, shortfalls
from probantia.spend_record import parse_entry
from real_runs import (
    NEED,
    TOO_MUCH,
    child_environment,
    closed_run,
    plan,
    sources,
    spent,
    start,
)


def _refused(code: RunErrorCode, step: Callable[[], object]) -> RunError:
    with pytest.raises(RunError) as caught:
        step()
    assert caught.value.code == code
    return caught.value


def _names(run: Path) -> list[str]:
    return sorted(os.listdir(run))


def test_a_run_is_written_down_from_its_start_to_its_end(tmp_path: Path) -> None:
    """Store each document at its time, and name in each what was seen."""
    reads, run = sources(tmp_path), tmp_path / "run"
    planned = plan(reads)
    began = datetime.now(UTC).replace(microsecond=0)
    before = open_run(run, planned, reads)
    assert _names(run) == ["before.json", "output"]
    assert os.listdir(run / "output") == []
    assert before.plan == planned
    assert [one.name for one in before.reads] == ["data", "tools"]
    assert [one.image for one in before.reads] == [
        folder_image(reads["data"]),
        folder_image(reads["tools"]),
    ]
    assert before.shortfalls == ()
    after = end_run(run, reads, "exited", start(run, planned))
    assert _names(run) == ["after.json", "before.json", "output"]
    assert after.output == folder_image(run / "output")
    assert (run / "output" / "sum.txt").read_text(encoding="utf-8") == "42\n"
    assert after.reads == (ReadAfter("data", ()), ReadAfter("tools", ()))
    entry = spent("complete")
    manifest = close_run(run, entry)
    assert _names(run) == ["after.json", "before.json", "manifest.json", "output", "spend.json"]
    assert manifest.state == "complete"
    assert parse_before((run / "before.json").read_bytes()) == before
    assert parse_after((run / "after.json").read_bytes()) == after
    assert parse_entry((run / "spend.json").read_bytes()) == entry
    assert parse_manifest((run / "manifest.json").read_bytes()) == manifest
    assert after.before_sha256 == manifest.before_sha256 == record_sha256(before)
    assert manifest.after_sha256 == record_sha256(after)
    spend = hashlib.sha256((run / "spend.json").read_bytes()).hexdigest()
    assert manifest.spend_entry_sha256 == spend
    times = [datetime.fromisoformat(one.recorded_utc) for one in (before, after, manifest)]
    order = [began, *times, datetime.now(UTC)]
    assert order == sorted(order)


@pytest.mark.parametrize(
    ("ending", "state", "kinds"),
    [
        ("exited", "complete", ["final_image_witness", "run_manifest", "spend_entry"]),
        ("time_limit", "failed", ["run_manifest", "spend_entry"]),
        ("unobserved", "incomplete", ["final_image_witness", "run_manifest", "spend_entry"]),
    ],
)
def test_the_cycle_cites_a_real_run(
    tmp_path: Path, ending: Ending, state: RunState, kinds: list[str]
) -> None:
    """Accept the events of a run that cite its documents by the digests of the stored files."""
    reads, run = sources(tmp_path), tmp_path / "run"
    planned = replace(plan(reads), frame_sha256=CYCLE_FRAME)
    open_run(run, planned, reads)
    code = start(run, planned)
    end_run(run, reads, ending, code if ending == "exited" else None)
    manifest = close_run(run, spent(state))
    names = {
        "pre_execution_witness": "before.json",
        "final_image_witness": "after.json",
        "run_manifest": "manifest.json",
        "spend_entry": "spend.json",
    }

    def cited(*wanted: str) -> list[dict[str, str]]:
        return [
            {"kind": kind, "sha256": hashlib.sha256((run / names[kind]).read_bytes()).hexdigest()}
            for kind in wanted
        ]

    told = until("finish_run")
    told[-2]["records"] = cited("pre_execution_witness")
    told[-1] |= {"outcome": manifest.state, "records": cited(*kinds)}
    legal(events(told))
    [kept] = [one["sha256"] for one in told[-1]["records"] if one["kind"] == "run_manifest"]
    assert kept == record_sha256(manifest)
    assert check_run(run, kept).status == "sound"


def test_a_machine_that_offers_too_little_is_written_down(tmp_path: Path) -> None:
    """Store a refusal with every reason, and let nothing be recorded after it."""
    reads, run = sources(tmp_path), tmp_path / "run"
    before = open_run(run, plan(reads, TOO_MUCH), reads)
    assert before.shortfalls == ("processors", "memory", "free_space")
    assert parse_before((run / "before.json").read_bytes()) == before
    _refused("not_admitted", lambda: end_run(run, reads, "exited", 0))
    assert _names(run) == ["before.json", "output"]


def test_the_root_file_system_needs_a_permission(tmp_path: Path) -> None:
    """Refuse a run on the root file system exactly when the plan does not allow it."""
    reads, run = sources(tmp_path), tmp_path / "run"
    before = open_run(run, plan(reads, replace(NEED, root_filesystem=False)), reads)
    on_root = tmp_path.stat().st_dev == Path("/").stat().st_dev
    assert before.host.root_filesystem == on_root
    assert before.shortfalls == (("root_filesystem",) if on_root else ())
    rooted = replace(before.host, root_filesystem=True)
    assert shortfalls(replace(NEED, root_filesystem=False), rooted) == ("root_filesystem",)
    assert shortfalls(replace(NEED, root_filesystem=True), rooted) == ()


@pytest.mark.parametrize("need", ["processors", "memory_bytes", "free_bytes"])
def test_a_machine_suffices_up_to_the_last_unit(tmp_path: Path, need: str) -> None:
    """Admit a need that is just what the machine offers, and refuse one unit more."""
    host = open_run(tmp_path / "run", plan(sources(tmp_path)), {}).host
    offered = getattr(host, need)
    assert shortfalls(replace(NEED, **{need: offered}), host) == ()
    word = {"processors": "processors", "memory_bytes": "memory", "free_bytes": "free_space"}
    assert shortfalls(replace(NEED, **{need: offered + 1}), host) == (word[need],)


@pytest.mark.parametrize(
    ("ending", "code", "state"),
    [
        ("exited", 0, "complete"),
        ("exited", 1, "failed"),
        ("signalled", 9, "failed"),
        ("time_limit", None, "failed"),
        ("output_limit", None, "failed"),
        ("not_started", None, "failed"),
        ("unobserved", None, "incomplete"),
    ],
)
def test_the_state_follows_from_the_ending(
    tmp_path: Path, ending: Ending, code: int | None, state: RunState
) -> None:
    """Close a run with a whole output by how its program ended."""
    reads, run = sources(tmp_path), tmp_path / "run"
    planned = plan(reads)
    open_run(run, planned, reads)
    start(run, planned)
    end_run(run, reads, ending, code)
    assert close_run(run, spent(state)).state == state


def test_a_run_without_an_expected_file_is_incomplete(tmp_path: Path) -> None:
    """Miss the file that a complete run leaves, although the program was content."""
    reads, run = sources(tmp_path), tmp_path / "run"
    planned = plan(reads)
    before = open_run(run, planned, reads)
    assert start(run, planned) == 0
    (run / "output" / "sum.txt").rename(run / "output" / "total.txt")
    after = end_run(run, reads, "exited", 0)
    assert run_state(before, after) == "incomplete"


def test_a_program_that_changes_what_it_reads_has_failed(tmp_path: Path) -> None:
    """See what became of the folders that the program read, and do not call the run complete."""
    reads, run = sources(tmp_path), tmp_path / "run"
    planned = plan(reads)
    before = open_run(run, planned, reads)
    assert start(run, planned) == 0
    (reads["data"] / "numbers").write_text("20\n22\n", encoding="utf-8")
    (reads["data"] / "more").write_bytes(b"")
    after = end_run(run, reads, "exited", 0)
    [data, tools] = after.reads
    assert not isinstance(data.differences, Unreadable)
    assert [(one.path, one.kind) for one in data.differences] == [
        ("more", "added"),
        ("numbers", "changed"),
    ]
    assert tools == ReadAfter("tools", ())
    assert run_state(before, after) == "failed"


def test_what_has_no_image_is_written_down_as_such(tmp_path: Path) -> None:
    """Record why the output, or a folder that was read, can no longer be read."""
    reads, run = sources(tmp_path), tmp_path / "run"
    before = open_run(run, plan(reads), reads)
    (run / "output" / "sum.txt").symlink_to(reads["data"] / "numbers")
    (reads["tools"] / "pipe").symlink_to("add")
    after = end_run(run, reads, "exited", 0)
    assert after.output == Unreadable("unsupported_file", "sum.txt")
    assert after.reads[1] == ReadAfter("tools", Unreadable("unsupported_file", "pipe"))
    assert run_state(before, after) == "failed"
    assert close_run(run, spent("failed")).state == "failed"


def test_an_output_without_an_image_alone_is_a_failure(tmp_path: Path) -> None:
    """Fail a run whose program was content and changed nothing that it read."""
    reads, run = sources(tmp_path), tmp_path / "run"
    before = open_run(run, plan(reads), reads)
    (run / "output" / "sum.txt").symlink_to(reads["data"] / "numbers")
    assert run_state(before, end_run(run, reads, "exited", 0)) == "failed"


def test_nothing_is_recorded_twice(tmp_path: Path) -> None:
    """Refuse a second start, a second end and a second manifest, and change no document."""
    run = closed_run(tmp_path)
    reads = {name: tmp_path / name for name in ("tools", "data")}
    stored = {name: (run / name).read_bytes() for name in _names(run) if name != "output"}
    _refused("already_recorded", lambda: open_run(run, plan(reads), reads))
    refusal = _refused("already_recorded", lambda: end_run(run, reads, "unobserved"))
    assert "after.json" in refusal.detail
    refusal = _refused("already_recorded", lambda: close_run(run, spent("complete")))
    assert "manifest.json" in refusal.detail
    other = replace(spent("complete"), request_sha256="b" * 64)
    refusal = _refused("already_recorded", lambda: close_run(run, other))
    assert "spend.json" in refusal.detail
    assert stored == {name: (run / name).read_bytes() for name in stored}


def test_each_step_needs_the_one_before(tmp_path: Path) -> None:
    """Refuse an end without a start and a manifest without an end."""
    reads, run = sources(tmp_path), tmp_path / "run"
    run.mkdir()
    refusal = _refused("no_witness", lambda: end_run(run, reads, "exited", 0))
    assert "before.json" in refusal.detail
    _refused("no_witness", lambda: close_run(run, spent("complete")))
    open_run(tmp_path / "second", plan(reads), reads)
    refusal = _refused("no_witness", lambda: close_run(tmp_path / "second", spent("complete")))
    assert "after.json" in refusal.detail


def test_the_end_names_the_folders_of_the_start(tmp_path: Path) -> None:
    """Refuse an end that leaves out a folder or brings another one."""
    reads, run = sources(tmp_path), tmp_path / "run"
    open_run(run, plan(reads), reads)
    _refused("reads_disagree", lambda: end_run(run, {"data": reads["data"]}, "exited", 0))
    more = {**reads, "more": reads["data"]}
    _refused("reads_disagree", lambda: end_run(run, more, "exited", 0))


@pytest.mark.parametrize(
    ("attempt", "state"), [("add-2", "complete"), ("add-1", "failed"), ("add-1", "incomplete")]
)
def test_the_entry_of_another_attempt_or_end_is_refused(
    tmp_path: Path, attempt: str, state: RunState
) -> None:
    """Take only what this attempt used, with the end that it had."""
    reads, run = sources(tmp_path), tmp_path / "run"
    planned = plan(reads)
    open_run(run, planned, reads)
    end_run(run, reads, "exited", start(run, planned))
    _refused("spend_disagrees", lambda: close_run(run, spent(state, attempt)))
    assert "spend.json" not in _names(run)


def test_a_failed_run_has_no_completed_entry(tmp_path: Path) -> None:
    """Refuse an entry that calls a failed attempt completed."""
    reads, run = sources(tmp_path), tmp_path / "run"
    open_run(run, plan(reads), reads)
    end_run(run, reads, "exited", 1)
    _refused("spend_disagrees", lambda: close_run(run, spent("complete")))


def test_a_start_that_is_refused_leaves_nothing(tmp_path: Path) -> None:
    """Make no folder for a plan, a name or a source that cannot be written down."""
    reads, run = sources(tmp_path), tmp_path / "run"
    planned = plan(reads)
    _refused("empty_set", lambda: open_run(run, replace(planned, command=()), reads))
    _refused("invalid_value", lambda: open_run(run, planned, {"The data": reads["data"]}))
    _refused("unavailable", lambda: open_run(run, planned, {"data": tmp_path / "nowhere"}))
    _refused("unavailable", lambda: open_run(tmp_path / "no" / "run", planned, reads))
    assert _names(tmp_path) == ["data", "tools"]


def test_an_end_that_is_none_is_refused(tmp_path: Path) -> None:
    """Store no end whose code does not belong to it."""
    reads, run = sources(tmp_path), tmp_path / "run"
    open_run(run, plan(reads), reads)
    _refused("wrong_type", lambda: end_run(run, reads, "exited"))
    _refused("invalid_value", lambda: end_run(run, reads, "time_limit", 0))
    assert _names(run) == ["before.json", "output"]


def test_a_folder_that_takes_nothing_is_unavailable(tmp_path: Path) -> None:
    """Say so when the folder of the run, or a document in it, cannot be made."""
    reads, run = sources(tmp_path), tmp_path / "run"
    closed = tmp_path / "closed"
    closed.mkdir(mode=0o500)
    _refused("unavailable", lambda: open_run(closed / "run", plan(reads), reads))
    open_run(run, plan(reads), reads)
    run.chmod(0o500)
    refusal = _refused("unavailable", lambda: end_run(run, reads, "exited", 0))
    assert "after.json" in refusal.detail
    run.chmod(0o700)
    (run / "before.json").chmod(0)
    refusal = _refused("unavailable", lambda: end_run(run, reads, "exited", 0))
    assert "before.json" in refusal.detail


def test_a_writing_that_fails_leaves_no_document(tmp_path: Path) -> None:
    """Give no name to the part of a document that the system still took."""
    reads, run = sources(tmp_path), tmp_path / "run"
    open_run(run, plan(reads), reads)
    limit = resource.getrlimit(resource.RLIMIT_FSIZE)
    handler = signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (100, limit[1]))
    try:
        _refused("unavailable", lambda: end_run(run, reads, "exited", 0))
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, limit)
        signal.signal(signal.SIGXFSZ, handler)
    assert _names(run) == ["before.json", "output"]
    assert end_run(run, reads, "exited", 0).ending == "exited"


#: Writes down one run after another, and in each kills the writer one opened or made file later.
#: It prints for each what the check says about what was left, and the state after the repair.
WRITER = """
import json, os, signal, sys
from pathlib import Path
from probantia.run_check import check_run
from probantia.run_folder import close_run, end_run, open_run
from real_runs import plan, sources, spent

root = Path(sys.argv[1])
reads = sources(root)

def write(run, left):
    def step(event, arguments):
        nonlocal left
        if event in ("open", "os.mkdir", "os.link"):
            left -= 1
            if left < 0:
                os.kill(os.getpid(), signal.SIGKILL)
    sys.addaudithook(step)
    open_run(run, plan(reads), reads)
    (run / "output" / "sum.txt").write_text("42")
    end_run(run, reads, "exited", 0)
    close_run(run, spent("complete"))

def repaired(run):
    if not (run / "before.json").exists():
        return "nothing began"
    if not (run / "after.json").exists():
        end_run(run, reads, "unobserved")
        return close_run(run, spent("incomplete")).state
    return close_run(run, spent("complete")).state

for left in range(1000):
    run = root / f"run-{left}"
    if (child := os.fork()) == 0:
        write(run, left)
        os._exit(0)
    ended = os.waitstatus_to_exitcode(os.waitpid(child, 0)[1])
    if not run.exists():
        print(json.dumps([ended, None, 0, None]))
        continue
    found = check_run(run)
    line = [ended, found.status, len(found.findings)]
    if ended == 0:
        print(json.dumps([*line, None]))
        break
    print(json.dumps([*line, repaired(run)]))
"""


def test_a_writer_that_is_killed_leaves_no_half_run(tmp_path: Path) -> None:
    """Kill the writer before every file that it opens, makes or links, and repair what is left."""
    command = [sys.executable, "-c", WRITER, str(tmp_path)]
    found = subprocess.run(
        command, env=child_environment(), capture_output=True, text=True, check=True
    )
    [*killed, last] = [json.loads(line) for line in found.stdout.splitlines()]
    assert last == [0, "sound", 0, None]
    assert {ended for ended, *_ in killed} == {-signal.SIGKILL}
    outcomes = {(status, findings, repair) for _, status, findings, repair in killed}
    assert outcomes == {
        (None, 0, None),  # before the folder of the run was made
        ("unfinished", 0, "nothing began"),
        ("unfinished", 0, "incomplete"),
        ("unfinished", 0, "complete"),
    }
