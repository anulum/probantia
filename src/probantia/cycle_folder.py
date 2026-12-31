# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — a cycle in a folder
"""Keep the history of one cycle in a folder and add an event only when the table allows it.

Each event is one file with the canonical bytes of the event, named by its place in the history. It
is written once and never replaced. The recorder gives an event its place, the name of the cycle
and the time from the clock of the caller, so nobody states a time about himself. The files of the
records that an event cites lie beside the events, by their digests, as far as they were given.

Who hands an event over is not checked. Whoever may write into the folder can change it; the digest
of the history, which every report states, shows that to somebody who has kept the last one.

Examples
--------
>>> import json, tempfile
>>> idea = {
...     "schema_id": "probantia.stage_transition.v1",
...     "act": "propose_hypothesis",
...     "outcome": "recorded",
...     "actor": {
...         "party": {"name": "proposer", "vendor": None},
...         "role": "agent",
...         "authority": "agent",
...     },
...     "frame_sha256": None,
...     "records": [{"kind": "hypothesis", "sha256": {"$file": "idea.json"}}],
...     "repairs": [],
...     "word": None,
...     "terms": None,
... }
>>> with tempfile.TemporaryDirectory() as home:
...     here = Path(home)
...     open_cycle(here / "cycle", "damping-1")
...     written = (here / "idea.json").write_text("The mode is damped.")
...     written = (here / "event.json").write_text(json.dumps(idea))
...     recorded = record_event(here / "cycle", here / "event.json", "2026-01-05T09:00:00Z")
...     again = read_cycle(here / "cycle")
>>> recorded.event.sequence, recorded.event.recorded_utc, recorded.state.current_step
(1, '2026-01-05T09:00:00Z', 2)
>>> again.events == (recorded.event,), again.records == {recorded.event.records[0].sha256}
(True, True)
"""

from __future__ import annotations

import fcntl
import hashlib
import os
import re
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from io import BufferedReader
from pathlib import Path, PurePosixPath
from typing import Literal

from probantia._closed_object import Members, matching
from probantia._new_files import store_new_file, synchronise
from probantia._regular_files import open_below, open_regular_file
from probantia._strict_json import JsonValue, StrictJsonError, canonical_bytes, parse_strict
from probantia.cycle import cycle_state
from probantia.event_json import MAX_HISTORY_BYTES, OPAQUE_NAME, event_value, read_events
from probantia.events import Event, EventError
from probantia.state import CycleState, Refusal

__all__ = [
    "CycleFolderError",
    "Recorded",
    "StoredCycle",
    "add_event",
    "open_cycle",
    "read_cycle",
    "record_event",
]

type FolderCode = Literal[
    "already_there",
    "altered",
    "event_missing",
    "file_too_large",
    "file_unavailable",
    "invalid_reference",
    "no_archive",
    "not_a_cycle",
    "not_regular_file",
    "path_outside",
    "still_recording",
    "unavailable",
    "unexpected_entry",
]

SCHEMA_ID = "probantia.cycle_folder.v1"
_CYCLE = "cycle.json"
_EVENTS = "events"
_RECORDS = "records"
_EVENT_NAME = re.compile(r"[0-9]{8}\.json")
_RECORD_NAME = re.compile(r"[0-9a-f]{64}")
#: What only the recorder knows about an event.
_BY_THE_RECORDER = ("cycle", "sequence", "recorded_utc")


class CycleFolderError(ValueError):
    """Refusal of a folder, or of what was to go into it, with a stable code.

    Parameters
    ----------
    code : FolderCode
        Stable refusal code.
    detail : str
        Bounded context that names the place, never the content.
    """

    def __init__(self, code: FolderCode, detail: str) -> None:
        super().__init__(code, detail)
        self.code: FolderCode = code
        self.detail = detail

    def __str__(self) -> str:
        """Return the code and the detail in one line."""
        return f"{self.code}: {self.detail}"


@dataclass(frozen=True, slots=True)
class StoredCycle:
    """What a folder holds of a cycle: its name, its events, and the digests of the record files."""

    cycle: str
    events: tuple[Event, ...]
    records: frozenset[str]


@dataclass(frozen=True, slots=True)
class Recorded:
    """An event that has joined the history, and where the cycle stands with it."""

    event: Event
    state: CycleState


def read_whole_file(path: Path, name: str) -> bytes:
    """Return the bytes of a regular file with at most 16 MiB."""
    return _read(lambda: open_regular_file(path), name)


def _read(opened: Callable[[], BufferedReader | None], name: str) -> bytes:
    try:
        handle = opened()
        if handle is None:
            raise CycleFolderError("not_regular_file", f"{name} is no regular file")
        with handle:
            data = handle.read(MAX_HISTORY_BYTES + 1)
    except OSError:
        raise CycleFolderError("file_unavailable", f"{name} cannot be read") from None
    if len(data) > MAX_HISTORY_BYTES:
        raise CycleFolderError("file_too_large", f"{name} has more than 16 MiB")
    return data


