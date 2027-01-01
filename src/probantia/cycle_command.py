# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the cycle command
"""Keep a cycle in a folder, print where a recorded one stands, or run the dry cycle.

.. code-block:: text

    probantia cycle open FOLDER CYCLE
    probantia cycle record FOLDER EVENT
    probantia cycle advance FOLDER ROSTER
    probantia cycle answer BUNDLE ACT PROGRAM RUNNER NEW_FILE
    probantia cycle state EVENTS NOW
    probantia cycle stamped EVENTS STAMP CERTIFICATES
    probantia cycle dry [SCENARIO ...]

``EVENTS`` is a file with one JSON array of events, or the folder of a cycle, and ``NOW`` a time in
whole seconds of UTC, such as ``2026-01-05T09:00:00Z``. Only ``record``, ``advance`` and
``answer`` read the clock, because an event gets its time from whoever records it.

Examples
--------
>>> main(["dry", "early opening", "no such scenario"])
{"code": "invalid_arguments", "status": "invalid_invocation"}
4
"""

from __future__ import annotations

import hashlib
import os
import sys
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

from probantia._closed_object import plain, utc_second
from probantia._command_report import emit, invalid_invocation, report
from probantia._history_file import read_history_file
from probantia._history_stamp import stamped_history
from probantia._new_files import store_new_file
from probantia._strict_json import JsonValue
from probantia.act_programs import ProgramError
from probantia.advance import advance
from probantia.cycle import cycle_state
from probantia.cycle_folder import (
    CycleFolderError,
    open_cycle,
    read_cycle,
    read_whole_file,
    record_event,
)
from probantia.dry_cycle import DRY_SCENARIOS, dry_cycle
from probantia.event_json import event_value, read_events
from probantia.events import Event, EventError
from probantia.planted_cycles import PASSING, answer_challenge
from probantia.roster import parse_roster
from probantia.state import Refusal
from probantia.steps import ActName

__all__ = ["main"]

#: The acts that a program decides, by their names.
_DECIDED: Mapping[str, ActName] = {name: name for name in PASSING}

