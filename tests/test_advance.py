# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the steps that need nobody
"""Let the loop lead a small real experiment from the owner's word to its report."""

from __future__ import annotations

import io
import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from cycle_documents import digest
from probantia.act_programs import (
    ProgramError,
    distribution_sha256,
    find_program,
    installed_programs,
)
from probantia.advance import Advance, advance
from probantia.command import main
from probantia.cycle_folder import CycleFolderError, Recorded, add_event, read_cycle
from probantia.roster import parse_roster
from probantia.steps import PROGRAM_ACTS
from unattended_cycles import OFFERED, PARTIES, RELEASE, Laboratory, install_programs

NOW = "2026-03-02T09:00:00Z"
NEXT_FRAME = "the next frame"
AFTER_RUN = ("start_run", "finish_run", "open_outcomes")
AFTER_VERDICT = (
    "check_custody",
    "replay_run",
    "compare_replay",
    "decide_admission",
    "assemble_report",
    "decide_report",
)


def now() -> str:
    """Return the time of the clock, which the launcher reads as well."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def laboratory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Laboratory:
    """Return a cycle whose run the owner has allowed."""
    made = Laboratory(tmp_path, monkeypatch)
    made.allow_run(now())
    return made


def go_on(laboratory: Laboratory, roster: Any = None) -> Advance:
    """Let the loop take what it can."""
    who = parse_roster(json.dumps(roster or laboratory.roster()).encode())
    return advance(laboratory.folder, who, now)


def draft_next(laboratory: Laboratory) -> None:
    """Record that the author has drafted another frame, which changes nothing about the run."""
    draft = laboratory.said("draft_frame")
    draft["frame_sha256"] = digest(NEXT_FRAME)
    draft["records"] = [{"kind": "frame", "sha256": digest(NEXT_FRAME)}]
    assert isinstance(add_event(laboratory.folder, draft, {}, now()), Recorded)


def acts(done: Advance) -> tuple[str, ...]:
    """Return the acts that the loop took."""
    return tuple(one.act for one in done.taken)


def waits(done: Advance) -> list[str]:
    """Return the acts for which the cycle waits."""
    return [one.act for one in done.state.next_acts if one.awaited]


def test_once_a_run_may_start_only_the_verdict_needs_somebody(laboratory: Laboratory) -> None:
    """Start the program, open its outcome, wait for the domain, and go on to the report by itself."""
    first = go_on(laboratory)
    assert (acts(first), first.stopped, waits(first)) == (AFTER_RUN, None, ["give_verdict"])
    assert [one.program for one in first.taken] == [None, None, "take"]
    laboratory.give("give_verdict", now())
    second = go_on(laboratory)
    assert (acts(second), second.stopped) == (AFTER_VERDICT, None)
    assert {one.effect for one in (*first.taken, *second.taken)} == {"taken"}
    assert second.state.completed_steps[-3:] == (11, 12, 14)
    assert second.state.ceiling is not None
    stored = read_cycle(laboratory.folder)
    [run] = (laboratory.folder / "runs").iterdir()
    assert (run / "output/files/sum.txt").read_text() == "42\n"
    cited = {one.sha256 for event in stored.events[10:] for one in event.records}
    assert {digest("give_verdict: domain_verdict")} == cited - stored.records
    third = go_on(laboratory)
    assert (third.taken, third.stopped, third.state.history_sha256) == (
        (),
        None,
        second.state.history_sha256,
    )


def test_the_loop_begins_a_cycle_and_waits_for_the_reviewers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Propose and draft in an empty folder, and name the new frame in its event."""
    made = Laboratory(tmp_path, monkeypatch)
    done = go_on(made)
    assert (acts(done), done.stopped) == (("propose_hypothesis", "draft_frame"), None)
    assert waits(done) == ["domain_review", "second_vendor_review"]
    first, second = read_cycle(made.folder).events
    assert first.frame_sha256 is None
    assert second.frame_sha256 == second.records[0].sha256 == done.state.frame_sha256


