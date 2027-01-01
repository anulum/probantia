# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of what an authority for time stamps has seen of a history
"""Test how much of a history a time stamp covers, with an authority that the tests run themselves."""

from __future__ import annotations

import io
import json
from collections.abc import Sequence
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from cycle_documents import WHOLE, encode
from probantia._history_stamp import StampedHistory
from probantia.command import main
from probantia.event_json import history_sha256, read_events
from time_stamps import Authority

ACCURACY = "accuracy = secs:1"


@pytest.fixture(scope="module")
def authority(tmp_path_factory: pytest.TempPathFactory) -> Authority:
    """Return one authority for all tests of this file."""
    return Authority(tmp_path_factory.mktemp("stamps") / "authority")


class Question:
    """A history, a stamp and certificates in files, and the command that compares them."""

    def __init__(self, folder: Path, authority: Authority) -> None:
        self.events, self.stamp = folder / "events.json", folder / "head.tsr"
        self.roots = folder / "roots.pem"
        self.authority = authority
        self.roots.write_bytes(authority.roots)

    def see(self, documents: Sequence[dict[str, Any]]) -> str:
        """Let the authority stamp a history, and return its digest."""
        sha256 = history_sha256(read_events(encode(documents)))
        self.stamp.write_bytes(self.authority.stamp(sha256, ACCURACY))
        return sha256

    def ask(self, documents: Sequence[dict[str, Any]]) -> tuple[int, dict[str, Any]]:
        """Return the exit code and the report about a history."""
        self.events.write_bytes(encode(documents))
        output = io.StringIO()
        files = [str(one) for one in (self.events, self.stamp, self.roots)]
        code = main(["cycle", "stamped", *files], output=output)
        return code, json.loads(output.getvalue())


@pytest.fixture
def question(tmp_path: Path, authority: Authority) -> Question:
    """Return a question without a stamp."""
    return Question(tmp_path, authority)


def test_a_stamp_covers_the_events_that_stood_there(question: Question) -> None:
    """Name the covered events, their last act and the moment, and count what came later."""
    before = datetime.now(UTC).replace(microsecond=0)
    sha256 = question.see(WHOLE[:7])
    for later in (0, 1, 5):
        code, said = question.ask(WHOLE[: 7 + later])
        assert (code, said["status"], said["later_events"]) == (0, "covered", later)
        stamped = said["stamped"]
        seen = datetime.fromisoformat(stamped.pop("no_later_than"))
        assert before < seen <= datetime.now(UTC) + timedelta(seconds=3)
        assert stamped == {
            "events": 7,
            "history_sha256": sha256,
            "last_act": WHOLE[6]["act"],
            "last_recorded_utc": WHOLE[6]["recorded_utc"],
        }


def test_a_history_that_was_written_anew_is_not_covered(question: Question) -> None:
    """Lose the stamp when a covered event is changed, left out or joined by another."""
    question.see(WHOLE[:7])
    renamed = deepcopy(WHOLE)
    renamed[2]["actor"]["party"]["name"] = "somebody-else"
    for documents in (renamed, WHOLE[:6]):
        assert question.ask(documents) == (5, {"events": len(documents), "status": "not_covered"})


def test_a_stamp_that_does_not_hold_covers_nothing(question: Question, tmp_path: Path) -> None:
    """Refuse a stamp of a stranger and one that only carries the digest."""
    sha256 = question.see(WHOLE[:7])
    question.stamp.write_bytes(Authority(tmp_path / "stranger").stamp(sha256, ACCURACY))
    assert question.ask(WHOLE)[1]["status"] == "not_covered"
    question.stamp.write_bytes(bytes.fromhex(sha256))
    assert question.ask(WHOLE)[1]["status"] == "not_covered"


def test_a_recorder_that_runs_ahead_is_named(question: Question) -> None:
    """Report the recorder when it dates an event after the authority has seen it."""
    ahead = deepcopy(WHOLE[:7])
    ahead[6]["recorded_utc"] = "2999-01-01T00:00:00Z"
    question.see(ahead)
    code, said = question.ask(ahead)
    assert (code, said["status"]) == (5, "clocks_disagree")
    assert said["stamped"]["last_recorded_utc"] == "2999-01-01T00:00:00Z"


def test_the_same_second_is_no_disagreement() -> None:
    """Believe a recorder that names the last moment at which the event can have been seen."""
    for recorded, agree in (("2027-01-01T00:00:03Z", True), ("2027-01-01T00:00:04Z", False)):
        found = StampedHistory(1, "0" * 64, "draft_frame", recorded, "2027-01-01T00:00:03Z")
        assert found.clocks_agree is agree


def test_what_cannot_be_read_is_no_answer(question: Question, tmp_path: Path) -> None:
    """Tell a missing file and a file without events from a stamp that covers nothing."""
    question.see(WHOLE[:7])
    question.roots.unlink()
    assert question.ask(WHOLE)[0] == 3
    question.events.write_text("[]{}", encoding="utf-8")
    output = io.StringIO()
    absent = str(tmp_path / "absent")
    assert main(["cycle", "stamped", absent, absent, absent], output=output) == 3
    files = [str(one) for one in (question.events, question.stamp, question.roots)]
    assert main(["cycle", "stamped", *files], output=output) == 2
