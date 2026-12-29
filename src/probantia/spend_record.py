# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — entries and ledgers as documents with a digest
"""Read and write entries and ledgers as strict JSON, and name each by its SHA-256.

Both documents have the schema ``probantia.spend_entry.v1``, and their member ``record`` says which
one it is. An entry in a ledger is a whole entry document, so it has the same digest there and
alone. Their arrays are sets: two documents that differ only in the order or the layout of the
same statements have one digest. The bytes of a file are another matter, and a reader who keeps
them names them by their own digest.

Examples
--------
>>> from probantia.spend_entry import Entry, Missing
>>> entry = Entry("run-7", "abandoned", "0" * 64, (), (Missing("cost", "invoice", "no_record"),))
>>> parse_entry(entry_bytes(entry)) == entry
True
>>> parse_entry(b"[]")
Traceback (most recent call last):
...
probantia.spend_error.SpendError: wrong_type: entry must be an object
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from probantia._spend_files import open_regular
from probantia._spend_form import read_entry, read_ledger, set_bytes
from probantia._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia.spend_entry import Entry
from probantia.spend_error import SpendError
from probantia.spend_ledger import Ledger

__all__ = [
    "entry_bytes",
    "entry_sha256",
    "ledger_bytes",
    "ledger_sha256",
    "parse_entry",
    "parse_ledger",
    "read_ledger_file",
]

#: The most bytes that a document may have.
MAX_DOCUMENT_BYTES = 16 * 1024 * 1024


def _value(data: bytes) -> JsonValue:
    try:
        return parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES)
    except StrictJsonError as error:
        raise SpendError(error.code, error.detail) from None


def parse_entry(data: bytes) -> Entry:
    """Read one entry document.

    :class:`~probantia.spend_error.SpendError` refuses bytes that are no strict JSON of at most
    ``MAX_DOCUMENT_BYTES`` bytes, and a value that is no entry.

    Parameters
    ----------
    data : bytes
        The bytes of the document.

    Returns
    -------
    Entry
        The entry.
    """
    return read_entry(_value(data), "entry")


def parse_ledger(data: bytes) -> Ledger:
    """Read one ledger document.

    :class:`~probantia.spend_error.SpendError` refuses bytes that are no strict JSON of at most
    ``MAX_DOCUMENT_BYTES`` bytes, and a value that is no ledger.

    Parameters
    ----------
    data : bytes
        The bytes of the document.

    Returns
    -------
    Ledger
        The ledger. Whether its entries and its statement agree is another question, which
        :func:`probantia.spend.findings` answers.
    """
    return read_ledger(_value(data), "ledger")


def entry_bytes(entry: Entry) -> bytes:
    """Return the canonical bytes of an entry.

    Parameters
    ----------
    entry : Entry
        The entry.

    Returns
    -------
    bytes
        RFC 8785 bytes in which each set is in the order of the canonical bytes of its members.
    """
    return set_bytes(entry)


def ledger_bytes(ledger: Ledger) -> bytes:
    """Return the canonical bytes of a ledger.

    Parameters
    ----------
    ledger : Ledger
        The ledger.

    Returns
    -------
    bytes
        RFC 8785 bytes in which each set is in the order of the canonical bytes of its members.
    """
    return set_bytes(ledger)


def entry_sha256(entry: Entry) -> str:
    """Return the identity of an entry.

    Parameters
    ----------
    entry : Entry
        The entry.

    Returns
    -------
    str
        The SHA-256 of its canonical bytes, in lowercase hexadecimal.
    """
    return hashlib.sha256(set_bytes(entry)).hexdigest()


def ledger_sha256(ledger: Ledger) -> str:
    """Return the identity of a ledger.

    Parameters
    ----------
    ledger : Ledger
        The ledger.

    Returns
    -------
    str
        The SHA-256 of its canonical bytes, in lowercase hexadecimal.
    """
    return hashlib.sha256(set_bytes(ledger)).hexdigest()


def read_ledger_file(path: Path) -> tuple[Ledger, str]:
    """Read a ledger from a file.

    Parameters
    ----------
    path : Path
        A regular file. A symbolic link is refused.

    Returns
    -------
    tuple[Ledger, str]
        The ledger and the SHA-256 of the bytes of the file.

    Raises
    ------
    SpendError
        ``file_unavailable`` or ``not_regular_file`` for the path, and the refusals of
        :func:`parse_ledger` for the content.
    """
    with open_regular(path) as handle:
        try:
            data = handle.read(MAX_DOCUMENT_BYTES + 1)
        except OSError:
            raise SpendError("file_unavailable", "the file cannot be read") from None
    return parse_ledger(data), hashlib.sha256(data).hexdigest()