def test_without_a_challenge_a_peer_confirms_each_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Stop at the confirmation of the custody check, which no roster can give."""
    made = Laboratory(tmp_path, monkeypatch)
    made.allow_run(now(), vouched=False)
    assert go_on(made).stopped is None
    made.give("give_verdict", now())
    done = go_on(made)
    assert (acts(done), done.stopped) == (("check_custody",), None)
    assert waits(done) == ["confirm_custody"]


@pytest.mark.parametrize("act", PROGRAM_ACTS)
def test_only_the_program_of_the_freeze_decides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, act: str
) -> None:
    """Take every act up to the one for which the freeze names another release, and stop there."""
    made = Laboratory(tmp_path, monkeypatch)
    made.allow_run(now(), other=act)
    assert acts(go_on(made)) == AFTER_RUN
    made.give("give_verdict", now())
    done = go_on(made)
    assert done.stopped is not None
    assert (acts(done), done.stopped.act, done.stopped.code) == (
        AFTER_VERDICT[: AFTER_VERDICT.index(act)],
        act,
        "another_program",
    )


def test_a_request_that_was_put_off_is_made_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ask the domain once more without anybody, and name in the event what it repairs."""
    made = Laboratory(tmp_path, monkeypatch)
    made.lead("decide_request", now())
    later = add_event(made.folder, made.said("decide_request") | {"outcome": "deferred"}, {}, now())
    assert isinstance(later, Recorded)
    done = go_on(made)
    assert (acts(done), done.stopped, waits(done)) == (
        ("request_execution",),
        None,
        ["decide_request"],
    )
    assert read_cycle(made.folder).events[-1].repairs == (later.event.sequence,)


