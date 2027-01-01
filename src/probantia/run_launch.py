# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the launcher of recorded runs
"""Start a run that the recorded cycle allows, through an installed harness.

Opening and starting are two steps. :func:`open_ordered_run` stores the witness before the start.
Whoever keeps the events of the cycle then records ``start_run``, which cites that witness. Only
then :func:`start_ordered_run` starts the program, stores how it ended and what it used, and closes
the run. :func:`close_ordered_run` closes a run whose launcher ended before its time. The records
that the event ``finish_run`` cites are what :func:`finish_records` returns.

The launcher writes no event. It believes the events that it is given; who wrote them is not
checked here.

Examples
--------
>>> manifest = Manifest("0" * 64, "1" * 64, "2" * 64, "2026-12-27T12:00:00Z", "failed")
>>> [cited.kind for cited in finish_records(manifest)]
['run_manifest', 'spend_entry']
"""

from __future__ import annotations

import fcntl
import hashlib
import os
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from probantia._harness_call import HarnessCall, call_harness
from probantia._regular_files import open_regular_file
from probantia._run_grant import Grant, granted
from probantia._run_store import AFTER, BEFORE, OUTPUT, SPEND, read_document
from probantia.events import Citation
from probantia.folder_image import folder_image
from probantia.harnesses import find_harness
from probantia.run_error import RunError
from probantia.run_folder import close_run, end_run, open_run
from probantia.run_host import host_offer
from probantia.run_json import parse_after, parse_before, record_sha256
from probantia.run_order import RunOrder
from probantia.run_record import (
    After,
    Before,
    Harness,
    Manifest,
    Plan,
    RunState,
    run_state,
    shortfalls,
)
from probantia.spend_entry import Entry, Missing, Reading, TerminalState
from probantia.spend_record import parse_entry
from probantia.steps import ACTS, Evidence

__all__ = [
    "close_ordered_run",
    "finish_records",
    "is_order_of",
    "open_ordered_run",
    "repeat_ordered_run",
    "start_ordered_run",
]

#: The working folder of the program in the output of the run.
FILES = "files"
_PATIENCE = 60
_ENDS: dict[RunState, TerminalState] = {
    "complete": "completed",
    "failed": "failed",
    "incomplete": "abandoned",
}
#: What the meter of a child process measures or says to be missing.
_COMPONENTS = ("accelerator_time", "energy", "peak_memory", "processor_time", "wall_time")


def _planned(order: RunOrder, frame_sha256: str, harness: Harness | None) -> Plan:
    return Plan(
        frame_sha256=frame_sha256,
        attempt_id=order.attempt_id,
        command=order.command,
        environment=order.environment,
        bounds=order.bounds,
        expected_files=tuple(f"{FILES}/{path}" for path in order.expected_files),
        need=order.need,
        harness=harness,
    )


def _file_sha256(path: Path) -> str | None:
    """Return the digest of a regular file, or None when there is none."""
    try:
        handle = open_regular_file(path)
    except OSError:
        return None
    if handle is None:
        return None
    with handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def open_ordered_run(folder: Path, order: RunOrder, history: bytes) -> Before:
    """Store the witness of an ordered run before its start, when the cycle waits for the start.

    Parameters
    ----------
    folder : Path
        The folder of the run. It must not exist, and the one above it must.
    order : RunOrder
        What is to be started.
    history : bytes
        The events of the cycle as one JSON array.

    Returns
    -------
    Before
        The stored document, which the event ``start_run`` has to cite. The program may start only
        when its ``shortfalls`` are empty.

    Raises
    ------
    RunError
        ``history_refused`` when an event may not follow the ones before it, ``not_awaited`` when
        the cycle offers no start, ``frame_disagrees`` when the ordered file is not the frozen
        frame, the refusals of :func:`probantia.harnesses.find_harness` and those of
        :func:`probantia.run_folder.open_run`.
    """
    grant = granted(history, "start_run")
    harness = find_harness(order.harness)
    if _file_sha256(order.place(order.frame)) != grant.frame_sha256:
        raise RunError("frame_disagrees", "the ordered file is not the frozen frame")
    return open_run(folder, _planned(order, grant.frame_sha256, harness), order.folders())


