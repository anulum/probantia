# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the steps that need nobody
"""Take the steps of a cycle that need no person, one after the other, until somebody is needed.

The loop reads a cycle from its folder, finds an act for which the cycle waits and which the roster
covers, and takes it: the launcher starts and closes a run, and an installed program does what is
left to an agent or a program. Each act becomes one event, which the table allows or refuses like
any other. The loop has no say in whether the answer of a program counts at once or is provisional.

When nothing is left that the roster covers, an installed messenger tells whoever let a window
pass. The loop stops at the first act that was refused or has failed, and at everything that is not
as it should be. It never gives the owner's word, answers for a named peer or confirms an answer.

Examples
--------
>>> Stopped("compare_replay", "no_answer", "the program gave no answer").code
'no_answer'
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import cast

from probantia._child_call import call_child
from probantia._closed_object import plain
from probantia._run_store import AFTER, BEFORE, MANIFEST, OUTPUT, SPEND, read_document
from probantia._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia.act_programs import ProgramError, distribution_sha256, find_program
from probantia.blockers import Message, due_message, find_messenger
from probantia.cycle import cycle_state
from probantia.cycle_folder import (
    CycleFolderError,
    StoredCycle,
    add_event,
    keep_file,
    read_cycle,
    read_whole_file,
)
from probantia.event_json import write_events
from probantia.events import EVENT_SCHEMA_ID, Event, EventError, FreezeTerms, Party
from probantia.roster import Messenger, OrderedRun, Performer, Roster
from probantia.run_error import RunError
from probantia.run_json import parse_manifest
from probantia.run_launch import (
    close_ordered_run,
    finish_records,
    open_ordered_run,
    start_ordered_run,
)
from probantia.run_order import RunOrder, parse_order
from probantia.state import CycleState, Effect, Refusal
from probantia.steps import ACTS, PROGRAM_ACTS, ActName, Authority, OutcomeName, Role

__all__ = ["Advance", "Stopped", "Taken", "advance"]

_RUNS = "runs"
_WORK = "work"
_MAX_ANSWER_BYTES = 65_536


@dataclass(frozen=True, slots=True)
class Taken:
    """One act that was taken, as the event says it, with the program or messenger that took it.

    ``program`` is None for the launcher.
    """

    sequence: int
    act: ActName
    outcome: OutcomeName
    effect: Effect
    program: str | None


@dataclass(frozen=True, slots=True)
class Stopped:
    """Why the loop ended at an act for which the cycle waits and which the roster covers."""

    act: ActName
    code: str
    detail: str


@dataclass(frozen=True, slots=True)
class Advance:
    """What the loop did, why it ended if not for want of a covered act, and where the cycle is."""

    taken: tuple[Taken, ...]
    stopped: Stopped | None
    state: CycleState


class _StopError(Exception):
    """The act cannot be taken; no event says so."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(code, detail)
        self.code = code
        self.detail = detail


@dataclass(frozen=True, slots=True)
class _Done:
    """What one act gave: its outcome, the cited records with their files, and its terms."""

    outcome: JsonValue
    records: Sequence[tuple[str, str]]
    files: dict[str, bytes]
    terms: JsonValue
    party: Party
    program: str | None


def _free_folder(parent: Path, sequence: int) -> Path:
    """Return a path for an attempt at the event with the number; an earlier one keeps its own."""
    taken = {one.name for one in parent.iterdir()} if parent.exists() else set[str]()
    attempt = 1
    while f"{sequence:08}-{attempt}" in taken:
        attempt += 1
    return parent / f"{sequence:08}-{attempt}"


def _order(ordered: OrderedRun) -> RunOrder:
    return parse_order(read_whole_file(ordered.order, "the order of the run"))


def _start(folder: Path, stored: StoredCycle, ordered: OrderedRun) -> _Done:
    """Open the run, so that the event of its start can cite the witness."""
    history, order = write_events(stored.events), _order(ordered)
    runs = folder / _RUNS
    runs.mkdir(exist_ok=True)
    run = _free_folder(runs, len(stored.events) + 1)
    before = open_ordered_run(run, order, history)
    if before.shortfalls:
        lacking = ", ".join(before.shortfalls)
        raise _StopError("not_admitted", f"the machine does not suffice: {lacking}")
    data = read_document(run, BEFORE)
    sha256 = hashlib.sha256(data).hexdigest()
    return _Done(
        "recorded",
        [("pre_execution_witness", sha256)],
        {sha256: data},
        None,
        ordered.executor,
        None,
    )


def _started_run(folder: Path, events: Sequence[Event]) -> Path:
    """Return the folder of the run whose witness the newest start cites."""
    [cited] = next(event.records for event in reversed(events) if event.act == "start_run")
    for witness in sorted((folder / _RUNS).glob(f"*/{BEFORE}")):
        run = witness.parent
        if hashlib.sha256(read_document(run, BEFORE)).hexdigest() == cited.sha256:
            return run
    raise _StopError("no_run", "no run in the folder has the witness that the start cites")


