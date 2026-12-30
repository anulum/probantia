# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of images of folders
"""Take images of real folders, change them, and hold each change against the image."""

from __future__ import annotations

import contextlib
import hashlib
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir

from probantia.folder_image import (
    MAX_DEPTH,
    MAX_ENTRIES,
    FolderImage,
    ImageDifference,
    ImageFile,
    folder_image,
    image_differences,
    image_sha256,
)
from probantia.run_error import RunError

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run.
PROFILE = settings(database=None, deadline=None)


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """Return a folder with files at two levels, an empty folder and a program."""
    root = tmp_path / "read"
    (root / "b" / "empty").mkdir(parents=True)
    (root / "b" / "x").write_bytes(b"12345")
    (root / "ž").write_bytes(b"")
    (root / "a.sh").write_bytes(b"#!/bin/sh\n")
    (root / "a.sh").chmod(0o744)
    return root


def _refusal(path: Path) -> RunError:
    with pytest.raises(RunError) as caught:
        folder_image(path)
    return caught.value


def _open_files() -> set[str]:
    """Return the paths that this process holds open; one that closes meanwhile is left out."""
    paths = set[str]()
    for name in os.listdir("/proc/self/fd"):
        with contextlib.suppress(FileNotFoundError):
            paths.add(os.readlink(f"/proc/self/fd/{name}"))
    return paths


def test_an_image_names_every_folder_and_file(folder: Path) -> None:
    """List folders and files by their paths, with the size, the digest and the right to run."""
    found = folder_image(folder)
    assert found.folders == ("b", "b/empty")
    assert found.files == (
        ImageFile("a.sh", 10, hashlib.sha256(b"#!/bin/sh\n").hexdigest(), True),
        ImageFile("b/x", 5, hashlib.sha256(b"12345").hexdigest(), False),
        ImageFile("ž", 0, hashlib.sha256(b"").hexdigest(), False),
    )


def test_the_order_is_that_of_the_bytes_of_the_paths(tmp_path: Path) -> None:
    """Order whole paths, so that a hyphen stands before the slash of a folder of that name."""
    (tmp_path / "a").mkdir()
    for name in ("a/x", "a-x", "a0", "B", "é"):
        (tmp_path / name).write_bytes(b"")
    for name in ("a/d", "a-d"):
        (tmp_path / name).mkdir()
    found = folder_image(tmp_path)
    assert [file.name for file in found.files] == ["B", "a-x", "a/x", "a0", "é"]
    assert found.folders == ("a", "a-d", "a/d")


def test_the_digest_of_an_image_follows_from_its_content_alone(folder: Path) -> None:
    """Give a copy with other times the same identity, and another content another one."""
    first = folder_image(folder)
    copy = folder.with_name("copy")
    subprocess.run(["/bin/cp", "-r", "--preserve=mode", folder, copy], check=True)
    os.utime(copy / "b" / "x", (1, 1))
    assert image_sha256(folder_image(copy)) == image_sha256(first)
    (copy / "b" / "x").write_bytes(b"12346")
    assert image_sha256(folder_image(copy)) != image_sha256(first)


def test_the_digest_of_an_image_is_that_of_its_canonical_json(tmp_path: Path) -> None:
    """Compute the identity from bytes that anybody can write down."""
    (tmp_path / "f").write_bytes(b"")
    empty = hashlib.sha256(b"").hexdigest()
    text = (
        f'{{"files":[{{"executable":false,"name":"f","sha256":"{empty}","size":0}}],"folders":[]}}'
    )
    assert image_sha256(folder_image(tmp_path)) == hashlib.sha256(text.encode()).hexdigest()


@pytest.mark.parametrize("mode", [0o641, 0o614, 0o744])
def test_a_file_is_executable_when_anybody_may_execute_it(folder: Path, mode: int) -> None:
    """Look at the right of the owner, of the group and of everybody else."""
    before = folder_image(folder)
    (folder / "ž").chmod(mode)
    after = folder_image(folder)
    assert [file.name for file in after.files if file.executable] == ["a.sh", "ž"]
    assert image_differences(before, after) == (ImageDifference("ž", "changed"),)


def test_every_change_of_a_folder_is_a_difference(folder: Path) -> None:
    """Name what is new, what is gone and what is another, in the order of the paths."""
    before = folder_image(folder)
    (folder / "b" / "empty").rmdir()
    (folder / "a.sh").unlink()
    (folder / "a.sh").mkdir()
    (folder / "b" / "x").write_bytes(b"54321")
    (folder / "c").write_bytes(b"")
    after = folder_image(folder)
    assert image_differences(before, after) == (
        ImageDifference("a.sh", "changed"),
        ImageDifference("b/empty", "missing"),
        ImageDifference("b/x", "changed"),
        ImageDifference("c", "added"),
    )
    assert image_differences(after, after) == ()


NAMES = st.sampled_from(["a", "b", "c", "d"])
FILES = st.builds(ImageFile, NAMES, st.integers(0, 1), st.just("0" * 64), st.booleans())
IMAGES = st.builds(
    lambda folders, files: FolderImage(
        tuple(sorted(folders - files.keys())), tuple(files[name] for name in sorted(files))
    ),
    st.sets(NAMES),
    st.lists(FILES).map(lambda files: {file.name: file for file in files}),
)