@contextmanager
def _held(folder: Path) -> Generator[int]:
    """Hold a run, so that nobody else starts or closes it meanwhile."""
    try:
        descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    except OSError:
        raise RunError("not_a_folder", "the path of the run is no folder") from None
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise RunError("still_running", "another process holds the run") from None
        yield descriptor
    finally:
        os.close(descriptor)


def _opened(folder: Path, order: RunOrder, history: bytes) -> tuple[Before, Grant]:
    """Return the witness of a run that the newest start cites and that the order describes."""
    data = read_document(folder, BEFORE)
    before = parse_before(data)
    grant = granted(history, "finish_run")
    if grant.start_sha256 != hashlib.sha256(data).hexdigest():
        raise RunError("start_not_recorded", "the newest start of the cycle cites another witness")
    same_names = [one.name for one in before.reads] == list(order.folders())
    if not same_names or before.plan != _planned(order, grant.frame_sha256, before.plan.harness):
        raise RunError(
            "order_disagrees", "the order or the frozen frame is not that of the opening"
        )
    return before, grant


def _still_as_opened(folder: Path, before: Before, reads: Mapping[str, Path]) -> None:
    """Refuse a start on another machine, on less than is needed or on other inputs."""
    host = host_offer(folder)
    if (host.architecture, host.kernel) != (before.host.architecture, before.host.kernel):
        raise RunError("host_disagrees", "the run was opened on another machine or kernel")
    lacking = shortfalls(before.plan.need, host)
    if before.shortfalls or lacking:
        words = ", ".join(before.shortfalls or lacking)
        raise RunError("not_admitted", f"the machine does not suffice: {words}")
    for read in before.reads:
        if folder_image(reads[read.name]) != read.image:
            raise RunError("reads_disagree", f"{read.name} has changed since the opening")


def _closed(
    folder: Path, before: Before, after: After, request_sha256: str, reading: Reading
) -> Manifest:
    state = _ENDS[run_state(before, after)]
    spent = Entry(before.plan.attempt_id, state, request_sha256, reading.measured, reading.missing)
    return close_run(folder, spent)


def start_ordered_run(
    folder: Path, order: RunOrder, history: bytes, *, patience: int = _PATIENCE
) -> Manifest:
    """Start the program of an opened run, wait for its end and close the run.

    :class:`~probantia.run_error.RunError` refuses before anything is started: ``not_a_folder``
    or ``no_witness`` when there is no opened run, ``still_running`` when another process has
    it, the refusals of the events, ``start_not_recorded``, ``order_disagrees``,
    ``harness_disagrees``, ``host_disagrees``, ``not_admitted`` and ``reads_disagree`` when
    something is not as it was at the opening, and ``already_started``. Afterwards
    ``unavailable`` when the harness cannot be started or awaited or a document cannot be
    stored. :func:`close_ordered_run` can then close the run.

    Parameters
    ----------
    folder : Path
        The folder that :func:`open_ordered_run` has made.
    order : RunOrder
        The same order.
    history : bytes
        The events of the cycle as one JSON array. The newest ``start_run`` cites the witness in the
        folder.
    patience : int
        How many seconds the harness may go on after the bound of the program. Then it is ended,
        and the end of the program counts as one that nobody saw.

    Returns
    -------
    Manifest
        The document that closes the run.
    """
    with _held(folder) as held:
        before, grant = _opened(folder, order, history)
        return _started(folder, order, before, grant.request_sha256, held, patience)


def _started(
    folder: Path, order: RunOrder, before: Before, request_sha256: str, held: int, patience: int
) -> Manifest:
    """Start the program of a held run that is as its witness says, and close the run."""
    harness = find_harness(order.harness)
    if harness != before.plan.harness:
        raise RunError("harness_disagrees", "the installed harness is not that of the opening")
    reads, output = order.folders(), folder.absolute() / OUTPUT
    _still_as_opened(folder, before, reads)
    try:
        (output / FILES).mkdir()
    except FileExistsError:
        raise RunError("already_started", "the run was started before") from None
    except OSError:
        raise RunError("unavailable", "the working folder cannot be made") from None
    release = None if order.release is None else order.place(order.release)
    call = HarnessCall(
        harness, before.plan, order.place(order.frame), release, output, output / FILES
    )
    ending, code, reading = call_harness(call, patience=patience, held=held, host=order.host)
    after = end_run(folder, reads, ending, code)
    return _closed(folder, before, after, request_sha256, reading)