def _finish(folder: Path, stored: StoredCycle, ordered: OrderedRun) -> _Done:
    """Start the program of the opened run and close the run, or close what an earlier try left."""
    run = _started_run(folder, stored.events)
    history, order = write_events(stored.events), _order(ordered)
    if (run / MANIFEST).exists():
        manifest = parse_manifest(read_document(run, MANIFEST))
    elif any((run / OUTPUT).iterdir()):
        manifest = close_ordered_run(run, order, history)
    else:
        manifest = start_ordered_run(run, order, history)
    documents = [read_document(run, name) for name in (AFTER, SPEND, MANIFEST)]
    records = [(one.kind, one.sha256) for one in finish_records(manifest)]
    files = {hashlib.sha256(data).hexdigest(): data for data in documents}
    return _Done(manifest.state, records, files, None, ordered.executor, None)


def _named_in_the_freeze(events: Sequence[Event], act: ActName) -> str:
    """Return the digest of the program that the newest freeze names for an act."""
    terms = next(event.terms for event in reversed(events) if isinstance(event.terms, FreezeTerms))
    return next(one.distribution_sha256 for one in terms.programs if one.act == act)


def _answer(data: bytes) -> tuple[JsonValue, list[tuple[str, str]], JsonValue]:
    """Return the outcome, the kinds and paths of the records and the terms of an answer."""
    try:
        said = parse_strict(data, max_bytes=_MAX_ANSWER_BYTES)
    except StrictJsonError:
        raise _StopError("no_answer", "the program gave no answer") from None
    match said:
        case {"outcome": outcome, "records": list(records), "terms": terms}:
            pairs = [(one[0], one[1]) for one in records if isinstance(one, list) and len(one) == 2]
            texts = [(a, b) for a, b in pairs if isinstance(a, str) and isinstance(b, str)]
            if len(texts) == len(records):
                return outcome, texts, terms
        case _:
            pass
    raise _StopError("no_answer", "the answer of the program has another form")


def _workplace(folder: Path, stored: StoredCycle) -> tuple[Path, Path]:
    """Make a folder for one call of a program, with an empty one for what it leaves."""
    parent = folder / _WORK
    parent.mkdir(exist_ok=True)
    work = _free_folder(parent, len(stored.events) + 1)
    output = work / OUTPUT
    output.mkdir(parents=True)
    return work, output


def _performed(folder: Path, stored: StoredCycle, performer: Performer) -> _Done:
    """Let the installed program take the act in a process of its own."""
    program = find_program(performer.program)
    if performer.act in PROGRAM_ACTS:
        installed = distribution_sha256(program)
        if installed != _named_in_the_freeze(stored.events, performer.act):
            raise _StopError("another_program", "the freeze names another release for this act")
    work, output = _workplace(folder, stored)
    history = work / "history.json"
    history.write_bytes(write_events(stored.events))
    call = {
        "act": performer.act,
        "name": program.name,
        "target": program.target,
        "history": str(history.absolute()),
        "cycle": str(folder.absolute()),
        "folder": str(output.absolute()),
    }
    data, _ = call_child(
        "_act_process",
        json.dumps(call).encode(),
        seconds=performer.seconds,
        held=(),
        host="cycle",
        limit=_MAX_ANSWER_BYTES,
    )
    outcome, paths, terms = _answer(data)
    files: dict[str, bytes] = {}
    records = [(kind, keep_file(output, path, files)) for kind, path in paths]
    return _Done(outcome, records, files, terms, performer.party, performer.program)


def _receipt(data: bytes) -> str:
    """Return the path in the answer of a messenger."""
    try:
        said = parse_strict(data, max_bytes=_MAX_ANSWER_BYTES)
    except StrictJsonError:
        raise _StopError("no_answer", "the messenger gave no receipt") from None
    match said:
        case {"receipt": str(path)}:
            return path
        case _:
            raise _StopError("no_answer", "the messenger gave no receipt")


def _told(folder: Path, stored: StoredCycle, messenger: Messenger, message: Message) -> _Done:
    """Let the installed messenger deliver a message in a process of its own."""
    program = find_messenger(messenger.program)
    work, output = _workplace(folder, stored)
    data = message.as_bytes()
    letter = work / "message.json"
    letter.write_bytes(data)
    call = {
        "name": program.name,
        "target": program.target,
        "message": str(letter.absolute()),
        "to": message.to,
        "party": plain(message.wait.party),
        "folder": str(output.absolute()),
    }
    answer, _ = call_child(
        "_tell_process",
        json.dumps(call).encode(),
        seconds=messenger.seconds,
        held=(),
        host="cycle",
        limit=_MAX_ANSWER_BYTES,
    )
    files: dict[str, bytes] = {}
    records = [("delivery_receipt", keep_file(output, _receipt(answer), files))]
    if not message.told_before:
        sha256 = hashlib.sha256(data).hexdigest()
        files[sha256] = data
        records.append(("blocker_record", sha256))
    terms: JsonValue = {"awaited": message.wait.act, "to": message.to}
    return _Done("recorded", records, files, terms, messenger.party, messenger.program)