@PROFILE
@given(first=IMAGES, second=IMAGES)
def test_differences_vanish_exactly_for_equal_images(
    first: FolderImage, second: FolderImage
) -> None:
    """Find a difference in every unequal pair, and turn it round with the pair."""
    forth, back = image_differences(first, second), image_differences(second, first)
    assert (forth == ()) == (first == second)
    turned = {"added": "missing", "missing": "added", "changed": "changed"}
    assert [(one.path, turned[one.kind]) for one in forth] == [(one.path, one.kind) for one in back]


def test_a_symbolic_link_a_pipe_and_a_socket_have_no_image(tmp_path: Path) -> None:
    """Refuse by its path whatever is neither a folder nor a regular file, and wait for nothing."""
    (tmp_path / "in").mkdir()
    place = tmp_path / "in" / "odd"
    place.symlink_to("/etc/hostname")
    assert str(_refusal(tmp_path)) == "unsupported_file: in/odd"
    place.unlink()
    os.mkfifo(place)
    assert str(_refusal(tmp_path)) == "unsupported_file: in/odd"
    place.unlink()
    # The name of a socket is short, so a program inside the folder binds it.
    code = "import socket; socket.socket(socket.AF_UNIX).bind('odd')"
    subprocess.run([sys.executable, "-I", "-c", code], cwd=place.parent, check=True)
    assert str(_refusal(tmp_path)) == "unsupported_file: in/odd"


def test_a_file_with_a_second_name_has_no_image(folder: Path, tmp_path: Path) -> None:
    """Refuse a file that can change from outside the folder."""
    os.link(folder / "b" / "x", tmp_path / "outside")
    assert str(_refusal(folder)) == "file_has_other_names: b/x"


def test_a_name_that_is_no_text_has_no_image(tmp_path: Path) -> None:
    """Refuse a name whose bytes are no UTF-8, and show them as escapes."""
    Path(os.fsdecode(os.fsencode(tmp_path) + b"/a\xff")).write_bytes(b"")
    refusal = _refusal(tmp_path)
    assert (refusal.code, refusal.detail) == ("name_not_text", "a\\udcff")


def test_only_a_folder_has_an_image(folder: Path, tmp_path: Path) -> None:
    """Refuse a file, a link to a folder and a path that is not there."""
    assert _refusal(folder / "a.sh").code == "not_a_folder"
    (tmp_path / "link").symlink_to(folder)
    assert _refusal(tmp_path / "link").code == "not_a_folder"
    assert _refusal(tmp_path / "nowhere").code == "unavailable"


def test_what_may_not_be_read_has_no_image(folder: Path) -> None:
    """Refuse a file and a folder without the right to read them, and name the path."""
    (folder / "b" / "x").chmod(0)
    assert str(_refusal(folder)) == "unavailable: b/x"
    (folder / "b").chmod(0)
    assert str(_refusal(folder)) == "unavailable: b"
    (folder / "b").chmod(0o700)


def test_a_folder_is_read_down_to_the_last_level(tmp_path: Path) -> None:
    """Read as deep as the limit says, and refuse one level more."""
    deepest = tmp_path.joinpath(*["d"] * MAX_DEPTH)
    deepest.mkdir(parents=True)
    assert len(folder_image(tmp_path).folders) == MAX_DEPTH
    (deepest / "d").mkdir()
    refusal = _refusal(tmp_path)
    assert refusal.code == "folder_too_deep"
    assert str(MAX_DEPTH) in refusal.detail


def test_a_folder_may_hold_so_many_entries_and_no_more(tmp_path: Path) -> None:
    """Read as many folders and files as the limit says, and refuse one more."""
    (tmp_path / "in").mkdir()
    for at in range(MAX_ENTRIES - 1):
        os.close(os.open(tmp_path / "in" / str(at), os.O_CREAT | os.O_WRONLY))
    found = folder_image(tmp_path)
    assert len(found.folders) + len(found.files) == MAX_ENTRIES
    (tmp_path / "last").mkdir()
    refusal = _refusal(tmp_path)
    assert refusal.code == "folder_too_large"
    assert str(MAX_ENTRIES) in refusal.detail


@pytest.mark.parametrize("act", ["write", "make"])
def test_what_changes_while_it_is_read_has_no_image(tmp_path: Path, act: str) -> None:
    """Change a long file, or the folder around it, while the reader holds the file open."""
    folder = tmp_path / "in"
    folder.mkdir()
    long = folder / "long"
    with long.open("wb") as handle:
        handle.truncate(256 << 20)  # a hole, which takes no space and time to read

    done = threading.Event()

    def change() -> None:
        any(iter(lambda: str(long) in _open_files() or done.is_set(), None))
        if act == "write":
            with long.open("r+b") as handle:
                handle.write(b"now")
        else:
            (folder / "new").write_bytes(b"")

    writer = threading.Thread(target=change)
    writer.start()
    try:
        refusal = _refusal(tmp_path)
    finally:
        done.set()
        writer.join()
    place = {"write": "in/long", "make": "in/"}[act]
    assert str(refusal) == f"changed_while_read: {place}"


def test_a_file_that_opens_and_cannot_be_read_has_no_image() -> None:
    """Refuse a file of the kernel that no program may read, although it opens."""
    refusal = _refusal(Path("/proc/self/attr"))
    assert refusal.code == "unavailable"
    with pytest.raises(OSError, match="Invalid argument"):
        Path("/proc/self/attr", refusal.detail).read_bytes()
