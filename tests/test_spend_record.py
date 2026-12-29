# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — spend documents, their digest and their files
"""Check the bytes, the digest and the files of the spend documents."""

from __future__ import annotations

import hashlib
import json
import os
import socket
from pathlib import Path
from typing import Any

import pytest

from probantia.spend_error import SpendError
from probantia.spend_record import (
    MAX_DOCUMENT_BYTES,
    entry_bytes,
    entry_sha256,
    ledger_bytes,
    ledger_sha256,
    parse_entry,
    parse_ledger,
    read_ledger_file,
)
from spend_documents import FULL, entry, ledger, measured

SMALL = {
    **entry("run-7", "failed", "0"),
    "measured": [measured("wall_time", "0.25", "second")],
    "missing": [],
}
SMALL_BYTES = (
    b'{"attempt_id":"run-7","measured":[{"component":"wall_time","interval":{"ended_utc":'
    b'"2026-12-27T10:00:00Z","started_utc":"2026-12-27T09:00:00Z"},"method":"invoice_line",'
    b'"quantity":"0.25","source":"host-a","unit":"second"}],"missing":[],"record":"entry",'
    b'"request_sha256":"' + SMALL["request_sha256"].encode() + b'",'
    b'"schema_id":"probantia.spend_entry.v1","terminal_state":"failed"}'
)


def _reversed(value: Any) -> Any:
    """Return a document in which every array and every object has the opposite order."""
    if isinstance(value, dict):
        return {name: _reversed(value[name]) for name in reversed(value)}
    return [_reversed(item) for item in reversed(value)] if isinstance(value, list) else value


def test_an_entry_has_one_canonical_form() -> None:
    """Write the entry as the bytes that are fixed here, and name it by their SHA-256."""
    found = parse_entry(json.dumps(SMALL, indent=3).encode())
    assert entry_bytes(found) == SMALL_BYTES
    assert entry_sha256(found) == hashlib.sha256(SMALL_BYTES).hexdigest()
    assert parse_entry(SMALL_BYTES) == found


@pytest.mark.parametrize("document", [FULL, ledger(), ledger(statement=None)])
def test_the_order_of_the_statements_does_not_change_the_digest(document: dict[str, Any]) -> None:
    """Give one digest to every order of the same statements, and another one to others."""
    first = parse_ledger(json.dumps(document).encode())
    second = parse_ledger(json.dumps(_reversed(document)).encode())
    assert ledger_bytes(first) == ledger_bytes(second)
    assert ledger_sha256(first) == hashlib.sha256(ledger_bytes(first)).hexdigest()
    assert ledger_bytes(parse_ledger(ledger_bytes(first))) == ledger_bytes(first)
    other = parse_ledger(json.dumps({**document, "budget": []}).encode())
    assert ledger_sha256(other) != ledger_sha256(first)


def test_an_entry_has_the_same_digest_in_a_ledger() -> None:
    """Name an entry alike whether it stands alone or in a ledger."""
    alone = parse_entry(json.dumps(FULL["entries"][0]).encode())
    inside = {entry_sha256(item) for item in parse_ledger(json.dumps(FULL).encode()).entries}
    assert entry_sha256(alone) in inside


@pytest.mark.parametrize(
    ("data", "refusal"),
    [
        (b'{"record":"entry","record":"entry"}', "duplicate_key: an object repeats a key"),
        (b"{", "not_json: the document is not one JSON value"),
        (b"[NaN]", "non_finite_number: NaN and infinities are not JSON numbers"),
        (b'{"a":0.5}', "float_not_allowed: exact non-integers travel as decimal strings"),
        (b"null", "wrong_type: %s must be an object"),
    ],
)
def test_strict_json_comes_first(data: bytes, refusal: str) -> None:
    """Refuse what is no strict JSON with the code of its fault."""
    for parse, name in ((parse_entry, "entry"), (parse_ledger, "ledger")):
        with pytest.raises(SpendError) as caught:
            parse(data)
        assert str(caught.value) == refusal.replace("%s", name)


def test_a_file_has_its_own_digest(tmp_path: Path) -> None:
    """Return the ledger of a file and the digest of its bytes, whatever their layout is."""
    path = tmp_path / "ledger.json"
    data = json.dumps(FULL, indent=2).encode()
    path.write_bytes(data)
    found, digest = read_ledger_file(path)
    assert digest == hashlib.sha256(data).hexdigest() != ledger_sha256(found)
    path.write_bytes(data + b" " * (MAX_DOCUMENT_BYTES - len(data)))
    assert read_ledger_file(path)[0] == found
    with path.open("ab") as stream:
        stream.write(b" ")
    with pytest.raises(SpendError) as caught:
        read_ledger_file(path)
    assert caught.value.code == "document_too_large"


def test_only_a_regular_file_is_read(tmp_path: Path) -> None:
    """Refuse a link, a folder, a pipe and a socket at once, and a file that is not there."""
    (tmp_path / "ledger.json").write_bytes(json.dumps(FULL).encode())
    (tmp_path / "link").symlink_to("ledger.json")
    os.mkfifo(tmp_path / "pipe")
    (tmp_path / "folder").mkdir()
    before = len(os.listdir("/proc/self/fd"))
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(os.path.relpath(tmp_path / "socket"))
        for name in ("link", "pipe", "folder", "socket"):
            with pytest.raises(SpendError) as caught:
                read_ledger_file(tmp_path / name)
            assert str(caught.value) == "not_regular_file: the path is no regular file"
    with pytest.raises(SpendError) as caught:
        read_ledger_file(tmp_path / "absent")
    assert str(caught.value) == "file_unavailable: the file cannot be opened"
    assert len(os.listdir("/proc/self/fd")) == before


def test_a_file_that_fails_while_it_is_read_is_unavailable() -> None:
    """Report a regular file whose first bytes cannot be read."""
    with pytest.raises(SpendError) as caught:
        read_ledger_file(Path("/proc/self/mem"))
    assert str(caught.value) == "file_unavailable: the file cannot be read"
