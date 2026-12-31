# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — files of a stored run
"""Name the files of a stored run, read them, and store each once and whole."""

from __future__ import annotations

from pathlib import Path

from probantia._new_files import store_new_file
from probantia._regular_files import open_regular_file
from probantia.folder_image import FolderImage, folder_image
from probantia.run_error import RunError
from probantia.run_json import MAX_DOCUMENT_BYTES
from probantia.run_record import Before, RunState, Unreadable
from probantia.spend_entry import Entry

BEFORE = "before.json"
OUTPUT = "output"
AFTER = "after.json"
SPEND = "spend.json"
MANIFEST = "manifest.json"
#: The documents of a run in the order in which they are written.
DOCUMENTS = (BEFORE, AFTER, SPEND, MANIFEST)


def image_or_refusal(folder: Path) -> FolderImage | Unreadable:
    """Return the image of a folder, or why it has none."""
    try:
        return folder_image(folder)
    except RunError as error:
        return Unreadable(error.code, error.detail)


def read_document(folder: Path, name: str) -> bytes:
    """Return the bytes of one document, at most one more than a document may have."""
    try:
        handle = open_regular_file(folder / name)
        if handle is None:
            raise RunError("not_regular_file", f"{name} is no regular file")
        with handle:
            return handle.read(MAX_DOCUMENT_BYTES + 1)
    except FileNotFoundError:
        raise RunError("no_witness", f"the run has no {name}") from None
    except OSError:
        raise RunError("unavailable", f"{name} cannot be read") from None


def store_document(folder: Path, name: str, data: bytes) -> None:
    """Store a document under a new name, whole or not at all."""
    try:
        store_new_file(folder, name, data)
    except FileExistsError:
        raise RunError("already_recorded", f"the run already has {name}") from None
    except OSError:
        raise RunError("unavailable", f"{name} cannot be stored") from None


def spend_agrees(spend: Entry, before: Before, state: RunState) -> bool:
    """Say whether an entry is of the attempt of a run and of its end."""
    same_end = (spend.terminal_state == "completed") == (state == "complete")
    return spend.attempt_id == before.plan.attempt_id and same_end