_USAGE = (
    "usage: probantia cycle open FOLDER CYCLE\n"
    "       probantia cycle record FOLDER EVENT\n"
    "       probantia cycle advance FOLDER ROSTER\n"
    "       probantia cycle answer BUNDLE ACT PROGRAM RUNNER NEW_FILE\n"
    "       probantia cycle state EVENTS NOW\n"
    "       probantia cycle stamped EVENTS STAMP CERTIFICATES\n"
    "       probantia cycle dry [SCENARIO ...]\n"
    "open     make a folder that keeps the events of a new cycle\n"
    "record   add an event to the cycle in a folder when the table allows it\n"
    "advance  take the steps that need nobody, with the programs and the order of a roster\n"
    "answer   give a program that decides an act the cases of a planted challenge\n"
    "state    print where the cycle of a folder or of a file of events stands at the time NOW\n"
    "stamped  say which events a time stamp of somebody outside covers, and by when they stood there\n"
    "dry      go through synthetic cycles until every step, failure and refusal was reached\n"
    f"scenarios: {', '.join(DRY_SCENARIOS)}\n"
    "Exit 0 opened, recorded, answered, legal, covered or complete, 2 no valid events or set,\n"
    "3 unavailable file, 4 invalid invocation, 5 an event or a program is refused, a step stopped,\n"
    "a stamp covers nothing or names an earlier time, or the dry cycle is incomplete.\n"
)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run one command of the group ``cycle`` and return the exit code.

    Parameters
    ----------
    argv : Sequence[str] | None
        The group's arguments, defaulting to the process arguments. ``--help`` prints the usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        0 when the folder was opened, the event recorded, the history legal, the dry cycle complete,
        every case of a challenge given to the program or nothing left to do without a person; 5
        when an event or a program is refused, a step stopped or the dry cycle incomplete; 2 when a file or folder has a fault, 3 when it cannot be read or the
        report cannot be written, and 4 for an invalid invocation. Help exits zero.
    """
    stream = sys.stdout if output is None else output
    match list(sys.argv[1:] if argv is None else argv):
        case ["--help" | "-h"]:
            return emit(stream, _USAGE, 0)
        case ["open", folder, cycle]:
            return _open(stream, Path(folder), cycle)
        case ["record", folder, event]:
            return _record(stream, Path(folder), Path(event))
        case ["advance", folder, roster]:
            return _advance(stream, Path(folder), Path(roster))
        case ["answer", bundle, act, program, runner, file] if act in _DECIDED:
            return _answer(stream, Path(bundle), _DECIDED[act], program, runner, Path(file))
        case ["state", events, now]:
            return _state(stream, Path(events), now)
        case ["stamped", events, stamp, certificates]:
            return _stamped(stream, Path(events), Path(stamp), Path(certificates))
        case ["dry", *names] if set(names) <= set(DRY_SCENARIOS):
            return _dry(stream, names or DRY_SCENARIOS)
        case _:
            return invalid_invocation(stream)


def _unreadable(output: TextIO, error: CycleFolderError | EventError) -> int:
    """Report a fault of a folder, of an event or of a file, and tell what is absent from it."""
    code = 3 if error.code in ("file_unavailable", "still_recording", "unavailable") else 2
    status = "unavailable" if code == 3 else "unreadable"
    return report(output, {"status": status, "code": error.code, "detail": error.detail}, code)


def _open(output: TextIO, folder: Path, cycle: str) -> int:
    try:
        open_cycle(folder, cycle)
    except (CycleFolderError, EventError) as error:
        return _unreadable(output, error)
    return report(output, {"status": "opened", "cycle": cycle}, 0)


def _clock() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _advance(output: TextIO, folder: Path, roster: Path) -> int:
    try:
        who = parse_roster(read_whole_file(roster, "the roster"))
        done = advance(folder, who, _clock)
    except (CycleFolderError, EventError) as error:
        return _unreadable(output, error)
    waits: list[JsonValue] = [plain(one) for one in done.state.next_acts if one.awaited]
    said: dict[str, JsonValue] = {
        "taken": plain(done.taken),
        "stopped": plain(done.stopped),
        "waits_for": waits,
        "state": plain(done.state),
    }
    stopped = done.stopped is not None
    return report(output, {"status": "stopped" if stopped else "waiting", **said}, 5 * stopped)


def _answer(
    output: TextIO, bundle: Path, act: ActName, program: str, runner: str, file: Path
) -> int:
    if os.path.lexists(file) or not file.parent.is_dir():
        return report(output, {"status": "unavailable", "code": "file_unavailable"}, 3)
    try:
        answers = answer_challenge(bundle, act, program, runner, _clock)
        document = answers.as_bytes()
        store_new_file(file.parent, file.name, document)
    except (CycleFolderError, EventError) as error:
        return _unreadable(output, error)
    except ProgramError as error:
        return report(output, {"status": "refused", "code": error.code, "detail": error.detail}, 5)
    except OSError:
        return report(output, {"status": "unavailable", "code": "file_unavailable"}, 3)
    given = Counter(one.answer for one in answers.cases)
    unseen: list[JsonValue] = [
        {"sha256": one.sha256, "reason": one.reason}
        for one in answers.cases
        if one.answer == "unanswered"
    ]
    said: dict[str, JsonValue] = {
        "set_sha256": answers.set_sha256,
        "answers_sha256": hashlib.sha256(document).hexdigest(),
        "accepted": given["accepted"],
        "refused": given["refused"],
        "unanswered": unseen,
    }
    return report(output, {"status": "answered", **said}, 0)


def _record(output: TextIO, folder: Path, event: Path) -> int:
    try:
        answer = record_event(folder, event, _clock())
    except (CycleFolderError, EventError) as error:
        return _unreadable(output, error)
    if isinstance(answer, Refusal):
        return report(output, {"status": "refused", "refusal": plain(answer)}, 5)
    said = {"event": event_value(answer.event), "state": plain(answer.state)}
    return report(output, {"status": "recorded", **said}, 0)


def _events(path: Path) -> tuple[Event, ...]:
    """Read the events of a folder of a cycle or of a file."""
    in_folder = path.is_dir() and not path.is_symlink()
    return read_cycle(path).events if in_folder else read_events(read_history_file(path))


def _stamped(output: TextIO, path: Path, stamp: Path, certificates: Path) -> int:
    try:
        events = _events(path)
        found = stamped_history(events, stamp, certificates)
    except (CycleFolderError, EventError) as error:
        return _unreadable(output, error)
    except OSError:
        return report(output, {"status": "unavailable", "code": "file_unavailable"}, 3)
    if found is None:
        return report(output, {"status": "not_covered", "events": len(events)}, 5)
    said = {"stamped": plain(found), "later_events": len(events) - found.events}
    if not found.clocks_agree:
        return report(output, {"status": "clocks_disagree", **said}, 5)
    return report(output, {"status": "covered", **said}, 0)


def _state(output: TextIO, path: Path, now: str) -> int:
    try:
        utc_second(now, "now")
    except EventError:
        return invalid_invocation(output)
    try:
        events = _events(path)
    except (CycleFolderError, EventError) as error:
        return _unreadable(output, error)
    except OSError:
        return report(output, {"status": "unavailable", "code": "file_unavailable"}, 3)
    try:
        answer = cycle_state(events, now)
    except EventError as error:  # the one that is left: the time lies before the last event
        return invalid_invocation(output, error.code)
    if isinstance(answer, Refusal):
        return report(output, {"status": "refused", "refusal": plain(answer)}, 5)
    return report(output, {"status": "legal", "state": plain(answer)}, 0)


def _dry(output: TextIO, scenarios: Iterable[str]) -> int:
    result = dry_cycle(scenarios)
    status = "complete" if result.complete else "incomplete"
    return report(output, {"status": status, "result": plain(result)}, 0 if result.complete else 5)
