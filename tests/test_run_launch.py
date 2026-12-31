# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the launcher
"""Start real programs through installed harnesses, and check what is stored of them.

The package of the harnesses lies in a folder of the test. This process and those that it starts
find it by its metadata, as they would find any other installed package.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from itertools import groupby
from pathlib import Path
from typing import Any

import pytest

from cycle_documents import ALLOWED, digest, events, grow, legal
from launches import REQUEST, Launch, install, launch, measure_children
from probantia._strict_json import canonical_bytes
from probantia.event_json import write_events
from probantia.run_check import check_run
from probantia.run_error import RunError, RunErrorCode
from probantia.run_json import parse_after, parse_before, record_sha256
from probantia.run_launch import (
    close_ordered_run,
    finish_records,
    open_ordered_run,
    repeat_ordered_run,
    start_ordered_run,
)
from probantia.run_order import parse_order
from probantia.run_record import Harness, Manifest
from probantia.spend_entry import Entry
from probantia.spend_record import parse_entry


@pytest.fixture(autouse=True)
def _installed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Install the harnesses of the tests, and measure the processes in which they run."""
    install(monkeypatch, tmp_path / "site")
    measure_children(monkeypatch, tmp_path)


def _start(one: Launch, **more: Any) -> Manifest:
    return start_ordered_run(one.run, one.order, one.history("start_run"), **more)


def _close(one: Launch) -> Manifest:
    return close_ordered_run(one.run, one.order, one.history("start_run"))


def _refused(code: RunErrorCode, step: Callable[[], object]) -> str:
    with pytest.raises(RunError) as caught:
        step()
    assert caught.value.code == code, caught.value
    return caught.value.detail


def _left(one: Launch) -> list[str]:
    return sorted(str(path.relative_to(one.run)) for path in one.run.rglob("*"))


def _spent(one: Launch) -> Entry:
    return parse_entry((one.run / "spend.json").read_bytes())


def _ended(one: Launch) -> tuple[str, int | None]:
    after = parse_after((one.run / "after.json").read_bytes())
    return after.ending, after.code


OPENED = ["before.json", "output"]
CLOSED = ["after.json", *OPENED, "manifest.json", "spend.json"]


def test_a_run_goes_from_its_order_into_the_cycle(tmp_path: Path) -> None:
    """Open, record the start, start and close, and let the cycle take the stored records."""
    one = launch(tmp_path / "place")
    before = open_ordered_run(one.run, one.order, one.history("grant_compute"))
    assert _left(one) == OPENED
    assert before.plan.harness == Harness("start", "plain-harness", "1.0", "plain_harness:start")
    assert before.plan.frame_sha256 == one.frame_sha256
    assert before.plan.expected_files == ("files/sum.txt",)
    manifest = _start(one)
    assert manifest.state == "complete"
    output = one.run / "output"
    assert (output / "files" / "sum.txt").read_text(encoding="utf-8") == "42\n"
    assert (output / "stdout").read_bytes() == (output / "stderr").read_bytes() == b""
    told = one.told("finish_run")
    records = finish_records(manifest)
    assert [cited.kind for cited in records] == [
        "final_image_witness",
        "run_manifest",
        "spend_entry",
    ]
    told[-1] |= {
        "outcome": manifest.state,
        "records": [{"kind": cited.kind, "sha256": cited.sha256} for cited in records],
    }
    legal(events(told))
    assert check_run(one.run, record_sha256(manifest)).status == "sound"
    for name, sha256 in zip(("after", "manifest", "spend"), records, strict=True):
        stored = (one.run / f"{name}.json").read_bytes()
        assert hashlib.sha256(stored).hexdigest() == sha256.sha256


BUSY = """#!/bin/sh
i=0
while [ $i -lt 300000 ]; do i=$((i + 1)); done
echo out; echo err >&2
cat /proc/$$/stat > stat
env > environment
"""


