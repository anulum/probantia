# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — record of a run in a folder
"""Write down a run in a folder of its own: before the program starts, after its end, and closed.

:func:`open_run` makes the folder and stores what is to run, the images of what the program reads
and what the machine offers. The caller then starts the program, which leaves its files in the
folder ``output``. :func:`end_run` stores how it ended and what it left, and :func:`close_run` what
it used and the manifest. Nothing here starts a program.

A document appears whole or not at all and replaces nothing. A run that broke off can be ended with
the ending ``unobserved``, and is then incomplete.

Examples
--------
>>> import tempfile
>>> from probantia.run_record import Bounds, Need
>>> from probantia.spend_entry import Missing
>>> plan = Plan("0" * 64, "run-1", ("/bin/true",), (), Bounds(60, 0), (), Need(1, 0, 0, True))
>>> with tempfile.TemporaryDirectory() as name:
...     run = Path(name, "run-1")
...     before = open_run(run, plan, {})
...     after = end_run(run, {}, "exited", 0)
...     entry = Entry("run-1", "completed", "0" * 64, (), (Missing("cost", "a", "no_meter"),))
...     close_run(run, entry).state
'complete'
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from probantia._new_files import synchronise
from probantia._run_store import (
    AFTER,
    BEFORE,
    MANIFEST,
    OUTPUT,
    SPEND,
    image_or_refusal,
    read_document,
    spend_agrees,
    store_document,
)
from probantia.folder_image import folder_image, image_differences
from probantia.run_error import RunError
from probantia.run_host import host_offer
from probantia.run_json import parse_after, parse_before, record_bytes
from probantia.run_record import (
    After,
    Before,
    Ending,
    Manifest,
    Plan,
    ReadAfter,
    ReadFolder,
    Unreadable,
    run_state,
    shortfalls,
)
from probantia.spend_entry import Entry
from probantia.spend_record import entry_bytes

__all__ = ["close_run", "end_run", "open_run"]


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def open_run(folder: Path, plan: Plan, reads: Mapping[str, Path]) -> Before:
    """Make the folder of a run and store what is known before the program starts.

    Parameters
    ----------
    folder : Path
        The folder of the run. It must not exist, and the one above it must.
    plan : Plan
        What is to run.
    reads : Mapping[str, Path]
        The folders that the program reads, each under a short name of lowercase letters, digits
        and hyphens.

    Returns
    -------
    Before
        The stored document. The program may start only when its ``shortfalls`` are empty.

    Raises
    ------
    RunError
        ``already_recorded`` when the folder exists. ``unavailable`` when it cannot be made or the
        machine cannot be read. The refusals of :func:`probantia.folder_image.folder_image` for the
        folders that the program reads, and those of :func:`probantia.run_json.parse_before` for a
        plan that is not of the form. Nothing is left behind by any of them, except by an
        ``unavailable`` while the document is stored.
    """
    images = tuple(ReadFolder(name, folder_image(reads[name])) for name in sorted(reads))
    host = host_offer(folder.parent)
    before = Before(_now(), plan, images, host, shortfalls(plan.need, host))
    data = record_bytes(before)
    parse_before(data)
    try:
        folder.mkdir()
        (folder / OUTPUT).mkdir()
        synchronise(folder.parent)
    except FileExistsError:
        raise RunError("already_recorded", "the folder of the run exists") from None
    except OSError:
        raise RunError("unavailable", "the folder of the run cannot be made") from None
    store_document(folder, BEFORE, data)
    return before


def _read_after(before: ReadFolder, reads: Mapping[str, Path]) -> ReadAfter:
    image = image_or_refusal(reads[before.name])
    if isinstance(image, Unreadable):
        return ReadAfter(before.name, image)
    return ReadAfter(before.name, image_differences(before.image, image))


def end_run(
    folder: Path, reads: Mapping[str, Path], ending: Ending, code: int | None = None
) -> After:
    """Store how the program ended, what it left and what became of the folders that it read.

    Parameters
    ----------
    folder : Path
        The folder of the run.
    reads : Mapping[str, Path]
        The folders of :func:`open_run` under the same names.
    ending : Ending
        How the program ended; ``not_started`` when it never began, and ``unobserved`` when
        nobody saw the end.
    code : int | None
        The exit code for ``exited`` and the number of the signal for ``signalled``.

    Returns
    -------
    After
        The stored document.

    Raises
    ------
    RunError
        ``no_witness`` when nothing was stored before the start, ``not_admitted`` when the machine
        did not suffice, ``reads_disagree`` when the names are not those of the start,
        ``already_recorded`` when an end is stored already, ``unavailable`` when a file cannot be
        read or stored, and the refusals of the readers in :mod:`probantia.run_json`.
    """
    data = read_document(folder, BEFORE)
    before = parse_before(data)
    if before.shortfalls:
        raise RunError("not_admitted", "the machine did not suffice, so nothing was to start")
    if {one.name for one in before.reads} != set(reads):
        raise RunError("reads_disagree", "the folders are not those of the start")
    found = tuple(_read_after(one, reads) for one in before.reads)
    after = After(_sha256(data), _now(), ending, code, image_or_refusal(folder / OUTPUT), found)
    stored = record_bytes(after)
    parse_after(stored)
    store_document(folder, AFTER, stored)
    return after


def close_run(folder: Path, spend: Entry) -> Manifest:
    """Store what the attempt used and the manifest that closes the run.

    Parameters
    ----------
    folder : Path
        The folder of the run.
    spend : Entry
        What the attempt used, or why that is missing. It names the same attempt, and it is
        ``completed`` exactly when the run is complete.

    Returns
    -------
    Manifest
        The stored document. Its digest is to be kept elsewhere, because whoever can write into the
        folder can replace the whole run.

    Raises
    ------
    RunError
        ``no_witness`` when an earlier document is missing, ``spend_disagrees`` when the entry
        belongs to another attempt or another end, ``already_recorded`` when the run has another
        entry or manifest, ``unavailable`` when a file cannot be read or stored, and the refusals of
        the readers in :mod:`probantia.run_json`.
    """
    first, second = read_document(folder, BEFORE), read_document(folder, AFTER)
    before, after = parse_before(first), parse_after(second)
    state = run_state(before, after)
    if not spend_agrees(spend, before, state):
        raise RunError("spend_disagrees", "the entry is of another attempt or another end")
    entry = entry_bytes(spend)
    try:
        store_document(folder, SPEND, entry)
    except RunError:
        # A crash between the two documents leaves the entry, and the same call may then go on.
        if read_document(folder, SPEND) != entry:
            raise
    manifest = Manifest(_sha256(first), _sha256(second), _sha256(entry), _now(), state)
    store_document(folder, MANIFEST, record_bytes(manifest))
    return manifest
