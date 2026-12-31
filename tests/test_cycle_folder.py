# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of a cycle in a folder
"""Record whole cycles event by event, and find what somebody changed in the folder afterwards."""

from __future__ import annotations

import copy
import fcntl
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir

from cycle_documents import REPORTED, START, WHOLE, changed, encode, events, text, until
from probantia.command import main
from probantia.cycle import cycle_state
from probantia.cycle_folder import (
    CycleFolderError,
    Recorded,
    open_cycle,
    read_cycle,
    record_event,
)
from probantia.event_json import MAX_HISTORY_BYTES, event_value, history_sha256
from probantia.events import Event, EventError
from probantia.state import CycleState, Refusal
from probantia.steps import ACTS
from probantia.synthetic import synthetic_event

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run.
PROFILE = settings(database=None, deadline=None, max_examples=30)
CYCLE = "example-cycle"
MOVES = [(act.name, outcome.name) for act in ACTS.values() for outcome in act.outcomes]
#: A recorder that is ended by the system when it gives a file its name for the asked time.
KILLED = """
import os, sys
left = int(sys.argv.pop(1))
def watch(event, arguments):
    global left
    if event == "os.link":
        left -= 1
        if left == 0:
            os._exit(9)
sys.addaudithook(watch)
from probantia.command import run
sys.exit(run())
"""