def _names(folder: Path, name: str, form: re.Pattern[str]) -> list[str]:
    """Return the entries of one folder of a cycle in their order, and refuse any other one."""
    try:
        found = sorted(os.listdir(folder / name))
    except OSError:
        raise CycleFolderError("not_a_cycle", f"the cycle has no folder {name}") from None
    if not all(form.fullmatch(one) for one in found):
        raise CycleFolderError("unexpected_entry", f"{name} holds something that no cycle has")
    return found


def _cycle_name(folder: Path) -> str:
    """Return the name of the cycle that a folder keeps."""
    try:
        data = read_whole_file(folder / _CYCLE, _CYCLE)
    except CycleFolderError:
        raise CycleFolderError("not_a_cycle", f"the folder has no {_CYCLE}") from None
    try:
        entry = Members(parse_strict(data, max_bytes=1024), _CYCLE)
        if entry.part("schema_id", lambda value, _: value) != SCHEMA_ID:
            raise CycleFolderError("not_a_cycle", f"{_CYCLE} has another schema")
        cycle = entry.part("cycle", lambda value, at: matching(value, at, OPAQUE_NAME))
        entry.close()
    except (EventError, StrictJsonError):
        raise CycleFolderError("not_a_cycle", f"{_CYCLE} does not name a cycle") from None
    return cycle


def _event_name(sequence: int) -> str:
    return f"{sequence:08}.json"


def _stored_events(folder: Path) -> tuple[Event, ...]:
    """Return the events of a folder and refuse a gap or a file that is not as it was written."""
    names = _names(folder, _EVENTS, _EVENT_NAME)
    if names != [_event_name(at) for at in range(1, len(names) + 1)]:
        raise CycleFolderError(
            "event_missing", "the events are not numbered from one without a gap"
        )
    files = [read_whole_file(folder / _EVENTS / name, f"{_EVENTS}/{name}") for name in names]
    try:
        events = read_events(b"[" + b",".join(files) + b"]")
    except EventError as error:
        raise CycleFolderError("altered", f"an event has another form: {error.detail}") from None
    for name, data, event in zip(names, files, events, strict=True):
        if canonical_bytes(event_value(event)) != data or _event_name(event.sequence) != name:
            raise CycleFolderError("altered", f"{_EVENTS}/{name} is not as it was written")
    return events


def open_cycle(folder: Path, cycle: str) -> None:
    """Make the folder of a new cycle.

    Parameters
    ----------
    folder : Path
        The folder to make. It must not exist, and the one above it must.
    cycle : str
        The opaque name of the cycle: at most 64 lowercase letters, digits, dots, dashes and
        underscores.

    Raises
    ------
    CycleFolderError
        ``already_there`` when the path is taken and ``unavailable`` when it cannot be made.

    Notes
    -----
    A name of another form raises :class:`~probantia.events.EventError`.
    """
    named: JsonValue = {"schema_id": SCHEMA_ID, "cycle": matching(cycle, "cycle", OPAQUE_NAME)}
    try:
        folder.mkdir()
        for name in (_EVENTS, _RECORDS):
            (folder / name).mkdir()
        # The document comes last: a folder without it is no cycle.
        store_new_file(folder, _CYCLE, canonical_bytes(named))
        synchronise(folder.parent)
    except FileExistsError:
        raise CycleFolderError("already_there", "the path is taken") from None
    except OSError:
        raise CycleFolderError("unavailable", "the folder cannot be made") from None


def read_cycle(folder: Path) -> StoredCycle:
    """Read the history that a folder keeps.

    Parameters
    ----------
    folder : Path
        A folder that :func:`open_cycle` has made.

    Returns
    -------
    StoredCycle
        The name, the events in their order, and the digests of the record files.

    Raises
    ------
    CycleFolderError
        ``altered`` when an event names another cycle or a record file has other bytes than its
        name says.

    Notes
    -----
    The refusals of the form are those of the same exception: ``not_a_cycle``, ``event_missing``,
    ``altered``, ``unexpected_entry``, ``not_regular_file`` and ``file_unavailable``. Whether the
    events may follow each other is asked by :func:`~probantia.cycle.cycle_state`.
    """
    cycle = _cycle_name(folder)
    events = _stored_events(folder)
    if any(event.cycle != cycle for event in events):
        raise CycleFolderError("altered", "an event belongs to another cycle")
    records = _names(folder, _RECORDS, _RECORD_NAME)
    for name in records:
        data = read_whole_file(folder / _RECORDS / name, f"{_RECORDS}/{name}")
        if hashlib.sha256(data).hexdigest() != name:
            raise CycleFolderError("altered", f"{_RECORDS}/{name} has other bytes")
    return StoredCycle(cycle, events, frozenset(records))


