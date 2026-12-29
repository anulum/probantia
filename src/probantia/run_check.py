# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — check of a stored run
"""Check a stored run against its own documents, without executing anything.

A run is sound when its documents have their one form, name each other by their digests, agree with
one another, and when the output is what the second document says. Everything else is a finding.

A folder cannot prove more than that. Whoever can write into it can replace a whole run by another
sound one, or take the last documents away. Both show only when the digest of the manifest was kept
elsewhere and is given to :func:`check_run`. The folders that the program read are not in the run,
so their images are not compared again.

Examples
--------
>>> import tempfile
>>> with tempfile.TemporaryDirectory() as name:
...     check_run(Path(name)).status
'unfinished'
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Callable, Generator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from probantia._run_store import (
    AFTER,
    BEFORE,
    DOCUMENTS,
    MANIFEST,
    OUTPUT,
    SPEND,
    image_or_refusal,
    read_document,
    spend_agrees,
)
from probantia.folder_image import DifferenceKind, FolderImage, image_differences
from probantia.run_error import RunError, RunErrorCode
from probantia.run_json import parse_after, parse_before, parse_manifest
from probantia.run_record import After, Before, Manifest, run_state
from probantia.spend_entry import Entry
from probantia.spend_error import SpendError
from probantia.spend_record import entry_bytes, parse_entry

__all__ = ["RunCheck", "RunFinding", "check_run"]

type CheckStatus = Literal["sound", "not_admitted", "unfinished", "altered"]
type FindingCode = RunErrorCode | DifferenceKind | Literal["state_disagrees", "wrong_digest"]


@dataclass(frozen=True, slots=True)
class RunFinding:
    """One thing in a stored run that does not agree.

    Attributes
    ----------
    path : str
        The file or the folder, by its path in the folder of the run.
    code : FindingCode
        What is wrong with it.
    detail : str
        The place and the rule, or nothing when the code says it all.
    """

    path: str
    code: FindingCode
    detail: str = ""


@dataclass(frozen=True, slots=True)
class RunCheck:
    """What a stored run shows.

    Attributes
    ----------
    status : CheckStatus
        ``altered`` when there is a finding. Otherwise ``sound`` for a closed run, ``not_admitted``
        for one that the machine refused, and ``unfinished`` for any other.
    before : Before | None
        The first document, when it can be read.
    after : After | None
        The second one, when it can be read.
    manifest : Manifest | None
        The manifest, when it can be read.
    manifest_sha256 : str | None
        Its digest.
    findings : tuple[RunFinding, ...]
        Everything that does not agree.
    """

    status: CheckStatus
    before: Before | None
    after: After | None
    manifest: Manifest | None
    manifest_sha256: str | None
    findings: tuple[RunFinding, ...]


@dataclass(slots=True)
class _Stored:
    """What was read from the folder of a run."""

    folder: Path
    names: frozenset[str]
    digests: dict[str, str] = field(default_factory=dict[str, str])
    findings: list[RunFinding] = field(default_factory=list[RunFinding])

    def document[T](self, name: str, parse: Callable[[bytes], T]) -> T | None:
        """Read one document; what is wrong with it becomes a finding."""
        if name not in self.names:
            return None
        try:
            data = read_document(self.folder, name)
            self.digests[name] = hashlib.sha256(data).hexdigest()
            return parse(data)
        except RunError as error:
            if error.code == "unavailable":
                raise
            self.findings.append(RunFinding(name, error.code, error.detail))
        return None

    def expect(self, name: str, stated: str, place: str) -> None:
        """Compare the digest of a document with the one that is stated elsewhere."""
        if self.digests.get(name, stated) != stated:
            detail = f"{place} names another digest"
            self.findings.append(RunFinding(name, "wrong_digest", detail))


def _entry(data: bytes) -> Entry:
    try:
        entry = parse_entry(data)
    except SpendError as error:
        raise RunError("invalid_value", str(error)) from None
    if entry_bytes(entry) != data:
        raise RunError("not_canonical", "the entry is not in its one form")
    return entry


def _names(folder: Path) -> frozenset[str]:
    try:
        return frozenset(os.listdir(folder))
    except NotADirectoryError:
        raise RunError("not_a_folder", "the path is itself no folder") from None
    except OSError:
        raise RunError("unavailable", "the folder cannot be read") from None


def _names_found(names: frozenset[str], closed: bool) -> Generator[RunFinding]:
    """Yield what does not belong into the folder, and what is missing in it.

    Up to the last document that is there every one is needed, and in a closed run all of them.
    """
    for name in sorted(names - {OUTPUT, *DOCUMENTS}):
        yield RunFinding(name.encode("utf-8", "backslashreplace").decode(), "added")
    if names and OUTPUT not in names:
        yield RunFinding(OUTPUT, "missing")
    there = [at for at, name in enumerate(DOCUMENTS) if closed or name in names]
    for name in DOCUMENTS[: max(there, default=-1) + 1]:
        if name not in names:
            yield RunFinding(name, "missing")


def _start_found(stored: _Stored, before: Before | None) -> Generator[RunFinding]:
    """Yield what a program or a later step left although no program was to start."""
    documents = [name for name in DOCUMENTS if name in stored.names]
    if documents and (before is None or not before.shortfalls):
        return  # the start was admitted, or its document has a finding of its own
    for name in documents[1:]:
        yield RunFinding(name, "not_admitted")
    if OUTPUT in stored.names and image_or_refusal(stored.folder / OUTPUT) != FolderImage((), ()):
        yield RunFinding(OUTPUT, "not_admitted")


def _output_found(folder: Path, after: After) -> Generator[RunFinding]:
    """Yield the differences between the output and what the second document says about it."""
    now = image_or_refusal(folder / OUTPUT)
    if isinstance(now, FolderImage) and isinstance(after.output, FolderImage):
        for difference in image_differences(after.output, now):
            yield RunFinding(f"{OUTPUT}/{difference.path}", difference.kind)
    elif now != after.output:
        yield RunFinding(OUTPUT, "changed", "it can be read only now, or no longer as before")


def _agreement_found(
    before: Before, after: After, spend: Entry | None, manifest: Manifest | None
) -> Generator[RunFinding]:
    """Yield where the documents contradict one another."""
    if [one.name for one in before.reads] != [one.name for one in after.reads]:
        yield RunFinding(AFTER, "reads_disagree", "the folders are not those of the start")
    state = run_state(before, after)
    if spend is not None and not spend_agrees(spend, before, state):
        yield RunFinding(SPEND, "spend_disagrees", "it is of another attempt or another end")
    if manifest is not None and manifest.state != state:
        yield RunFinding(MANIFEST, "state_disagrees", f"the documents give {state}")


def _status(before: Before | None, manifest: Manifest | None, *, altered: bool) -> CheckStatus:
    if altered:
        return "altered"
    if before is not None and before.shortfalls:
        return "not_admitted"
    return "unfinished" if manifest is None else "sound"


def check_run(folder: Path, manifest_sha256: str | None = None) -> RunCheck:
    """Read a stored run and say whether it is what its documents say.

    :class:`~probantia.run_error.RunError` refuses a path that is no folder with ``not_a_folder``,
    and with ``unavailable`` a folder or a document that cannot be read.

    Parameters
    ----------
    folder : Path
        The folder of the run.
    manifest_sha256 : str | None
        The digest of the manifest as it was kept elsewhere. With it the run must be closed, and
        its manifest must be that one.

    Returns
    -------
    RunCheck
        The status, the documents and every finding. The output of an unfinished run is not judged.
    """
    stored = _Stored(folder, _names(folder))
    before = stored.document(BEFORE, parse_before)
    after = stored.document(AFTER, parse_after)
    spend = stored.document(SPEND, _entry)
    manifest = stored.document(MANIFEST, parse_manifest)
    found = stored.findings
    found.extend(_names_found(stored.names, manifest_sha256 is not None))
    found.extend(_start_found(stored, before))
    if after is not None:
        stored.expect(BEFORE, after.before_sha256, AFTER)
        found.extend(_output_found(folder, after))
    if manifest is not None:
        stored.expect(BEFORE, manifest.before_sha256, MANIFEST)
        stored.expect(AFTER, manifest.after_sha256, MANIFEST)
        stored.expect(SPEND, manifest.spend_entry_sha256, MANIFEST)
    if manifest_sha256 is not None:
        stored.expect(MANIFEST, manifest_sha256, "the caller")
    if before is not None and after is not None:
        found.extend(_agreement_found(before, after, spend, manifest))
    return RunCheck(
        _status(before, manifest, altered=bool(found)),
        before,
        after,
        manifest,
        stored.digests.get(MANIFEST),
        tuple(found),
    )