def draft(document: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of an event without what only the recorder knows."""
    return {
        name: copy.deepcopy(value)
        for name, value in document.items()
        if name not in ("cycle", "sequence", "recorded_utc")
    }


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """Return the folder of a new cycle."""
    made = tmp_path / "cycle"
    open_cycle(made, CYCLE)
    return made


def handed(folder: Path, document: Any, now: str) -> Recorded | Refusal:
    """Write an event beside the cycle and record it at a time."""
    path = folder.with_name("event.json")
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    return record_event(folder, path, now)


def filled(folder: Path, documents: list[dict[str, Any]]) -> None:
    """Record events that must all be allowed."""
    for document in documents:
        assert isinstance(handed(folder, draft(document), document["recorded_utc"]), Recorded)


def held(folder: Path) -> dict[str, bytes]:
    """Return the content of every file of a cycle."""
    return {
        str(one.relative_to(folder)): one.read_bytes() for one in folder.rglob("*") if one.is_file()
    }


def run(*arguments: object) -> tuple[int, dict[str, Any]]:
    """Run the command and return its exit code and its report."""
    stream = io.StringIO()
    code = main(["cycle", *map(str, arguments)], output=stream)
    return code, json.loads(stream.getvalue())


def test_a_whole_cycle_is_recorded_event_by_event(folder: Path) -> None:
    """Keep the history that somebody wrote by hand, and answer after each event as for a file."""
    whole = events(list(WHOLE))
    for at, document in enumerate(WHOLE, 1):
        answer = handed(folder, draft(document), document["recorded_utc"])
        assert isinstance(answer, Recorded)
        assert answer.event == whole[at - 1]
        assert answer.state == cycle_state(whole[:at], document["recorded_utc"])
    stored = read_cycle(folder)
    assert (stored.cycle, stored.events, stored.records) == (CYCLE, whole, frozenset())
    names = [f"events/{at:08}.json" for at in range(1, len(WHOLE) + 1)]
    assert sorted(held(folder)) == ["cycle.json", *names]


def test_a_file_stands_for_its_digest_and_is_kept(folder: Path) -> None:
    """Compute each digest from the named file, wherever the event has one, and keep the bytes."""
    beside = folder.parent / "papers"
    beside.mkdir()
    (beside / "idea.md").write_text("The mode is damped.")
    (beside / "frame.md").write_text("Drive it ten times.")
    idea, frame = (
        hashlib.sha256((beside / name).read_bytes()).hexdigest() for name in ("idea.md", "frame.md")
    )
    first, second = map(draft, WHOLE[:2])
    first["records"][0]["sha256"] = {"$file": "papers/idea.md"}
    second["records"][0]["sha256"] = second["frame_sha256"] = {"$file": "papers/frame.md"}
    for document, sha256 in ((first, idea), (second, frame)):
        answer = handed(folder, document, text(START))
        assert isinstance(answer, Recorded)
        assert [one.sha256 for one in answer.event.records] == [sha256]
    assert read_cycle(folder).events[1].frame_sha256 == frame
    assert read_cycle(folder).records == {idea, frame}
    assert (folder / "records" / frame).read_text() == "Drive it ten times."


def test_a_refused_event_leaves_nothing(folder: Path) -> None:
    """Give every reason of the table, and keep neither the event nor its file."""
    folder.with_name("frame.md").write_text("Drive it ten times.")
    before = held(folder)
    document = draft(WHOLE[1])
    document["records"][0]["sha256"] = document["frame_sha256"] = {"$file": "frame.md"}
    answer = handed(folder, document, text(START))
    assert isinstance(answer, Refusal)
    assert (answer.sequence, answer.act, answer.reasons) == (1, "draft_frame", ("record_missing",))
    assert held(folder) == before


def test_the_recorder_alone_states_place_and_time(folder: Path) -> None:
    """Refuse an event that states its cycle, its number or its time, and a clock that runs back."""
    for name, value in (("cycle", CYCLE), ("sequence", 1), ("recorded_utc", text(START))):
        with pytest.raises(EventError) as refused:
            handed(folder, {**draft(WHOLE[0]), name: value}, text(START))
        assert (refused.value.code, "recorder" in refused.value.detail) == (
            "unexpected_field",
            True,
        )
    filled(folder, list(WHOLE[:1]))
    earlier = text(datetime.fromisoformat(WHOLE[0]["recorded_utc"]) - timedelta(seconds=1))
    answer = handed(folder, draft(WHOLE[1]), earlier)
    assert isinstance(answer, Refusal)
    assert answer.reasons == ("time_runs_back",)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"{", "not_json"),
        (b"[]", "wrong_type"),
        (b"{}", "wrong_schema"),
        (encode(changed(draft(WHOLE[0]), ("act",), "wish")), "invalid_value"),
        (encode(changed(draft(WHOLE[0]), ("more",), 1)), "unexpected_field"),
    ],
)
def test_what_is_no_event_is_refused(folder: Path, data: bytes, code: str) -> None:
    """Name the fault of an event that has not the strict form, and record nothing."""
    path = folder.with_name("event.json")
    path.write_bytes(data)
    with pytest.raises(EventError) as refused:
        record_event(folder, path, text(START))
    assert refused.value.code == ("missing_field" if data == b"{}" else code)
    assert read_cycle(folder).events == ()


@pytest.mark.parametrize(
    ("reference", "code"),
    [
        ({"$file": "idea.md", "sha256": "0" * 64}, "invalid_reference"),
        ({"$file": 1}, "invalid_reference"),
        ({"$file": "../idea.md"}, "path_outside"),
        ({"$file": "/etc/hostname"}, "path_outside"),
        ({"$file": "./idea.md"}, "path_outside"),
        ({"$file": "a\0b"}, "path_outside"),
        ({"$file": "absent.md"}, "file_unavailable"),
        ({"$file": "link.md"}, "not_regular_file"),
        ({"$file": "beside/idea.md"}, "not_regular_file"),
        ({"$file": "idea.md/more"}, "not_regular_file"),
        ({"$file": "."}, "path_outside"),
        ({"$file": ""}, "path_outside"),
        ({"$file": "long.md"}, "file_too_large"),
    ],
)
def test_a_reference_names_one_file_below_the_event(
    folder: Path, reference: dict[str, Any], code: str
) -> None:
    """Refuse a reference of another form, a path that leads out and a file that cannot be kept."""
    folder.with_name("idea.md").write_text("The mode is damped.")
    folder.with_name("link.md").symlink_to("idea.md")
    folder.with_name("beside").symlink_to(".")
    with folder.with_name("long.md").open("wb") as file:
        file.truncate(MAX_HISTORY_BYTES + 1)
    before = held(folder)
    document = changed(draft(WHOLE[0]), ("records", 0, "sha256"), reference)
    with pytest.raises(CycleFolderError) as refused:
        handed(folder, document, text(START))
    assert refused.value.code == code
    assert str(refused.value) == f"{code}: {refused.value.detail}"
    assert held(folder) == before


def test_a_file_in_a_folder_below_the_event_is_kept(folder: Path) -> None:
    """Follow a path through folders, and keep the bytes under their digest."""
    deep = folder.with_name("plans") / "first"
    deep.mkdir(parents=True)
    (deep / "idea.md").write_bytes(b"The mode is damped.")
    reference = {"$file": "plans/first/idea.md"}
    document = changed(draft(WHOLE[0]), ("records", 0, "sha256"), reference)
    assert isinstance(handed(folder, document, text(START)), Recorded)
    [name] = read_cycle(folder).records
    assert (folder / "records" / name).read_bytes() == b"The mode is damped."


def _gap(folder: Path) -> None:
    (folder / "events/00000002.json").unlink()


def _stranger(folder: Path) -> None:
    (folder / "events/notes.txt").write_text("Look here first.")


def _strange_record(folder: Path) -> None:
    (folder / "records/idea.md").write_text("The mode is damped.")


def _other_layout(folder: Path) -> None:
    path = folder / "events/00000001.json"
    path.write_text(json.dumps(json.loads(path.read_bytes()), indent=2))


def _no_event(folder: Path) -> None:
    (folder / "events/00000001.json").write_bytes(b"{}")


def _another_place(folder: Path) -> None:
    path = folder / "events/00000003.json"
    path.write_bytes(path.read_bytes().replace(b'"sequence":3', b'"sequence":4'))


def _another_cycle(folder: Path) -> None:
    path = folder / "events/00000003.json"
    path.write_bytes(path.read_bytes().replace(b'"example-cycle"', b'"another-cycle"'))


def _other_bytes(folder: Path) -> None:
    (folder / "records" / ("0" * 64)).write_text("something else")


def _link(folder: Path) -> None:
    path = folder / "events/00000003.json"
    path.rename(folder.with_name("moved.json"))
    path.symlink_to("../../moved.json")


def _no_name(folder: Path) -> None:
    (folder / "cycle.json").write_bytes(b"{}")


def _broken_name(folder: Path) -> None:
    (folder / "cycle.json").write_bytes(b"{")


def _other_schema(folder: Path) -> None:
    path = folder / "cycle.json"
    path.write_bytes(path.read_bytes().replace(b"cycle_folder.v1", b"cycle_folder.v2"))


def _more_to_the_name(folder: Path) -> None:
    (folder / "cycle.json").write_bytes(
        (folder / "cycle.json").read_bytes().replace(b"{", b'{"a":1,', 1)
    )


def _no_folder(folder: Path) -> None:
    (folder / "records").rmdir()


def _name_gone(folder: Path) -> None:
    (folder / "cycle.json").unlink()


@pytest.mark.parametrize(
    ("damage", "code"),
    [
        (_gap, "event_missing"),
        (_stranger, "unexpected_entry"),
        (_strange_record, "unexpected_entry"),
        (_other_layout, "altered"),
        (_no_event, "altered"),
        (_another_place, "altered"),
        (_another_cycle, "altered"),
        (_other_bytes, "altered"),
        (_link, "not_regular_file"),
        (_no_name, "not_a_cycle"),
        (_broken_name, "not_a_cycle"),
        (_other_schema, "not_a_cycle"),
        (_more_to_the_name, "not_a_cycle"),
        (_no_folder, "not_a_cycle"),
        (_name_gone, "not_a_cycle"),
    ],
)
def test_a_changed_folder_is_no_history(
    folder: Path, damage: Callable[[Path], None], code: str
) -> None:
    """Name what is wrong with the folder, and add nothing to it."""
    filled(folder, list(WHOLE[:3]))
    damage(folder)
    before = held(folder)
    with pytest.raises(CycleFolderError) as refused:
        read_cycle(folder)
    assert refused.value.code == code
    with pytest.raises(CycleFolderError) as refused:
        handed(folder, draft(WHOLE[3]), WHOLE[3]["recorded_utc"])
    assert refused.value.code == code
    assert held(folder) == before


def test_an_event_that_was_taken_from_the_end_shows_in_the_digest(folder: Path) -> None:
    """Find no fault in the shorter history, and tell it from the longer one by its digest."""
    filled(folder, list(WHOLE[:3]))
    code, whole = run("state", folder, text(START + timedelta(days=2)))
    (folder / "events/00000003.json").unlink()
    shorter = run("state", folder, text(START + timedelta(days=2)))[1]
    assert (code, whole["status"], shorter["status"]) == (0, "legal", "legal")
    assert whole["state"]["history_sha256"] == history_sha256(events(list(WHOLE[:3])))
    assert whole["state"]["history_sha256"] != shorter["state"]["history_sha256"]


def test_a_cycle_gets_a_new_folder_and_a_plain_name(tmp_path: Path) -> None:
    """Replace nothing, make no path above, and refuse a name that is no opaque one."""
    for name in ("", "Damping", "a cycle", "a" * 65):
        with pytest.raises(EventError) as refused:
            open_cycle(tmp_path / "cycle", name)
        assert refused.value.code == "invalid_value"
    assert list(tmp_path.iterdir()) == []
    open_cycle(tmp_path / "cycle", "a" * 64)
    for path, code in (("cycle", "already_there"), ("absent/cycle", "unavailable")):
        with pytest.raises(CycleFolderError) as stopped:
            open_cycle(tmp_path / path, CYCLE)
        assert stopped.value.code == code


def test_only_one_recorder_adds_at_a_time(folder: Path) -> None:
    """Refuse a second recorder as long as the first one holds the cycle, and read all the same."""
    descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        with pytest.raises(CycleFolderError) as refused:
            handed(folder, draft(WHOLE[0]), text(START))
        assert refused.value.code == "still_recording"
        assert read_cycle(folder).events == ()
    finally:
        os.close(descriptor)
    assert isinstance(handed(folder, draft(WHOLE[0]), text(START)), Recorded)
    with pytest.raises(CycleFolderError) as refused:
        record_event(folder.with_name("absent"), folder.with_name("event.json"), text(START))
    assert refused.value.code == "not_a_cycle"


def _process(*arguments: object, program: str) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, "-c", program, *map(str, arguments)],
        env={**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def test_many_recorders_of_one_event_record_it_once(folder: Path) -> None:
    """Start eight processes with the same first event, of which one adds it."""
    path = folder.with_name("event.json")
    path.write_text(json.dumps(draft(WHOLE[0])))
    program = "import sys; from probantia.command import run; sys.exit(run())"
    started = [_process("cycle", "record", folder, path, program=program) for _ in range(8)]
    ended = [(one.communicate(timeout=600), one.returncode) for one in started]
    assert [errors for (_, errors), _ in ended] == [""] * 8
    said = [json.loads(output) for (output, _), _ in ended]
    assert [one["status"] for one in said].count("recorded") == 1
    for one, (_, code) in zip(said, ended, strict=True):
        if one["status"] == "refused":
            assert (code, one["refusal"]["reasons"][0]) == (5, "already_recorded")
        elif one["status"] == "unavailable":
            assert (code, one["code"]) == (3, "still_recording")
        else:
            assert (code, one["status"]) == (0, "recorded")
    assert len(read_cycle(folder).events) == 1


@pytest.mark.parametrize(("link", "kept"), [(1, 0), (2, 1)])
def test_a_recorder_that_is_ended_leaves_no_half_event(folder: Path, link: int, kept: int) -> None:
    """Leave at most the file of a record that no event cites, and go on afterwards."""
    folder.with_name("idea.md").write_text("The mode is damped.")
    path = folder.with_name("event.json")
    document = changed(draft(WHOLE[0]), ("records", 0, "sha256"), {"$file": "idea.md"})
    path.write_text(json.dumps(document))
    ended = _process(link, "cycle", "record", folder, path, program=KILLED)
    assert (ended.communicate(timeout=600), ended.returncode) == (("", ""), 9)
    stored = read_cycle(folder)
    assert (stored.events, len(stored.records)) == ((), kept)
    assert isinstance(record_event(folder, path, text(START)), Recorded)
    assert len(read_cycle(folder).records) == 1


def test_a_folder_that_takes_no_file_is_unavailable(folder: Path) -> None:
    """Say that an allowed event could not be stored."""
    (folder / "events").chmod(0o500)
    try:
        with pytest.raises(CycleFolderError) as refused:
            handed(folder, draft(WHOLE[0]), text(START))
    finally:
        (folder / "events").chmod(0o700)
    assert refused.value.code == "unavailable"
    assert read_cycle(folder).events == ()


def test_the_command_records_with_its_own_clock(tmp_path: Path) -> None:
    """Open, record and ask from the command line, and tell each end by its exit code."""
    folder, path = tmp_path / "cycle", tmp_path / "event.json"
    assert run("open", folder, CYCLE) == (0, {"status": "opened", "cycle": CYCLE})
    code, report = run("open", folder, CYCLE)
    assert (code, report["status"], report["code"]) == (2, "unreadable", "already_there")
    code, report = run("open", tmp_path / "other", "An Example")
    assert (code, report["status"], report["code"]) == (2, "unreadable", "invalid_value")
    path.write_text(json.dumps(draft(WHOLE[0])))
    before = datetime.now(UTC).replace(microsecond=0)
    code, report = run("record", folder, path)
    after = datetime.now(UTC)
    assert (code, report["status"]) == (0, "recorded")
    assert before <= datetime.fromisoformat(report["event"]["recorded_utc"]) <= after
    [event] = read_cycle(folder).events
    assert report["event"] == event_value(event)
    assert report["state"]["current_step"] == 2
    code, report = run("record", folder, path)
    assert (code, report["status"]) == (5, "refused")
    assert report["refusal"]["reasons"] == ["already_recorded", "record_used_before"]
    path.unlink()
    code, report = run("record", folder, path)
    assert (code, report["status"], report["code"]) == (3, "unavailable", "file_unavailable")
    now = text(datetime.now(UTC) + timedelta(hours=1))
    code, report = run("state", folder, now)
    assert (code, report["state"]["history_sha256"]) == (0, history_sha256([event]))
    (folder / "events/notes.txt").write_text("Look here first.")
    code, report = run("state", folder, now)
    assert (code, report["status"], report["code"]) == (2, "unreadable", "unexpected_entry")
    for wrong in (["open", folder], ["record", folder], ["record", folder, path, "now"]):
        assert run(*wrong)[0] == 4


def test_a_link_to_a_cycle_is_no_file_of_events(folder: Path) -> None:
    """Take a folder for a cycle and refuse a link to one, as for every file."""
    link = folder.with_name("link")
    link.symlink_to(folder)
    code, report = run("state", link, text(START))
    assert (code, report["code"]) == (2, "not_regular_file")


@PROFILE
@given(st.lists(st.sampled_from(MOVES), max_size=12), st.integers(0, len(REPORTED)))
def test_the_folder_takes_what_the_table_allows(moves: list[tuple[Any, Any]], legal: int) -> None:
    """Hand over drawn acts after a part of a legal cycle, and keep the events that may follow."""
    with tempfile.TemporaryDirectory() as home:
        folder = Path(home) / "cycle"
        open_cycle(folder, "synthetic-cycle")
        history: tuple[Event, ...] = ()
        for at, (act, outcome) in enumerate([*REPORTED[:legal], *moves]):
            now = START + timedelta(hours=at)
            event = synthetic_event(history, act, outcome, now)
            expected = cycle_state((*history, event), text(now))
            document = json.loads(json.dumps(event_value(event)))
            answer = handed(folder, draft(document), text(now))
            if isinstance(expected, CycleState):
                assert isinstance(answer, Recorded)
                assert (answer.event, answer.state) == (event, expected)
                history = (*history, event)
            else:
                assert answer == expected
        assert read_cycle(folder).events == history


def test_the_example_has_more_than_one_step() -> None:
    """Hold the whole cycle of the tests to its length, so that no case passes on nothing."""
    assert len(until("publish")) == len(WHOLE) > 20
