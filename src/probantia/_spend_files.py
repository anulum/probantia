# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — files of the spend accounting
"""Open a ledger or a source, with the refusals of the spend accounting."""

from __future__ import annotations

from io import BufferedReader
from pathlib import Path

from probantia._regular_files import open_regular_file
from probantia.spend_error import SpendError


def open_regular(path: Path) -> BufferedReader:
    """Open a regular file for reading.

    A symbolic link, a folder, a pipe, a socket or a device is refused with ``not_regular_file``,
    and a file that cannot be opened with ``file_unavailable``.
    """
    try:
        handle = open_regular_file(path)
    except OSError:
        raise SpendError("file_unavailable", "the file cannot be opened") from None
    if handle is None:
        raise SpendError("not_regular_file", "the path is no regular file")
    return handle