def _taken(folder: Path, stored: StoredCycle, roster: Roster, act: ActName) -> _Done:
    """Take one covered act, by a program or by the launcher."""
    performer = roster.performer(act)
    if performer is not None:
        return _performed(folder, stored, performer)
    step = _start if act == "start_run" else _finish
    return step(folder, stored, cast(OrderedRun, roster.run))  # covered, so the run is there


@dataclass(frozen=True, slots=True)
class _Due:
    """What the loop does next: the act, who takes it, the act whose frame it names, and how."""

    act: ActName
    role: Role
    authority: Authority
    about: ActName
    take: Callable[[], _Done]


def _frame(act: ActName, state: CycleState, done: _Done) -> str | None:
    """Return the digest of the frame that an event about an act has to name."""
    match ACTS[act].frame:
        case "none":
            return None
        case "new":
            return next((sha256 for kind, sha256 in done.records if kind == "frame"), None)
        case "drafted":
            return state.frame_sha256
        case _:
            return state.frozen_sha256


def _event(due: _Due, state: CycleState, done: _Done) -> dict[str, JsonValue]:
    """Return what the event of a taken act says."""
    return {
        "schema_id": EVENT_SCHEMA_ID,
        "act": due.act,
        "outcome": done.outcome,
        "actor": {
            "party": plain(done.party),
            "role": due.role,
            "authority": due.authority,
        },
        "frame_sha256": _frame(due.about, state, done),
        "records": [{"kind": kind, "sha256": sha256} for kind, sha256 in done.records],
        "repairs": [one.sequence for one in state.refusals if due.act in one.repaired_by],
        "word": None,
        "terms": done.terms,
    }


def _next(folder: Path, stored: StoredCycle, state: CycleState, roster: Roster) -> _Due | None:
    """Return the first awaited act that needs nobody, or else the message that is due."""
    for one in state.next_acts:
        if one.awaited and one.authority in ("agent", "machine") and roster.covers(one.act):
            take = partial(_taken, folder, stored, roster, one.act)
            return _Due(one.act, one.role, one.authority, one.act, take)
    messenger = roster.messenger
    if messenger is None:
        return None
    message = due_message(state, stored.events, messenger.hours)
    if message is None:
        return None
    act: ActName = "hand_on_blocker" if message.told_before else "raise_blocker"
    tell = partial(_told, folder, stored, messenger, message)
    return _Due(act, "cycle_runner", "machine", message.wait.act, tell)


def _step(
    folder: Path, roster: Roster, clock: Callable[[], str]
) -> tuple[CycleState, Taken | Stopped | None]:
    """Do what is due next and return the state after it."""
    stored = read_cycle(folder)
    state = cycle_state(stored.events, clock())
    if isinstance(state, Refusal):
        raise CycleFolderError("altered", f"event {state.sequence} may not follow the others")
    due = _next(folder, stored, state, roster)
    if due is None:
        return state, None
    try:
        done = due.take()
        answer = add_event(folder, _event(due, state, done), done.files, clock())
    except (_StopError, CycleFolderError, EventError, ProgramError, RunError) as error:
        return state, Stopped(due.act, error.code, error.detail)
    except OSError:
        return state, Stopped(due.act, "unavailable", "a file or a process cannot be made")
    if isinstance(answer, Refusal):
        reasons = ", ".join(answer.reasons)
        return state, Stopped(due.act, "refused_by_the_table", reasons)
    meaning = answer.state.meanings[-1]
    taken = Taken(meaning.sequence, due.act, meaning.outcome, meaning.effect, done.program)
    return answer.state, taken


def advance(folder: Path, roster: Roster, clock: Callable[[], str]) -> Advance:
    """Take the steps of a cycle that need nobody.

    Parameters
    ----------
    folder : Path
        The folder of the cycle. Runs are kept in ``runs`` and the working folders of programs in
        ``work``, both below it.
    roster : Roster
        Who acts without a person.
    clock : Callable[[], str]
        The recorder's clock, which gives whole seconds of UTC.

    Returns
    -------
    Advance
        Every act that was taken, in order. ``stopped`` is None when the cycle waits for nobody
        whom the roster covers.

    Notes
    -----
    A folder that holds no legal history raises :class:`~probantia.cycle_folder.CycleFolderError`.
    """
    taken: list[Taken] = []
    while True:
        state, found = _step(folder, roster, clock)
        if isinstance(found, Taken):
            taken.append(found)
            if found.effect in ("taken", "told"):
                continue
            found = Stopped(found.act, "not_taken", f"the act was {found.effect}")
        return Advance(tuple(taken), found, state)