def test_a_frame_that_was_sent_back_waits_for_its_author(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Let nobody repeat by itself what a reviewer refused for good."""
    made = Laboratory(tmp_path, monkeypatch)
    drafted = go_on(made).state.frame_sha256
    for act in ("domain_review", "second_vendor_review"):
        refusal = {"outcome": "changes_requested", "frame_sha256": drafted}
        assert isinstance(add_event(made.folder, made.said(act) | refusal, {}, now()), Recorded)
    done = go_on(made)
    assert (done.taken, done.stopped, waits(done)) == ((), None, [])
    assert "draft_frame" in [one.act for one in done.state.next_acts]


def test_a_refusal_that_an_act_does_not_repair_stays_open(laboratory: Laboratory) -> None:
    """Start the allowed run while the next frame lies with its author, and close it all the same."""
    draft_next(laboratory)
    review = laboratory.said("domain_review")
    review |= {"outcome": "changes_requested", "frame_sha256": digest(NEXT_FRAME)}
    review["records"] = [{"kind": "frame_verdict", "sha256": digest("changes, please")}]
    assert isinstance(add_event(laboratory.folder, review, {}, now()), Recorded)
    done = go_on(laboratory)
    assert (acts(done), done.stopped) == (AFTER_RUN, None)
    assert [one.act for one in done.state.refusals] == ["domain_review"]
    assert {event.repairs for event in read_cycle(laboratory.folder).events[-3:]} == {()}


def test_a_frame_is_named_by_its_own_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Refuse the record that nobody asked for, and find no fault with the frame."""
    made = Laboratory(tmp_path, monkeypatch)
    chosen = {"propose_hypothesis": "take", "draft_frame": "two-records"}
    done = go_on(made, made.roster(chosen))
    assert acts(done) == ("propose_hypothesis",)
    assert done.stopped is not None
    assert (done.stopped.code, done.stopped.detail) == ("refused_by_the_table", "wrong_records")


def test_a_program_that_was_changed_decides_nothing(laboratory: Laboratory) -> None:
    """Notice a changed file, a missing one, and an installer that wrote no digest."""
    go_on(laboratory)
    laboratory.give("give_verdict", now())
    source = laboratory.module.read_bytes()
    for data in (source + b"\n", None):
        if data is None:
            laboratory.module.unlink()
        else:
            laboratory.module.write_bytes(data)
        done = go_on(laboratory)
        assert done.stopped is not None
        assert (done.taken, done.stopped.code) == ((), "program_altered")
        with pytest.raises(ProgramError):
            distribution_sha256(find_program("take"))
    laboratory.module.write_bytes(source)
    assert distribution_sha256(find_program("take")) == RELEASE
    assert acts(go_on(laboratory)) == AFTER_VERDICT


def test_a_package_without_an_archive_has_no_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Return nothing for a package whose installer wrote no origin, or one of a folder."""
    install_programs(monkeypatch, tmp_path / "plain", release=None)
    program = find_program("take")
    assert distribution_sha256(program) is None
    metadata = tmp_path / "plain/plain_programs-1.0.dist-info"
    for origin in (
        {"url": "file:///a", "dir_info": {}},
        {"archive_info": {"hashes": {"sha256": 1}}},
    ):
        (metadata / "direct_url.json").write_text(json.dumps(origin))
        assert distribution_sha256(program) is None


def test_programs_are_found_by_their_one_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """List what is installed, and never guess which of two is meant."""
    install_programs(monkeypatch, tmp_path / "one")
    listed = [one for one in installed_programs() if one.package == "plain-programs"]
    assert [one.name for one in listed] == sorted(name.replace("_", "-") for name in OFFERED)
    install_programs(monkeypatch, tmp_path / "two", package="other-programs", offered=("take",))
    for name, code in (("take", "ambiguous_program"), ("nobody", "unknown_program")):
        with pytest.raises(ProgramError) as refused:
            find_program(name)
        assert refused.value.code == code
        assert str(refused.value) == f"{code}: {refused.value.detail}"


@pytest.mark.parametrize(
    ("program", "code"),
    [
        ("lose", "no_answer"),
        ("die", "no_answer"),
        ("absent", "no_answer"),
        ("long", "no_answer"),
        ("forge", "no_answer"),
        ("forge-a-word", "no_answer"),
        ("forge-a-triple", "no_answer"),
        ("number", "no_answer"),
        ("other-word", "invalid_value"),
        ("other-kind", "invalid_value"),
        ("more-terms", "terms_do_not_apply"),
        ("no-file", "file_unavailable"),
        ("outside", "path_outside"),
        ("no-record", "refused_by_the_table"),
        ("nobody", "unknown_program"),
    ],
)
def test_an_answer_that_is_none_leaves_no_event(
    laboratory: Laboratory, program: str, code: str
) -> None:
    """Stop with a code and keep the history as it was."""
    go_on(laboratory)
    laboratory.give("give_verdict", now())
    before = read_cycle(laboratory.folder)
    done = go_on(laboratory, laboratory.roster({"check_custody": program}))
    assert done.stopped is not None
    assert (done.taken, done.stopped.act, done.stopped.code) == ((), "check_custody", code)
    assert read_cycle(laboratory.folder) == before
    assert acts(go_on(laboratory)) == AFTER_VERDICT
    attempts = {one.name for one in (laboratory.folder / "work").iterdir()}
    assert (f"{len(before.events) + 1:08}-2" in attempts) == (program != "nobody")


def test_a_program_that_never_ends_is_ended(laboratory: Laboratory) -> None:
    """End it after its time, with everything that it has started."""
    go_on(laboratory)
    laboratory.give("give_verdict", now())
    roster = laboratory.roster({"check_custody": "stay"})
    roster["programs"][0]["seconds"] = 5
    done = go_on(laboratory, roster)
    assert done.stopped is not None and done.stopped.code == "no_answer"
    [left] = (laboratory.folder / "work").glob("*/output/process")
    with pytest.raises(ProcessLookupError):
        os.kill(int(left.read_text()), 0)


def test_the_loop_stops_at_an_act_that_failed(laboratory: Laboratory) -> None:
    """Record that the replay did not reproduce the run, and ask nobody for more."""
    go_on(laboratory)
    laboratory.give("give_verdict", now())
    chosen = dict.fromkeys(PARTIES, "take") | {"compare_replay": "refuse"}
    done = go_on(laboratory, laboratory.roster(chosen))
    assert acts(done) == ("check_custody", "replay_run", "compare_replay")
    assert (done.taken[-1].outcome, done.taken[-1].effect) == ("not_reproduced", "failed")
    assert done.stopped is not None
    assert (done.stopped.act, done.stopped.code) == ("compare_replay", "not_taken")
    assert [one.state for one in done.state.failures] == ["replay_not_reproduced"]


def test_a_run_that_fails_is_recorded_with_its_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Close a run whose program ends with an error, and start no second one."""
    made = Laboratory(tmp_path, monkeypatch, command=["/usr/bin/false"])
    made.allow_run(now())
    done = go_on(made)
    assert [(one.act, one.outcome) for one in done.taken] == [
        ("start_run", "recorded"),
        ("finish_run", "failed"),
    ]
    assert done.stopped is not None and done.stopped.code == "not_taken"
    assert waits(done) == []
    assert "request_execution" in [one.act for one in done.state.next_acts]


def test_a_machine_that_does_not_suffice_starts_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Name what is lacking, record no start, and try a new folder the next time."""
    need = {"processors": 2**40, "memory_bytes": 0, "free_bytes": 0, "root_filesystem": True}
    made = Laboratory(tmp_path, monkeypatch, need=need)
    made.allow_run(now())
    for attempt in (1, 2):
        done = go_on(made)
        assert done.stopped is not None
        assert (done.taken, done.stopped.code) == ((), "not_admitted")
        assert "processors" in done.stopped.detail
        assert len(list((made.folder / "runs").iterdir())) == attempt


def _without_order(made: Laboratory) -> None:
    made.order.unlink()


def _broken_order(made: Laboratory) -> None:
    made.order.write_text("{}")


def _no_harness(made: Laboratory) -> None:
    made.order.write_text(json.dumps({**made.launch.document, "harness": "nobody"}))


def _taken_name(made: Laboratory) -> None:
    (made.folder / "runs").write_text("no folder")


@pytest.mark.parametrize(
    ("damage", "code"),
    [
        (_without_order, "file_unavailable"),
        (_broken_order, "missing_field"),
        (_no_harness, "unknown_harness"),
        (_taken_name, "unavailable"),
    ],
)
def test_a_run_that_cannot_be_opened_stops_the_loop(
    laboratory: Laboratory, damage: Callable[[Laboratory], None], code: str
) -> None:
    """Name the fault and record nothing."""
    before = read_cycle(laboratory.folder)
    damage(laboratory)
    done = go_on(laboratory)
    assert done.stopped is not None
    assert (done.taken, done.stopped.act, done.stopped.code) == ((), "start_run", code)
    assert read_cycle(laboratory.folder) == before


def test_a_loop_that_was_ended_goes_on_with_the_same_run(laboratory: Laboratory) -> None:
    """End the loop while the program of the run is at work, and close the run afterwards."""
    slow = laboratory.place / "run-files/tools/add"
    slow.write_text("#!/bin/sh\necho $$ > begun\nexec sleep 600\n")
    roster = laboratory.place / "roster.json"
    roster.write_text(json.dumps(laboratory.roster()))
    program = "import sys; from probantia.command import run; sys.exit(run())"
    loop = subprocess.Popen(
        [sys.executable, "-c", program, "cycle", "advance", str(laboratory.folder), str(roster)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    begun: list[Path] = []
    while not begun or not begun[0].read_text():
        assert loop.poll() is None
        time.sleep(0.05)
        begun = list((laboratory.folder / "runs").glob("*/output/files/begun"))
    loop.kill()
    loop.wait()
    done = go_on(laboratory)
    assert done.stopped is not None and done.stopped.code == "still_running"
    [folder] = (laboratory.folder / "runs").iterdir()
    os.killpg(os.getsid(int(begun[0].read_text())), signal.SIGKILL)
    while done.stopped is not None and done.stopped.code == "still_running":
        time.sleep(0.05)
        done = go_on(laboratory)
    assert [(one.act, one.outcome) for one in done.taken] == [("finish_run", "incomplete")]
    assert list((laboratory.folder / "runs").iterdir()) == [folder]


def test_a_run_that_is_closed_already_is_only_recorded(laboratory: Laboratory) -> None:
    """Take the end from the documents when the loop ended between the closing and the event."""
    done = go_on(laboratory)
    events = laboratory.folder / "events"
    for one in sorted(events.iterdir())[-2:]:
        one.unlink()
    # An earlier loop can have ended before it had recorded, or even opened, a run of its own.
    for name in ("00000001-1", "00000001-2"):
        (laboratory.folder / "runs" / name).mkdir()
    (laboratory.folder / "runs/00000001-2/before.json").write_text("{}")
    # Meanwhile the author has drafted the next frame.
    draft_next(laboratory)
    again = go_on(laboratory)
    assert acts(again) == ("finish_run", "open_outcomes")
    assert [one.outcome for one in again.taken] == [one.outcome for one in done.taken[1:]]
    for one in sorted(events.iterdir())[-2:]:
        one.unlink()
    [run] = (laboratory.folder / "runs").glob("*/manifest.json")
    run.parent.rename(laboratory.place / "elsewhere")
    lost = go_on(laboratory)
    assert lost.stopped is not None
    assert (lost.taken, lost.stopped.act, lost.stopped.code) == ((), "finish_run", "no_run")


@pytest.fixture
def silent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Laboratory:
    """Return a cycle that waits for two reviews."""
    made = Laboratory(tmp_path, monkeypatch)
    for act in ("propose_hypothesis", "draft_frame"):
        made.give(act, NOW)
    return made


def wait(laboratory: Laboratory, hours: int, messenger: str) -> Advance:
    """Let the loop look at the cycle some hours after the frame was drafted."""
    at = datetime.fromisoformat(NOW) + timedelta(hours=hours)
    roster = laboratory.roster({}, run=False, messenger=messenger)
    who = parse_roster(json.dumps(roster).encode())
    return advance(laboratory.folder, who, lambda: at.strftime("%Y-%m-%dT%H:%M:%SZ"))


def test_whoever_lets_a_window_pass_is_told(silent: Laboratory) -> None:
    """Deliver each message once, keep its receipt, and hand it on after a day of silence."""
    told = {hours: wait(silent, hours, "tell") for hours in (48, 49, 50, 73, 97, 200)}
    assert all(one.stopped is None for one in told.values())
    said = {hours: [(one.act, one.effect) for one in done.taken] for hours, done in told.items()}
    first, more = [("raise_blocker", "told")] * 2, [("hand_on_blocker", "told")] * 2
    assert said == {48: [], 49: first, 50: [], 73: more, 97: more, 200: []}
    assert {one.program for done in told.values() for one in done.taken} == {"tell"}
    stored = read_cycle(silent.folder)
    receipts = []
    for event in stored.events[2:]:
        kept = {
            one.kind: json.loads((silent.folder / "records" / one.sha256).read_bytes())
            for one in event.records
        }
        receipt = kept.pop("delivery_receipt")
        assert receipt["to"] == receipt["message"]["to"]
        assert kept in ({}, {"blocker_record": receipt["message"]})
        receipts.append((receipt["message"]["act"], receipt["to"], len(kept)))
    both = ("domain_review", "second_vendor_review")
    stops = (("awaited_party", 1), ("group_manager", 0), ("recorder", 0))
    assert receipts == [(act, stop, record) for stop, record in stops for act in both]


@pytest.mark.parametrize(
    ("messenger", "code", "told"),
    [
        ("tell-nobody", "no_answer", 0),
        ("tell-nowhere", "no_answer", 0),
        ("tell-a-number", "no_answer", 0),
        ("no-such-messenger", "unknown_program", 0),
        ("tell-with-one-receipt", "refused_by_the_table", 1),
    ],
)
def test_a_message_without_a_receipt_of_its_own_was_not_delivered(
    silent: Laboratory, messenger: str, code: str, told: int
) -> None:
    """Record no message that nobody confirms, and stop there."""
    done = wait(silent, 49, messenger)
    assert done.stopped is not None
    assert (done.stopped.act, done.stopped.code) == ("raise_blocker", code)
    assert len(read_cycle(silent.folder).events) == 2 + told == 2 + len(done.taken)


def test_nothing_is_taken_that_the_roster_does_not_cover(laboratory: Laboratory) -> None:
    """Take no step without a program for it, and none for a history that is not legal."""
    empty = laboratory.roster({}, run=False)
    done = go_on(laboratory, empty)
    assert (done.taken, done.stopped, waits(done)) == ((), None, ["start_run"])
    path = sorted((laboratory.folder / "events").iterdir())[-1]
    path.write_bytes(path.read_bytes().replace(b'"grant_compute"', b'"request_compute"', 1))
    with pytest.raises(CycleFolderError):
        go_on(laboratory, empty)


def test_a_folder_with_an_illegal_history_is_altered(laboratory: Laboratory) -> None:
    """Refuse events that are well formed and may not follow each other."""
    path = sorted((laboratory.folder / "events").iterdir())[-1]
    event = json.loads(path.read_bytes())
    event["recorded_utc"] = "2001-01-01T00:00:00Z"
    path.write_text(json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    with pytest.raises(CycleFolderError) as refused:
        go_on(laboratory)
    assert (refused.value.code, "may not follow" in refused.value.detail) == ("altered", True)


def test_the_command_tells_waiting_from_stopped(laboratory: Laboratory) -> None:
    """Print what was taken and for whom the cycle waits, and end with 0, 5, 2 or 3."""
    roster = laboratory.place / "roster.json"

    def run(document: Any) -> tuple[int, dict[str, Any]]:
        roster.write_text(document if isinstance(document, str) else json.dumps(document))
        stream = io.StringIO()
        code = main(["cycle", "advance", str(laboratory.folder), str(roster)], output=stream)
        return code, json.loads(stream.getvalue())

    code, report = run(laboratory.roster())
    assert (code, report["status"], report["stopped"]) == (0, "waiting", None)
    assert [one["act"] for one in report["taken"]] == list(AFTER_RUN)
    [waiting] = report["waits_for"]
    assert (waiting["act"], waiting["authority"]) == ("give_verdict", "named_peer")
    assert report["state"]["history_sha256"]
    laboratory.give("give_verdict", now())
    code, report = run(laboratory.roster({"check_custody": "lose"}))
    assert (code, report["status"], report["taken"]) == (5, "stopped", [])
    assert report["stopped"]["code"] == "no_answer"
    code, report = run("{}")
    assert (code, report["status"], report["code"]) == (2, "unreadable", "missing_field")
    roster.unlink()
    stream = io.StringIO()
    assert main(["cycle", "advance", str(laboratory.folder), str(roster)], output=stream) == 3
