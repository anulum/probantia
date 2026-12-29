# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — images of folders
"""Take the image of a folder: every folder and file in it, each file by its size and SHA-256.

Two folders with one image hold the same names and the same bytes. The image leaves out who owns a
file, when it was changed and every permission but one: whether somebody may execute it.

Only folders and regular files with one name are read. A symbolic link leads elsewhere, a second
name lets a file change from outside, and a pipe, a socket or a device has no content of its own,
so each of them is refused by its name. Every file is opened through its open folder, so nobody can
put another one under the path meanwhile. A file or a folder that changes while it is read is
refused. A change within one tick of the file system's clock that keeps the size stays unseen.

Examples
--------
>>> import tempfile
>>> with tempfile.TemporaryDirectory() as name:
...     _ = Path(name, "notes.txt").write_bytes(b"one line")
...     first = folder_image(Path(name))
...     _ = Path(name, "notes.txt").write_bytes(b"two lines")
...     second = folder_image(Path(name))
>>> [(file.name, file.size) for file in first.files]
[('notes.txt', 8)]
>>> image_differences(first, second)
(ImageDifference(path='notes.txt', kind='changed'),)
"""

from __future__ import annotations

import errno
import hashlib
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from probantia._closed_object import plain
from probantia._strict_json import canonical_bytes
from probantia.run_error import RunError

__all__ = [
    "DIFFERENCE_KINDS",
    "FolderImage",
    "ImageDifference",
    "ImageFile",
    "folder_image",
    "image_differences",
    "image_sha256",
]

type DifferenceKind = Literal["added", "changed", "missing"]

#: In what a second image can differ from a first one.
DIFFERENCE_KINDS: tuple[DifferenceKind, ...] = ("added", "changed", "missing")
#: The most folders and files that one image may have together.
MAX_ENTRIES = 50_000
#: How deep a folder may lie below the one that is read.
MAX_DEPTH = 64
_FOLDER = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_ENTRY = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC


@dataclass(frozen=True, slots=True)
class ImageFile:
    """One file of a folder.

    Attributes
    ----------
    name : str
        Its path inside the folder, with a slash between the parts.
    size : int
        Its bytes.
    sha256 : str
        The SHA-256 of its content, in lowercase hexadecimal.
    executable : bool
        Whether anybody may execute it.
    """

    name: str
    size: int
    sha256: str
    executable: bool


@dataclass(frozen=True, slots=True)
class FolderImage:
    """Everything that a folder holds, in the order of the UTF-8 bytes of the names.

    Attributes
    ----------
    folders : tuple[str, ...]
        The path of every folder inside, the empty ones included.
    files : tuple[ImageFile, ...]
        Every file.
    """

    folders: tuple[str, ...]
    files: tuple[ImageFile, ...]


@dataclass(frozen=True, slots=True)
class ImageDifference:
    """One path in which a second image differs from a first one.

    Attributes
    ----------
    path : str
        The path of the folder or the file.
    kind : DifferenceKind
        ``added`` or ``missing`` in the second image, or ``changed`` in both.
    """

    path: str
    kind: DifferenceKind


@dataclass(slots=True)
class _Found:
    """What was read so far, and the path that is being read."""

    folders: list[str] = field(default_factory=list[str])
    files: list[ImageFile] = field(default_factory=list[ImageFile])
    path: str = "the folder itself"


def _moment(state: os.stat_result) -> tuple[int, int, int]:
    return state.st_size, state.st_mtime_ns, state.st_ctime_ns


def _shown(name: str) -> str:
    """Return a path for a message; a byte that is no UTF-8 becomes an escape."""
    return name.encode("utf-8", "backslashreplace").decode("utf-8")


def _open_entry(folder: int, name: str, path: str) -> int:
    try:
        return os.open(name, _ENTRY, dir_fd=folder)
    except OSError as error:
        if error.errno in (errno.ELOOP, errno.ENXIO):  # a symbolic link, or a socket
            raise RunError("unsupported_file", path) from None
        raise


def _file(handle: int, state: os.stat_result, path: str) -> ImageFile:
    if state.st_nlink != 1:
        raise RunError("file_has_other_names", path)
    with os.fdopen(handle, "rb", closefd=False) as stream:
        sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    if _moment(os.fstat(handle)) != _moment(state):
        raise RunError("changed_while_read", path)
    return ImageFile(path, state.st_size, sha256, bool(state.st_mode & 0o111))


