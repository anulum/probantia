# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — opening of regular files
"""Open a file from outside only when it is a regular file."""

from __future__ import annotations

import errno
import os
import stat
from io import BufferedReader
from pathlib import Path, PurePosixPath

_FOLDER = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC


def open_regular_file(path: Path | str, *, above: int | None = None) -> BufferedReader | None:
    """Open a regular file for reading.

    The answer is ``None`` for a symbolic link, a folder, a pipe, a socket or a device, and nothing
    waits for a pipe. A path that cannot be opened raises ``OSError``. A relative path begins at the
    open folder ``above`` when one is given.
    """
    try:
        descriptor = os.open(
            path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=above
        )
    except OSError as error:
        if error.errno in (errno.ELOOP, errno.ENXIO):  # a symbolic link or a socket
            return None
        raise
    if stat.S_ISREG(os.fstat(descriptor).st_mode):
        return os.fdopen(descriptor, "rb")
    os.close(descriptor)
    return None


def open_below(folder: Path, path: PurePosixPath) -> BufferedReader | None:
    """Open a regular file below a folder without following a link on the way.

    The path has at least one part and none that leads upwards. The answer is ``None`` as for
    :func:`open_regular_file`, and also when a part before the last is no folder.
    """
    *between, name = path.parts
    descriptor = os.open(folder, _FOLDER)
    try:
        for part in between:
            deeper = os.open(part, _FOLDER | os.O_NOFOLLOW, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = deeper
        return open_regular_file(name, above=descriptor)
    except NotADirectoryError:  # a link is no folder either
        return None
    finally:
        os.close(descriptor)