def test_the_entry_holds_what_the_program_used(tmp_path: Path) -> None:
    """Count the time of the program itself, although a harness stands between."""
    one = launch(tmp_path / "place", expected_files=["stat"])
    (tmp_path / "place" / "tools" / "add").write_text(BUSY, encoding="utf-8")
    one.opened()
    manifest = _start(one)
    files = one.run / "output" / "files"
    fields = (files / "stat").read_text(encoding="utf-8").rpartition(")")[2].split()
    own = Decimal(int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
    spent = _spent(one)
    used = {one.component: one.quantity for one in spent.measured}
    assert own > 0
    assert used["processor_time"] >= own
    assert used["wall_time"] > 0
    assert {one.source for one in spent.measured} == {"host-a"}
    assert {one.source for one in spent.missing} == {"host-a"}
    assert (spent.attempt_id, spent.terminal_state) == ("add-1", "completed")
    assert spent.request_sha256 == REQUEST
    assert manifest.state == "complete"
    assert (one.run / "output" / "stdout").read_bytes() == b"out\n"
    assert (one.run / "output" / "stderr").read_bytes() == b"err\n"
    seen = (files / "environment").read_text(encoding="utf-8").splitlines()
    assert "PATH=/usr/bin:/bin" in seen
    assert not any(line.startswith("PYTHONPATH=") for line in seen)


@pytest.mark.parametrize(
    ("program", "bounds", "ended"),
    [
        ("exit 3", {}, ("exited", 3)),
        ("kill -TERM $$", {}, ("signalled", 15)),
        ("exec sleep 120", {"seconds": 1}, ("time_limit", None)),
        ("echo 12345", {"output_bytes": 5}, ("output_limit", None)),
    ],
)
def test_a_failed_program_is_recorded_as_it_ended(
    tmp_path: Path, program: str, bounds: dict[str, int], ended: tuple[str, int | None]
) -> None:
    """Store each way to end, and cite for a failure only what the cycle takes."""
    one = launch(tmp_path / "place", bounds={"seconds": 120, "output_bytes": 4096} | bounds)
    (tmp_path / "place" / "tools" / "add").write_text(f"#!/bin/sh\n{program}\n", encoding="utf-8")
    manifest = _start(one.opened())
    assert (manifest.state, _ended(one)) == ("failed", ended)
    assert [cited.kind for cited in finish_records(manifest)] == ["run_manifest", "spend_entry"]
    assert _spent(one).terminal_state == "failed"
    assert check_run(one.run).status == "sound"


def test_a_harness_that_refuses_leaves_its_reason(tmp_path: Path) -> None:
    """Record a run that never began, with the words of the harness."""
    one = launch(tmp_path / "place", release={"folder": "protocol", "path": "secret.json"})
    manifest = _start(one.opened())
    assert (manifest.state, _ended(one)) == ("failed", ("not_started", None))
    refusal = json.loads((one.run / "output" / "refusal.json").read_bytes())
    assert refusal == {"code": "release_missing", "detail": "the secret is not released"}
    assert sorted(os.listdir(one.run / "output")) == ["files", "refusal.json"]
    assert os.listdir(one.run / "output" / "files") == []
    assert check_run(one.run).status == "sound"


def test_a_harness_gets_the_release_that_the_order_names(tmp_path: Path) -> None:
    """Hand over the path of the release."""
    one = launch(tmp_path / "place", release={"folder": "protocol", "path": "secret.json"})
    (tmp_path / "place" / "protocol" / "secret.json").write_text("{}", encoding="utf-8")
    assert _start(one.opened()).state == "complete"


@pytest.mark.parametrize("harness", ["fail", "half", "die", "blind"])
def test_an_end_that_nobody_saw_is_an_incomplete_run(tmp_path: Path, harness: str) -> None:
    """Keep what the program left, and claim nothing about its end."""
    one = launch(tmp_path / "place", harness).opened()
    manifest = _start(one)
    assert (manifest.state, _ended(one)) == ("incomplete", ("unobserved", None))
    assert (one.run / "output" / "files" / "sum.txt").read_text(encoding="utf-8") == "42\n"
    assert _spent(one).terminal_state == "abandoned"
    assert {item.component for item in _spent(one).measured} >= {"processor_time", "wall_time"}
    assert check_run(one.run).status == "sound"


def test_a_harness_that_does_not_come_back_is_ended(tmp_path: Path) -> None:
    """Wait for the bound of the program and the patience, and no longer."""
    bounds = {"seconds": 1, "output_bytes": 4096}
    one = launch(tmp_path / "place", "stay", bounds=bounds).opened()
    manifest = _start(one, patience=1)
    assert (manifest.state, _ended(one)) == ("incomplete", ("unobserved", None))
    [wall] = [item.quantity for item in _spent(one).measured if item.component == "wall_time"]
    assert wall >= 2


def test_what_a_harness_prints_is_not_the_output_of_the_program(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """Send it to the standard error of the launcher."""
    one = launch(tmp_path / "place", "talk").opened()
    assert _start(one).state == "complete"
    printed = capfd.readouterr()
    assert (printed.out, printed.err) == ("", "the harness says hello\n")
    assert (one.run / "output" / "stdout").read_bytes() == b""


def _another(one: Launch, value: Any, *place: str | int) -> None:
    target: Any = one.document
    for step in place[:-1]:
        target = target[step]
    target[place[-1]] = value


@pytest.mark.parametrize(
    ("place", "value"),
    [
        (("command", 0), "/usr/bin/env"),
        (("environment",), []),
        (("bounds", "seconds"), 601),
        (("expected_files",), []),
        (("need", "memory_bytes"), 1),
        (("attempt_id",), "add-2"),
    ],
)
def test_an_order_cannot_change_after_the_opening(
    tmp_path: Path, place: tuple[str | int, ...], value: Any
) -> None:
    """Refuse any other order than that of the witness, and start nothing."""
    one = launch(tmp_path / "place").opened()
    _another(one, value, *place)
    _refused("order_disagrees", lambda: _start(one))
    _refused("order_disagrees", lambda: _close(one))
    assert _left(one) == OPENED


def test_the_folders_cannot_be_others_than_at_the_opening(tmp_path: Path) -> None:
    """Refuse another name for a folder, and other content under the same name."""
    one = launch(tmp_path / "place").opened()
    one.document["reads"][0]["name"] = "a-data"
    _refused("order_disagrees", lambda: _start(one))
    one.document["reads"][0]["name"] = "data"
    (tmp_path / "place" / "data" / "numbers").write_text("1\n", encoding="utf-8")
    assert _refused("reads_disagree", lambda: _start(one)).startswith("data ")
    assert _left(one) == OPENED


def test_a_harness_cannot_change_after_the_opening(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Refuse another version of the package, and still close the run."""
    one = launch(tmp_path / "place").opened()
    shutil.rmtree(tmp_path / "site")
    _refused("unknown_harness", lambda: _start(one))
    install(monkeypatch, tmp_path / "newer", version="1.1")
    _refused("harness_disagrees", lambda: _start(one))
    assert _left(one) == OPENED
    assert _close(one).state == "failed"


def test_a_run_is_opened_only_when_the_cycle_waits_for_it(tmp_path: Path) -> None:
    """Ask the events first, and leave no folder behind."""
    one = launch(tmp_path / "place")
    told = one.told("grant_compute")

    def opened(history: bytes) -> Callable[[], object]:
        return lambda: open_ordered_run(one.run, one.order, history)

    detail = _refused("not_awaited", opened(one.history("decide_request")))
    assert detail == "the cycle does not wait for start_run"
    _refused("not_awaited", opened(b"[]"))
    _refused("not_json", opened(b"["))
    told[-1]["actor"]["authority"] = "agent"
    detail = _refused("history_refused", opened(json.dumps(told).encode()))
    assert detail.startswith("event 10 is refused: ") and "wrong_authority" in detail
    _refused(
        "time_before_last_event", opened(one.history("grant_compute").replace(b"2026-", b"2999-"))
    )
    assert not one.run.exists()


@pytest.mark.parametrize("fault", ["other", "folder", "gone"])
def test_a_run_is_opened_only_with_the_frozen_frame(tmp_path: Path, fault: str) -> None:
    """Compare the ordered file with the frozen digest."""
    one = launch(tmp_path / "place")
    frame = tmp_path / "place" / "protocol" / "frame.json"
    if fault == "other":
        frame.write_text("{}", encoding="utf-8")
    else:
        frame.unlink()
        if fault == "folder":
            frame.mkdir()
    _refused(
        "frame_disagrees",
        lambda: open_ordered_run(one.run, one.order, one.history("grant_compute")),
    )
    assert not one.run.exists()


def test_a_start_must_be_on_record(tmp_path: Path) -> None:
    """Refuse a start that no event cites, or that cites another witness."""
    one = launch(tmp_path / "place").opened()

    def started(history: bytes) -> Callable[[], object]:
        return lambda: start_ordered_run(one.run, one.order, history)

    _refused("not_awaited", started(one.history("grant_compute")))
    told = one.told("start_run")
    told[-1]["records"][0]["sha256"] = digest("another witness")
    _refused("start_not_recorded", started(json.dumps(told).encode()))
    _refused("not_awaited", started(one.history("finish_run")))
    assert _left(one) == OPENED


def test_only_the_newest_start_counts(tmp_path: Path) -> None:
    """Start the second run of a cycle by its own start, not by that of the failed first."""
    one = launch(tmp_path / "place").opened()
    told = one.told("start_run")
    told[-1]["records"][0]["sha256"] = digest("the witness of the first run")
    again = grow(events(told), ("finish_run", "failed"), *ALLOWED, ("start_run", "recorded"))
    [cited] = again[-1].records
    witness = hashlib.sha256((one.run / "before.json").read_bytes()).hexdigest()
    newest = replace(again[-1], records=(replace(cited, sha256=witness),))
    history = write_events((*again[:-1], newest))
    assert start_ordered_run(one.run, one.order, history).state == "complete"


def test_a_frame_that_was_frozen_again_is_another_one(tmp_path: Path) -> None:
    """Refuse a witness of an earlier frame, although the event cites it."""
    one = launch(tmp_path / "place").opened()
    one.frame_sha256 = digest("frame version 2")
    _refused("order_disagrees", lambda: _start(one))


def test_a_run_starts_once(tmp_path: Path) -> None:
    """Refuse a second start, also after the run was closed."""
    one = launch(tmp_path / "place").opened()
    _start(one)
    stored = {name: (one.run / name).read_bytes() for name in CLOSED if name != "output"}
    _refused("already_started", lambda: _start(one))
    _refused("already_recorded", lambda: _close(one))
    assert {name: (one.run / name).read_bytes() for name in stored} == stored


def test_a_machine_that_does_not_suffice_starts_nothing(tmp_path: Path) -> None:
    """Keep the witness with every shortfall."""
    need = {"processors": 2**40, "memory_bytes": 2**52, "free_bytes": 0, "root_filesystem": True}
    one = launch(tmp_path / "place", need=need).opened()
    assert parse_before((one.run / "before.json").read_bytes()).shortfalls == (
        "processors",
        "memory",
    )
    assert _refused("not_admitted", lambda: _start(one)).endswith(": processors, memory")
    assert _left(one) == OPENED


def test_a_path_that_is_no_opened_run_is_refused(tmp_path: Path) -> None:
    """Name what is missing."""
    one = launch(tmp_path / "place")
    _refused("not_a_folder", lambda: _start(one))
    one.run.write_text("a file", encoding="utf-8")
    _refused("not_a_folder", lambda: _start(one))
    one.run.unlink()
    one.run.mkdir()
    _refused("no_witness", lambda: _start(one))


def test_only_one_process_has_a_run(tmp_path: Path) -> None:
    """Refuse a start and a closing while somebody else holds the run."""
    one = launch(tmp_path / "place").opened()
    other = os.open(one.run, os.O_RDONLY)
    fcntl.flock(other, fcntl.LOCK_EX)
    _refused("still_running", lambda: _start(one))
    _refused("still_running", lambda: _close(one))
    os.close(other)
    assert _start(one).state == "complete"


def test_a_run_that_never_started_can_be_closed(tmp_path: Path) -> None:
    """Record that nothing began, and that nobody measured anything."""
    one = launch(tmp_path / "place").opened()
    manifest = _close(one)
    assert (manifest.state, _ended(one)) == ("failed", ("not_started", None))
    spent = _spent(one)
    assert spent.measured == ()
    assert [(item.component, item.reason) for item in spent.missing] == [
        ("accelerator_time", "not_collected"),
        ("energy", "not_collected"),
        ("peak_memory", "not_collected"),
        ("processor_time", "not_collected"),
        ("wall_time", "not_collected"),
    ]
    assert {item.source for item in spent.missing} == {"host-a"}
    _refused("already_recorded", lambda: _close(one))


@pytest.mark.parametrize(
    "told",
    [
        ("melted", 0, ""),
        (None, None, ""),
        ("exited", None, ""),
        ("exited", True, ""),
        ("exited", 256, ""),
        ("exited", -1, ""),
        ("signalled", 0, ""),
        ("signalled", 65, ""),
        ("time_limit", 3, ""),
        ("unobserved", 0, ""),
        ("exited", 0, 5),
        ("exited", "0", ""),
        ("exited" * 1000, 0, ""),
    ],
)
def test_an_end_that_makes_no_sense_counts_as_not_seen(tmp_path: Path, told: Any) -> None:
    """Believe a harness only when the ending and its code belong together."""
    one = launch(tmp_path / "place", "tell", expected_files=[])
    (tmp_path / "place" / "protocol" / "tell.json").write_text(json.dumps(told), encoding="utf-8")
    manifest = _start(one.opened())
    assert (manifest.state, _ended(one)) == ("incomplete", ("unobserved", None))


@pytest.mark.parametrize("told", [("exited", 255), ("signalled", 64), ("signalled", 1)])
def test_an_end_is_believed_up_to_the_last_code(tmp_path: Path, told: Any) -> None:
    """Take the first and the last code of an ending."""
    one = launch(tmp_path / "place", "tell")
    (tmp_path / "place" / "protocol" / "tell.json").write_text(
        json.dumps((*told, "words")), encoding="utf-8"
    )
    assert _start(one.opened()).state == "failed"
    assert _ended(one) == told
    assert (one.run / "output" / "stdout").read_bytes() == b"words"


def test_a_harness_that_cannot_be_loaded_starts_nothing(tmp_path: Path) -> None:
    """Record why, and that the program never began."""
    one = launch(tmp_path / "place", "absent").opened()
    assert (_start(one).state, _ended(one)) == ("failed", ("not_started", None))
    refusal = json.loads((one.run / "output" / "refusal.json").read_bytes())
    assert refusal == {"code": "harness_not_loadable", "detail": "AttributeError"}


def _stored_otherwise(one: Launch, change: Callable[[dict[str, Any]], object]) -> None:
    """Change the stored witness, as if another machine had written it."""
    path = one.run / "before.json"
    document = json.loads(path.read_bytes())
    change(document)
    path.write_bytes(canonical_bytes(document))


@pytest.mark.parametrize("member", ["kernel", "architecture"])
def test_a_run_starts_where_it_was_opened(tmp_path: Path, member: str) -> None:
    """Refuse a start under another kernel or on another kind of machine."""
    one = launch(tmp_path / "place").opened()
    _stored_otherwise(one, lambda document: document["host"].update({member: "another"}))
    _refused("host_disagrees", lambda: _start(one))
    assert _left(one) == OPENED


def test_the_machine_must_still_suffice_at_the_start(tmp_path: Path) -> None:
    """Ask the machine again, because what it offered can be gone."""
    need = {"processors": 0, "memory_bytes": 2**52, "free_bytes": 0, "root_filesystem": True}
    one = launch(tmp_path / "place", need=need).opened()
    offer = {"memory_bytes": 2**52}
    _stored_otherwise(
        one, lambda document: (document["host"].update(offer), document["shortfalls"].clear())
    )
    assert _refused("not_admitted", lambda: _start(one)).endswith(": memory")
    assert _left(one) == OPENED


def test_a_machine_that_suffices_later_does_not_admit_the_run(tmp_path: Path) -> None:
    """Keep to the witness, which says that the run was not admitted."""
    need = {"processors": 0, "memory_bytes": 1, "free_bytes": 0, "root_filesystem": True}
    one = launch(tmp_path / "place", need=need).opened()
    _stored_otherwise(
        one, lambda told: (told["host"].update(memory_bytes=0), told["shortfalls"].append("memory"))
    )
    assert _refused("not_admitted", lambda: _start(one)).endswith(": memory")
    assert _left(one) == OPENED


def test_a_working_folder_that_cannot_be_made_starts_nothing(tmp_path: Path) -> None:
    """Refuse the start when the output takes no folder."""
    one = launch(tmp_path / "place").opened()
    (one.run / "output").chmod(0o500)
    _refused("unavailable", lambda: _start(one))
    (one.run / "output").chmod(0o700)
    assert _start(one).state == "complete"


def _mortal(place: Path, step: int) -> tuple[Launch, Manifest]:
    """Start a harness whose process ends before one of the files that it opens."""
    one = launch(place, "mortal")
    (place / "protocol" / "steps").write_text(str(step), encoding="utf-8")
    return one, _start(one.opened())


@pytest.mark.parametrize("step", [1, 2, 3])
def test_a_harness_that_ends_while_it_writes_has_seen_nothing(tmp_path: Path, step: int) -> None:
    """End its process before each file that it writes after the end of the program."""
    one, manifest = _mortal(tmp_path / "place", step)
    assert (manifest.state, _ended(one)) == ("incomplete", ("unobserved", None))
    written = ["files", "stdout", "stderr"][:step]
    assert sorted(os.listdir(one.run / "output")) == sorted(written)


def test_a_harness_that_would_end_much_later_is_believed(tmp_path: Path) -> None:
    """Record the end of the program when the same harness can write everything."""
    one, manifest = _mortal(tmp_path / "place", 10**6)
    assert (manifest.state, _ended(one)) == ("complete", ("exited", 0))


#: Starts copies of an opened run, each time ending the launcher one step later.
LAUNCHER = """
import json, os, shutil, signal, sys, time
from pathlib import Path
from probantia.run_check import check_run
from probantia.run_error import RunError
from probantia.run_launch import close_ordered_run, start_ordered_run
from probantia.run_order import parse_order
from probantia.spend_record import parse_entry

order, history = parse_order(Path(sys.argv[1]).read_bytes()), Path(sys.argv[2]).read_bytes()
opened = Path(sys.argv[3])

def start(run, left):
    def step(event, arguments):
        nonlocal left
        flags = arguments[2] if event == "open" else 0
        writes = isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR)
        if writes or event in ("os.mkdir", "os.link", "subprocess.Popen", "os.killpg"):
            left -= 1
            if left == 0:
                os.kill(os.getpid(), signal.SIGKILL)
    sys.addaudithook(step)
    start_ordered_run(run, order, history)

def closed(run):
    while True:
        try:
            return close_ordered_run(run, order, history).state
        except RunError as error:
            if error.code == "already_recorded":
                return "closed before"
            if error.code != "still_running":
                raise
            time.sleep(0.01)

for left in range(1, 1000):
    run = opened.with_name(f"run-{left}")
    shutil.copytree(opened, run)
    if (child := os.fork()) == 0:
        start(run, left)
        os._exit(0)
    ended = os.waitstatus_to_exitcode(os.waitpid(child, 0)[1])
    state = closed(run)
    found = check_run(run)
    measured = parse_entry((run / "spend.json").read_bytes()).measured
    print(json.dumps([ended, state, found.status, found.after.ending, len(measured) > 0]))
    if ended == 0:
        break
"""


def test_a_launcher_that_is_killed_leaves_a_run_that_can_be_closed(tmp_path: Path) -> None:
    """End the launcher before each file, folder and process that it makes, and close the run."""
    one = launch(tmp_path / "place").opened()
    command = [sys.executable, "-c", LAUNCHER, *one.files()]
    found = subprocess.run(command, capture_output=True, text=True, check=True)
    [*killed, last] = [json.loads(line) for line in found.stdout.splitlines()]
    assert last == [0, "closed before", "sound", "exited", True]
    assert {(ended, status) for ended, _, status, *_ in killed} == {(-signal.SIGKILL, "sound")}
    assert [found for found, _ in groupby((state, *more) for _, state, _, *more in killed)] == [
        ("failed", "not_started", False),  # before the working folder was made
        ("incomplete", "unobserved", False),
        ("complete", "exited", False),  # the end was stored, but not what the run used
        ("complete", "exited", True),
    ]


#: Says that it has begun, and ends when somebody writes into its pipe.
WAITING = """#!/bin/sh
echo $$ > number.new
mv number.new number
until [ -p pipe ]; do sleep 0.01; done
read -r word < pipe
echo "$word" > sum.txt
"""


#: The command in a process that an interrupt reaches, also when the tests were started where it is ignored.
INTERRUPTIBLE = """
import signal, sys
from probantia.run_command import main
signal.signal(signal.SIGINT, signal.default_int_handler)
sys.exit(main())
"""


def _until(happened: Callable[[], bool]) -> None:
    """Wait for something that another process does."""
    while not happened():
        time.sleep(0.01)


def _begun(one: Launch) -> tuple[subprocess.Popen[bytes], int]:
    """Start the launcher in a process of its own; return it and the number of the program."""
    (one.place / "tools" / "add").write_text(WAITING, encoding="utf-8")
    one.opened()
    launcher = subprocess.Popen([sys.executable, "-c", INTERRUPTIBLE, "start", *one.files()])
    files = one.run / "output" / "files"
    _until(lambda: files.exists() or launcher.poll() is not None)
    os.mkfifo(files / "pipe")
    _until((files / "number").exists)
    return launcher, int((files / "number").read_text(encoding="utf-8"))


def test_a_program_that_outlives_its_launcher_keeps_the_run(tmp_path: Path) -> None:
    """Refuse to close the run until the program and its harness have ended."""
    one = launch(tmp_path / "place")
    launcher, _ = _begun(one)
    launcher.kill()
    launcher.wait()
    _refused("still_running", lambda: _close(one))
    (one.run / "output" / "files" / "pipe").write_text("41\n", encoding="utf-8")
    held = os.open(one.run, os.O_RDONLY)
    fcntl.flock(held, fcntl.LOCK_EX)  # waits until neither the harness nor the program has the run
    os.close(held)
    manifest = _close(one)
    assert (manifest.state, _ended(one)) == ("incomplete", ("unobserved", None))
    assert (one.run / "output" / "files" / "sum.txt").read_text(encoding="utf-8") == "41\n"


def test_an_interrupted_launcher_ends_the_program(tmp_path: Path) -> None:
    """End the harness and its group, and leave a run that can be closed."""
    one = launch(tmp_path / "place")
    launcher, number = _begun(one)
    program = os.pidfd_open(number)
    launcher.send_signal(signal.SIGINT)
    assert launcher.wait() != 0
    select.select([program], [], [])  # returns when the program has ended
    os.close(program)
    assert _close(one).state == "incomplete"
    assert not (one.run / "output" / "files" / "sum.txt").exists()


#: Starts the run in a process that may not make another one.
ALONE = """
import json, resource, sys
from pathlib import Path
from probantia.run_command import main
resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
sys.exit(main(["start", *sys.argv[1:]]))
"""


def test_a_harness_without_a_process_starts_nothing(tmp_path: Path) -> None:
    """Refuse when the system gives no process, and leave a run that can be closed."""
    one = launch(tmp_path / "place").opened()
    command = [sys.executable, "-c", ALONE, *one.files()]
    found = subprocess.run(command, capture_output=True, check=False)
    assert found.returncode == 3, found.stderr
    assert json.loads(found.stdout) == {"status": "unavailable", "code": "unavailable"}
    assert _close(one).state == "incomplete"


def test_a_run_is_repeated_after_its_order(tmp_path: Path) -> None:
    """Start the same program once more, in a folder of its own and under a name of its own."""
    one = launch(tmp_path / "place").opened()
    first = _start(one)
    before = parse_before((one.run / "before.json").read_bytes())
    place = tmp_path / "replay"
    again = repeat_ordered_run(place, one.order, before, REQUEST)
    assert (first.state, again.state) == ("complete", "complete")
    assert check_run(place, record_sha256(again)).status == "sound"
    repeated = parse_before((place / "before.json").read_bytes())
    assert repeated.reads == before.reads
    assert repeated.plan == replace(before.plan, attempt_id="add-1.replay")
    entry = parse_entry((place / "spend.json").read_bytes())
    assert (entry.attempt_id, entry.request_sha256) == ("add-1.replay", REQUEST)
    results = [folder / "output/files/sum.txt" for folder in (one.run, place)]
    assert results[0].read_bytes() == results[1].read_bytes()
    _refused("already_recorded", lambda: repeat_ordered_run(place, one.order, before, REQUEST))


def test_a_run_is_repeated_only_on_the_same_inputs(tmp_path: Path) -> None:
    """Refuse another order before anything is made, and a changed folder before the start."""
    one = launch(tmp_path / "place").opened()
    before = parse_before((one.run / "before.json").read_bytes())
    place = tmp_path / "replay"
    other = parse_order(json.dumps({**one.document, "attempt_id": "add-2"}).encode())
    _refused("order_disagrees", lambda: repeat_ordered_run(place, other, before, REQUEST))
    assert not place.exists()
    (tmp_path / "place" / "data" / "numbers").write_text("1\n", encoding="utf-8")
    _refused("reads_disagree", lambda: repeat_ordered_run(place, one.order, before, REQUEST))
    assert sorted(path.name for path in place.iterdir()) == OPENED