def _read_entry(folder: int, name: str, path: str, found: _Found) -> None:
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:
        raise RunError("name_not_text", _shown(path)) from None
    if len(found.folders) + len(found.files) >= MAX_ENTRIES:
        raise RunError("folder_too_large", f"more than {MAX_ENTRIES} folders and files")
    found.path = path
    handle = _open_entry(folder, name, path)
    try:
        state = os.fstat(handle)
        if stat.S_ISDIR(state.st_mode):
            found.folders.append(path)
            _read_folder(handle, f"{path}/", found)
        elif stat.S_ISREG(state.st_mode):
            found.files.append(_file(handle, state, path))
        else:
            raise RunError("unsupported_file", path)
    finally:
        os.close(handle)


def _read_folder(folder: int, prefix: str, found: _Found) -> None:
    if prefix.count("/") > MAX_DEPTH:
        raise RunError("folder_too_deep", f"a folder lies deeper than {MAX_DEPTH} levels")
    before = _moment(os.fstat(folder))
    for name in sorted(os.listdir(folder)):
        _read_entry(folder, name, prefix + name, found)
    if _moment(os.fstat(folder)) != before:
        raise RunError("changed_while_read", prefix or "the folder itself")


def folder_image(folder: Path) -> FolderImage:
    """Read a folder and everything in it.

    Parameters
    ----------
    folder : Path
        The folder. A symbolic link to one is refused.

    Returns
    -------
    FolderImage
        The names of all folders in it, and all files with their size and digest.

    Raises
    ------
    RunError
        ``not_a_folder`` or ``unavailable`` for the path. For what lies in it: ``unavailable``,
        ``unsupported_file``, ``file_has_other_names``, ``name_not_text`` and
        ``changed_while_read``, each with the path. ``folder_too_large`` and ``folder_too_deep``
        above ``MAX_ENTRIES`` and ``MAX_DEPTH``.
    """
    try:
        descriptor = os.open(folder, _FOLDER)
    except OSError as error:
        if error.errno in (errno.ELOOP, errno.ENOTDIR):
            raise RunError("not_a_folder", "the path is itself no folder") from None
        raise RunError("unavailable", "the folder cannot be opened") from None
    found = _Found()
    try:
        _read_folder(descriptor, "", found)
    except OSError:
        raise RunError("unavailable", found.path) from None
    finally:
        os.close(descriptor)
    return FolderImage(
        tuple(sorted(found.folders, key=str.encode)),
        tuple(sorted(found.files, key=lambda file: file.name.encode())),
    )


def image_differences(first: FolderImage, second: FolderImage) -> tuple[ImageDifference, ...]:
    """Compare two images.

    Parameters
    ----------
    first : FolderImage
        The earlier image.
    second : FolderImage
        The later one.

    Returns
    -------
    tuple[ImageDifference, ...]
        Every path that only one of them has or that is not the same in both, in the order of the
        UTF-8 bytes of the paths; empty for equal images.
    """
    earlier: dict[str, ImageFile | None] = {file.name: file for file in first.files}
    earlier |= dict.fromkeys(first.folders)
    later: dict[str, ImageFile | None] = {file.name: file for file in second.files}
    later |= dict.fromkeys(second.folders)
    kinds: dict[str, DifferenceKind] = dict.fromkeys(earlier.keys() - later.keys(), "missing")
    kinds |= dict.fromkeys(later.keys() - earlier.keys(), "added")
    kinds |= {
        path: "changed" for path in earlier.keys() & later.keys() if earlier[path] != later[path]
    }
    return tuple(ImageDifference(path, kinds[path]) for path in sorted(kinds, key=str.encode))


def image_sha256(image: FolderImage) -> str:
    """Return the identity of an image.

    Parameters
    ----------
    image : FolderImage
        The image.

    Returns
    -------
    str
        The SHA-256 of its canonical JSON, in lowercase hexadecimal. Two folders have one identity
        when their images are equal.
    """
    return hashlib.sha256(canonical_bytes(plain(image))).hexdigest()