def is_order_of(order: RunOrder, plan: Plan) -> bool:
    """Say whether an order is the one after which a run was planned.

    Parameters
    ----------
    order : RunOrder
        The order in question.
    plan : Plan
        The plan of a stored run.

    Returns
    -------
    bool
        Whether the plan follows from the order, the frame and the harness of that run.
    """
    return _planned(order, plan.frame_sha256, plan.harness) == plan


def planned_replay(plan: Plan) -> Plan:
    """Return the plan under which a run is repeated: the same but for the name of the attempt."""
    return replace(plan, attempt_id=f"{plan.attempt_id}.replay")


def repeat_ordered_run(
    folder: Path, order: RunOrder, first: Before, request_sha256: str, *, patience: int = _PATIENCE
) -> Manifest:
    """Run the program of a stored run once more, in a folder of its own.

    The plan is that of the first run but for the name of the attempt, which ends with ``.replay``.
    The harness and every folder that the program reads have to be as they were. The cycle is not
    asked whether it waits for a run: a replay is an act of its own, and whoever takes it asks.

    Parameters
    ----------
    folder : Path
        The folder of the replay. It must not exist, and the one above it must.
    order : RunOrder
        The order of the first run.
    first : Before
        The witness of the first run.
    request_sha256 : str
        The digest of the request under which the first run was started; what the replay used is
        accounted under it as well.
    patience : int
        How many seconds the harness may go on after the bound of the program.

    Returns
    -------
    Manifest
        The document that closes the replay.

    Raises
    ------
    RunError
        ``order_disagrees`` when the order is not that of the first run, ``reads_disagree`` when a
        folder that the program reads is not as it was, and the refusals of
        :func:`start_ordered_run` that concern the harness, the machine and the folder.
    """
    if not is_order_of(order, first.plan):
        raise RunError("order_disagrees", "the order is not that of the first run")
    before = open_run(folder, planned_replay(first.plan), order.folders())
    if before.reads != first.reads:
        raise RunError("reads_disagree", "a folder that the program reads has changed")
    with _held(folder) as held:
        return _started(folder, order, before, request_sha256, held, patience)


def close_ordered_run(folder: Path, order: RunOrder, history: bytes) -> Manifest:
    """Close a run whose launcher ended before it had closed it.

    What the launcher has stored stays. When it has not stored an end, the program counts as not
    started if its working folder was never made, and otherwise as one whose end nobody saw. What
    the attempt used is then not known.

    :class:`~probantia.run_error.RunError` refuses with ``still_running`` as long as the launcher
    or its harness lives, with ``already_recorded`` when the run is closed, and for the reasons of
    :func:`start_ordered_run` that concern the folder, the events and the order.

    Parameters
    ----------
    folder : Path
        The folder that :func:`open_ordered_run` has made.
    order : RunOrder
        The same order.
    history : bytes
        The events of the cycle as one JSON array. The newest ``start_run`` cites the witness in the
        folder.

    Returns
    -------
    Manifest
        The document that closes the run.
    """
    with _held(folder):
        before, grant = _opened(folder, order, history)
        if (folder / AFTER).exists():
            after = parse_after(read_document(folder, AFTER))
        else:
            begun = (folder / OUTPUT / FILES).exists()
            after = end_run(folder, order.folders(), "unobserved" if begun else "not_started")
        if (folder / SPEND).exists():
            return close_run(folder, parse_entry(read_document(folder, SPEND)))
        unknown = tuple(Missing(name, order.host, "not_collected") for name in _COMPONENTS)
        return _closed(folder, before, after, grant.request_sha256, Reading((), unknown))


def finish_records(manifest: Manifest) -> tuple[Citation, ...]:
    """Return the records that the event ``finish_run`` cites for the end of a run.

    Parameters
    ----------
    manifest : Manifest
        The document that closes the run. Its ``state`` is the outcome of the event.

    Returns
    -------
    tuple[Citation, ...]
        The digests, in the order in which an event lists them.
    """
    digests: dict[Evidence, str] = {
        "final_image_witness": manifest.after_sha256,
        "run_manifest": record_sha256(manifest),
        "spend_entry": manifest.spend_entry_sha256,
    }
    [outcome] = [one for one in ACTS["finish_run"].outcomes if one.name == manifest.state]
    return tuple(Citation(kind, digests[kind]) for kind in sorted(outcome.cites))
