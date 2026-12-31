# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — new files that appear whole or not at all
"""Store a file under a new name, whole or not at all, and never replace one."""

from __future__ import annotations

import os
from pathlib import Path

_FOLDER = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC


def synchronise(folder: Path) -> None:
    """Bring the names in a folder to the disk."""
    descriptor = os.open(folder, _FOLDER)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def store_new_file(folder: Path, name: str, data: bytes) -> None:
    """Store bytes under a new name in a folder.

    The bytes are written and synchronised in a file that has no name yet. A link then gives it the
    name, which raises ``FileExistsError`` when the name is taken. Whatever stops the program
    before leaves nothing. A folder that takes no file raises another ``OSError``.
    """
    descriptor = os.open(folder, _FOLDER)
    try:
        unnamed = os.open(".", os.O_WRONLY | os.O_TMPFILE | os.O_CLOEXEC, 0o666, dir_fd=descriptor)
        with os.fdopen(unnamed, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            source = f"/proc/self/fd/{handle.fileno()}"
            os.link(source, name, dst_dir_fd=descriptor, follow_symlinks=True)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
