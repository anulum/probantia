# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — programs of the tests that take acts
"""Take the acts of a small cycle that adds the numbers of a file, and break in several ways.

The tests install a module that takes everything from this file, so that what a program does here is
measured in its process as well. It uses nothing but the standard library.
"""

from __future__ import annotations

import hashlib
import json
import os
import signal
import sys
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

CEILING = {"reference": "simulator", "strength": "development_comparison"}


@dataclass(frozen=True)
class Answer:
    """What a program says about its act."""

    outcome: Any
    records: Any
    terms: Any = None


def _written(folder: Path, name: str, said: Any) -> str:
    (folder / name).write_text(json.dumps(said, sort_keys=True), encoding="utf-8")
    return name


def _cited(history: bytes, act: str, kind: str) -> str:
    """Return the digest of the record that the newest event with an act cites."""
    newest = [event for event in json.loads(history) if event["act"] == act][-1]
    return str(next(one["sha256"] for one in newest["records"] if one["kind"] == kind))


def take(act: str, history: bytes, *, cycle: Path, folder: Path) -> Answer:
    """Take any act of the small cycle."""
    assert Path.cwd() == folder
    assert not list(folder.iterdir())
    if act == "propose_hypothesis":
        return Answer("recorded", [("hypothesis", _written(folder, "idea.json", "It is 42."))])
    if act == "draft_frame":
        return Answer("recorded", [("frame", _written(folder, "frame.json", "Add them."))])
    if act == "request_execution":
        name = _written(folder, "request.json", "Please add them.")
        return Answer("recorded", [("execution_request", name)], {"place": "own_compute"})
    if act == "open_outcomes":
        image = json.loads(
            (cycle / "records" / _cited(history, "finish_run", "final_image_witness")).read_bytes()
        )
        return Answer(
            "opened", [("opening_record", _written(folder, "opening.json", image["output"]))]
        )
    if act == "check_custody":
        held = {
            one.name: hashlib.sha256(one.read_bytes()).hexdigest()
            for one in (cycle / "records").iterdir()
        }
        assert all(name == digest for name, digest in held.items())
        return Answer(
            "recorded", [("custody_check", _written(folder, "custody.json", sorted(held)))]
        )
    if act == "replay_run":
        (folder / "sum.txt").write_text("42\n", encoding="utf-8")
        return Answer("recorded", [("replay_output", "sum.txt")])
    if act == "compare_replay":
        again = (cycle / "records" / _cited(history, "replay_run", "replay_output")).read_text()
        same = again == "42\n"
        name = _written(folder, "replay.json", {"same": same})
        return Answer("reproduced" if same else "not_reproduced", [("replay_record", name)])
    if act == "decide_admission":
        owner = next(
            one["terms"]["domain_owner"]
            for one in json.loads(history)
            if one["act"] == "freeze_protocol"
        )
        terms = {"ceiling": CEILING, "rights_authority": {"role": "domain_owner", "party": owner}}
        name = _written(folder, "receipt.json", {"admitted": True})
        return Answer("admitted", [("admission_receipt", name)], terms)
    if act == "assemble_report":
        name = _written(folder, "report.json", {"sum": 42})
        return Answer("recorded", [("report", name)], {"ceiling": CEILING})
    assert act == "decide_report", act
    return Answer("admissible", [("report_decision", _written(folder, "gate.json", {"in": True}))])


def refuse(act: str, history: bytes, *, cycle: Path, folder: Path) -> Answer:
    """Find that the replay did not reproduce the run."""
    return Answer("not_reproduced", [("replay_record", _written(folder, "replay.json", {}))])


def _then(
    step: Callable[[], object], act: str, history: bytes, *, cycle: Path, folder: Path
) -> None:
    """Leave the number of the process behind and take a step, which gives no answer."""
    (folder / "process").write_text(str(os.getpid()), encoding="utf-8")
    step()


def _lose() -> None:
    raise RuntimeError("the answer was lost")


#: Break without an answer.
lose = partial(_then, _lose)
#: End the own process.
die = partial(_then, partial(signal.raise_signal, signal.SIGKILL))
#: Never answer.
stay = partial(_then, signal.pause)


def _saying(said: Any) -> Any:
    def answer(act: str, history: bytes, *, cycle: Path, folder: Path) -> Any:
        for name, text in said.get("files", {}).items():
            (folder / name).write_text(text, encoding="utf-8")
        return Answer(said["outcome"], said["records"], said.get("terms"))

    return answer


#: Answers that are none, each wrong in one way.
other_word = _saying({"outcome": "wonderful", "records": []})
other_kind = _saying({"outcome": "recorded", "records": [("wish", "a")], "files": {"a": "a"}})
no_file = _saying({"outcome": "recorded", "records": [("custody_check", "absent")]})
outside = _saying({"outcome": "recorded", "records": [("custody_check", "../history.json")]})
number = _saying({"outcome": "recorded", "records": [("custody_check", 7)]})
no_record = _saying({"outcome": "recorded", "records": []})
more_terms = _saying(
    {
        "outcome": "recorded",
        "records": [("custody_check", "a")],
        "files": {"a": "a"},
        "terms": {"ceiling": CEILING},
    }
)


def _forging(said: Any) -> Any:
    """Return a program that writes another answer to the descriptor and ends before the real one."""

    def answer(act: str, history: bytes, *, cycle: Path, folder: Path) -> Any:
        (folder / "a").write_text("a", encoding="utf-8")
        with os.fdopen(int(sys.argv[1]), "wb") as handle:
            handle.write(json.dumps(said).encode())
        raise SystemExit

    return answer


#: Answers of another form: no records, a text of two letters, and a pair with something more.
forge = _forging({"outcome": "recorded"})
forge_a_word = _forging({"outcome": "recorded", "records": ["ab"], "terms": None})
forge_a_triple = _forging(
    {"outcome": "recorded", "records": [["custody_check", "a", "b"]], "terms": None}
)


#: An outcome that no answer has room for.
long = _saying({"outcome": "x" * 70_000, "records": []})


def two_records(act: str, history: bytes, *, cycle: Path, folder: Path) -> Answer:
    """Hand over a frame and, before it, something for which nobody asked."""
    note, frame = _written(folder, "note.json", "Read this."), _written(folder, "frame.json", {})
    return Answer("recorded", [("hypothesis", note), ("frame", frame)])


def tell(message: bytes, *, to: str, party: Any, folder: Path) -> str:
    """Keep the message with its address as the receipt."""
    assert Path.cwd() == folder
    said = {"to": to, "party": party, "message": json.loads(message)}
    return _written(folder, "receipt.json", said)


def tell_with_one_receipt(message: bytes, *, to: str, party: Any, folder: Path) -> str:
    """Give the same receipt for every message."""
    return _written(folder, "receipt.json", "delivered")


def tell_nobody(message: bytes, *, to: str, party: Any, folder: Path) -> str:
    """Break without a receipt."""
    raise RuntimeError("nobody was told")


def tell_a_number(message: bytes, *, to: str, party: Any, folder: Path) -> Any:
    """Give a receipt of another form."""
    return 7