def _drafted(data: bytes) -> dict[str, JsonValue]:
    """Return the members that the author of an event states."""
    try:
        value = parse_strict(data, max_bytes=MAX_HISTORY_BYTES)
    except StrictJsonError as error:
        raise EventError(error.code, error.detail) from None
    if not isinstance(value, dict):
        raise EventError("wrong_type", "the event must be an object")
    if not value.keys().isdisjoint(_BY_THE_RECORDER):
        raise EventError("unexpected_field", f"the recorder states: {', '.join(_BY_THE_RECORDER)}")
    return value


def _referred(value: JsonValue, base: Path, files: dict[str, bytes]) -> JsonValue:
    """Return a value in which the digest of the file stands for each ``$file``, and keep its bytes."""
    if isinstance(value, list):
        return [_referred(one, base, files) for one in value]
    if not isinstance(value, dict):
        return value
    if "$file" not in value:
        return {name: _referred(one, base, files) for name, one in value.items()}
    path = value["$file"]
    if len(value) != 1 or not isinstance(path, str):
        raise CycleFolderError("invalid_reference", "a reference to a file has one member, a path")
    return keep_file(base, path, files)


def keep_file(base: Path, path: str, files: dict[str, bytes]) -> str:
    """Return the digest of a file below a folder, and keep its bytes under it."""
    plain = PurePosixPath(path)
    if (
        not plain.parts
        or str(plain) != path
        or "\0" in path
        or plain.is_absolute()
        or ".." in plain.parts
    ):
        raise CycleFolderError("path_outside", "a path must lead to a file below the folder")
    data = _read(lambda: open_below(base, plain), "a file that the event names")
    sha256 = hashlib.sha256(data).hexdigest()
    files[sha256] = data
    return sha256


@contextmanager
def _alone(folder: Path) -> Generator[None]:
    """Hold a cycle, so that nobody else adds an event meanwhile."""
    try:
        descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    except OSError:
        raise CycleFolderError("not_a_cycle", "the path is no folder") from None
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    except BlockingIOError:
        raise CycleFolderError("still_recording", "another process adds an event") from None
    finally:
        os.close(descriptor)


def _keep(folder: Path, files: Mapping[str, bytes], event: Event) -> None:
    """Store the files, then the event; a stop between them leaves a file that no event cites."""
    try:
        for sha256, data in files.items():
            with suppress(FileExistsError):  # read and compared a moment ago
                store_new_file(folder / _RECORDS, sha256, data)
        data = canonical_bytes(event_value(event))
        store_new_file(folder / _EVENTS, _event_name(event.sequence), data)
    except OSError:
        raise CycleFolderError("unavailable", "the event cannot be stored") from None


def record_event(folder: Path, draft: Path, now: str) -> Recorded | Refusal:
    """Add an event to a cycle when the table allows it.

    Parameters
    ----------
    folder : Path
        A folder that :func:`open_cycle` has made.
    draft : Path
        A file with the event as one JSON object in any layout, without the members ``cycle``,
        ``sequence`` and ``recorded_utc``. Where the event holds a digest, ``{"$file": "plan.md"}``
        can stand for a file below the folder of the draft; its bytes are then kept with the cycle.
    now : str
        The time of the recorder's clock, in whole seconds of UTC.

    Returns
    -------
    Recorded | Refusal
        The event as it was stored and the state of the cycle, or why the table refuses it. A
        refused event leaves nothing behind.

    Notes
    -----
    An event without the strict form raises :class:`~probantia.events.EventError`, and
    :class:`CycleFolderError` names a fault of the folder, of a reference or of a file.
    """
    files: dict[str, bytes] = {}
    said = {
        name: _referred(value, draft.parent, files)
        for name, value in _drafted(read_whole_file(draft, "the event")).items()
    }
    return add_event(folder, said, files, now)


def add_event(
    folder: Path, said: Mapping[str, JsonValue], files: Mapping[str, bytes], now: str
) -> Recorded | Refusal:
    """Add an event whose members and files are at hand, as :func:`record_event` does.

    Parameters
    ----------
    folder : Path
        A folder that :func:`open_cycle` has made.
    said : Mapping[str, JsonValue]
        The members of the event without those that the recorder states.
    files : Mapping[str, bytes]
        The bytes to keep, by their digest.
    now : str
        The time of the recorder's clock, in whole seconds of UTC.

    Returns
    -------
    Recorded | Refusal
        The event as it was stored and the state of the cycle, or why the table refuses it.
    """
    with _alone(folder):
        stored = read_cycle(folder)
        whole: dict[str, JsonValue] = {
            **said,
            "cycle": stored.cycle,
            "sequence": len(stored.events) + 1,
            "recorded_utc": now,
        }
        [event] = read_events(canonical_bytes([whole]))
        state = cycle_state((*stored.events, event), now)
        if isinstance(state, Refusal):
            return state
        _keep(folder, files, event)
    return Recorded(event, state)
