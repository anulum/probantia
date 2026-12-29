# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — documents of a run as JSON
"""Write the documents of a run as strict JSON, read them back and name each by its SHA-256.

All three have the schema ``probantia.run_record.v1``, and their member ``record`` says which one it
is. Each has exactly one form: the canonical bytes. A reader refuses any other bytes, so the digest
of the file is the digest of the document.

Examples
--------
>>> manifest = Manifest("0" * 64, "1" * 64, "2" * 64, "2026-12-27T12:00:00Z", "complete")
>>> parse_manifest(record_bytes(manifest)) == manifest
True
>>> parse_manifest(record_bytes(manifest) + b" ")
Traceback (most recent call last):
...
probantia.run_error.RunError: not_canonical: the document is not in its one form
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import fields

from probantia._closed_object import Members, digest, number, plain, utc_second
from probantia._run_form import (
    IDENTIFIER,
    LABEL,
    PATH,
    SOME_TEXT,
    SYSTEM_WORD,
    bounds,
    command,
    flag,
    listed,
    need,
    ordered,
    paths,
    size,
    text,
    variables,
)
from probantia._strict_json import (
    JsonValue,
    StrictJsonError,
    canonical_bytes,
    parse_strict,
)
from probantia.events import EventError
from probantia.folder_image import DIFFERENCE_KINDS, FolderImage, ImageDifference, ImageFile
from probantia.run_error import RunError
from probantia.run_record import (
    CODES,
    ENDINGS,
    RUN_STATES,
    SHORTFALLS,
    UNREADABLE_CODES,
    After,
    Before,
    Ending,
    Harness,
    Host,
    Manifest,
    Plan,
    ReadAfter,
    ReadFolder,
    Unreadable,
    shortfalls,
)

__all__ = [
    "parse_after",
    "parse_before",
    "parse_manifest",
    "record_bytes",
    "record_sha256",
]

type RunRecord = Before | After | Manifest

#: The name of the form in which the documents of a run are stored.
RUN_SCHEMA_ID = "probantia.run_record.v1"
#: The most bytes that a document may have.
MAX_DOCUMENT_BYTES = 16 * 1024 * 1024
_KINDS = {
    Before: "pre_execution_witness",
    After: "final_image_witness",
    Manifest: "run_manifest",
}


def _file(value: JsonValue, where: str) -> ImageFile:
    members = Members(value, where)
    file = ImageFile(
        members.part("name", text(PATH)),
        size(members, "size"),
        members.part("sha256", digest),
        members.part("executable", flag),
    )
    members.close()
    return file


def _image(value: JsonValue, where: str) -> FolderImage:
    members = Members(value, where)
    folders = members.part("folders", paths)
    files = members.part("files", ordered(_file, lambda file: file.name))
    members.close()
    names = {file.name for file in files}
    above = {path.rpartition("/")[0] for path in (*folders, *names)} - {""}
    if not above.issubset(folders) or not names.isdisjoint(folders):
        raise EventError("invalid_value", f"{where} is no tree of folders and files")
    return FolderImage(folders, files)


def _host(value: JsonValue, where: str) -> Host:
    members = Members(value, where)
    host = Host(
        members.part("architecture", text(SYSTEM_WORD)),
        members.part("kernel", text(SYSTEM_WORD)),
        size(members, "processors"),
        size(members, "memory_bytes"),
        size(members, "free_bytes"),
        members.part("root_filesystem", flag),
    )
    members.close()
    return host


def _harness(value: JsonValue, where: str) -> Harness | None:
    if value is None:
        return None
    members = Members(value, where)
    harness = Harness(
        members.part("name", text(SYSTEM_WORD)),
        members.part("package", text(SYSTEM_WORD)),
        members.part("version", text(SYSTEM_WORD)),
        members.part("target", text(SYSTEM_WORD)),
    )
    members.close()
    return harness


def _plan(value: JsonValue, where: str) -> Plan:
    members = Members(value, where)
    plan = Plan(
        members.part("frame_sha256", digest),
        members.part("attempt_id", text(IDENTIFIER)),
        members.part("command", command),
        members.part("environment", variables),
        members.part("bounds", bounds),
        members.part("expected_files", paths),
        members.part("need", need),
        members.part("harness", _harness),
    )
    members.close()
    return plan


def _read_folder(value: JsonValue, where: str) -> ReadFolder:
    members = Members(value, where)
    folder = ReadFolder(members.part("name", text(LABEL)), members.part("image", _image))
    members.close()
    return folder


def _word[T: str](options: tuple[T, ...]) -> Callable[[JsonValue, str], T]:
    def word(value: JsonValue, where: str) -> T:
        for option in options:
            if value == option:
                return option
        raise EventError("invalid_value", f"{where} is not a known word")

    return word


def _before(members: Members) -> Before:
    before = Before(
        members.part("recorded_utc", utc_second),
        members.part("plan", _plan),
        members.part("reads", ordered(_read_folder, lambda folder: folder.name)),
        members.part("host", _host),
        members.part("shortfalls", listed(_word(SHORTFALLS))),
    )
    if before.shortfalls != shortfalls(before.plan.need, before.host):
        raise EventError("invalid_value", "shortfalls do not follow from the need and the host")
    return before


def _unreadable(value: JsonValue, where: str) -> Unreadable:
    members = Members(value, where)
    refusal = Unreadable(
        members.choice("code", UNREADABLE_CODES), members.part("detail", text(SOME_TEXT))
    )
    members.close()
    return refusal


def _difference(value: JsonValue, where: str) -> ImageDifference:
    members = Members(value, where)
    difference = ImageDifference(
        members.part("path", text(PATH)), members.choice("kind", DIFFERENCE_KINDS)
    )
    members.close()
    return difference


_differences = ordered(_difference, lambda difference: difference.path)


def _read_after(value: JsonValue, where: str) -> ReadAfter:
    members = Members(value, where)
    name = members.part("name", text(LABEL))
    found = members.part(
        "differences",
        lambda item, at: (
            _unreadable(item, at) if isinstance(item, dict) else _differences(item, at)
        ),
    )
    members.close()
    return ReadAfter(name, found)


def _output(value: JsonValue, where: str) -> FolderImage | Unreadable:
    if isinstance(value, dict) and "code" in value:
        return _unreadable(value, where)
    return _image(value, where)


def _after(members: Members) -> After:
    ending: Ending = members.choice("ending", ENDINGS)
    limits = CODES.get(ending)

    def code(value: JsonValue, where: str) -> int | None:
        if limits is not None:
            return number(value, where, *limits)
        if value is not None:
            raise EventError("invalid_value", f"{where} does not belong to the ending")
        return None

    return After(
        members.part("before_sha256", digest),
        members.part("recorded_utc", utc_second),
        ending,
        members.part("code", code),
        members.part("output", _output),
        members.part("reads", ordered(_read_after, lambda folder: folder.name)),
    )


def _manifest(members: Members) -> Manifest:
    return Manifest(
        members.part("before_sha256", digest),
        members.part("after_sha256", digest),
        members.part("spend_entry_sha256", digest),
        members.part("recorded_utc", utc_second),
        members.choice("state", RUN_STATES),
    )


def _parsed[T: RunRecord](data: bytes, kind: type[T], read: Callable[[Members], T]) -> T:
    try:
        members = Members(parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES), "document")
        for name, word in (("schema_id", RUN_SCHEMA_ID), ("record", _KINDS[kind])):
            if members.part(name, lambda value, _: value) != word:
                raise EventError("wrong_schema", f"document.{name} is not {word}")
        record = read(members)
        members.close()
    except (EventError, StrictJsonError) as error:
        raise RunError(error.code, error.detail) from None
    if record_bytes(record) != data:
        raise RunError("not_canonical", "the document is not in its one form")
    return record


def parse_before(data: bytes) -> Before:
    """Read the document that is written before the program starts.

    :class:`~probantia.run_error.RunError` refuses bytes that are not the one form of such a
    document.

    Parameters
    ----------
    data : bytes
        The bytes of the document, at most ``MAX_DOCUMENT_BYTES``.

    Returns
    -------
    Before
        The document.
    """
    return _parsed(data, Before, _before)


def parse_after(data: bytes) -> After:
    """Read the document that is written when the program has ended.

    :class:`~probantia.run_error.RunError` refuses bytes that are not the one form of such a
    document.

    Parameters
    ----------
    data : bytes
        The bytes of the document, at most ``MAX_DOCUMENT_BYTES``.

    Returns
    -------
    After
        The document.
    """
    return _parsed(data, After, _after)


def parse_manifest(data: bytes) -> Manifest:
    """Read the document that closes a run.

    :class:`~probantia.run_error.RunError` refuses bytes that are not the one form of such a
    document.

    Parameters
    ----------
    data : bytes
        The bytes of the document, at most ``MAX_DOCUMENT_BYTES``.

    Returns
    -------
    Manifest
        The document.
    """
    return _parsed(data, Manifest, _manifest)


def record_bytes(record: RunRecord) -> bytes:
    """Return the one form of a document.

    Parameters
    ----------
    record : RunRecord
        One of the three documents.

    Returns
    -------
    bytes
        Its RFC 8785 bytes, without a line feed at the end.
    """
    head: dict[str, JsonValue] = {"schema_id": RUN_SCHEMA_ID, "record": _KINDS[type(record)]}
    members = {field.name: plain(getattr(record, field.name)) for field in fields(record)}
    return canonical_bytes({**head, **members})


def record_sha256(record: RunRecord) -> str:
    """Return the identity of a document.

    Parameters
    ----------
    record : RunRecord
        One of the three documents.

    Returns
    -------
    str
        The SHA-256 of its one form, in lowercase hexadecimal.
    """
    return hashlib.sha256(record_bytes(record)).hexdigest()
