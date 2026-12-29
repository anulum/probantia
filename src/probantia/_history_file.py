# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — reading a history file
"""Read the bytes of a history from a regular file."""

from __future__ import annotations

from pathlib import Path

from probantia._regular_files import open_regular_file
from probantia.event_json import MAX_HISTORY_BYTES
from probantia.events import EventError


def read_history_file(path: Path) -> bytes:
    """Read at most one byte more than a history may have.

    A symbolic link, a folder, a pipe, a socket or a device is refused with ``not_regular_file``.
    A file that cannot be opened or read raises ``OSError``. The reader of the events refuses what
    is too long.
    """
    handle = open_regular_file(path)
    if handle is None:
        raise EventError("not_regular_file", "the path is no regular file")
    with handle:
        return handle.read(MAX_HISTORY_BYTES + 1)
