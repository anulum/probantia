# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the check of a stored run
"""Alter a real stored run in every way that a folder allows, and find each alteration."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from probantia.run_check import check_run
from probantia.run_error import RunError
from probantia.run_folder import close_run, end_run, open_run
from real_runs import TOO_MUCH, closed_run, plan, sources, spent
from run_documents import changed, encode

DOCUMENTS = ("before.json", "after.json", "spend.json", "manifest.json")


@pytest.fixture
def run(tmp_path: Path) -> Path:
    """Return the folder of a complete run."""
    return closed_run(tmp_path)


def _found(run: Path, manifest_sha256: str | None = None) -> list[tuple[str, str]]:
    check = check_run(run, manifest_sha256)
    assert (check.status == "altered") == bool(check.findings)
    return [(finding.path, finding.code) for finding in check.findings]


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rewrite(path: Path, change: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
    """Replace a document by another one in the canonical form."""
    path.write_bytes(encode(change(json.loads(path.read_bytes()))))


def test_an_untouched_run_is_sound(run: Path) -> None:
    """Return the three documents of a run in which everything agrees."""
    check = check_run(run, _digest(run / "manifest.json"))
    assert (check.status, check.findings) == ("sound", ())
    assert check.manifest_sha256 == _digest(run / "manifest.json")
    assert check.before is not None
    assert check.after is not None
    assert check.manifest is not None
    assert (check.before.plan.attempt_id, check.manifest.state) == ("add-1", "complete")
    assert check.after.before_sha256 == _digest(run / "before.json")
    assert check == check_run(run)


def _places(value: Any, place: tuple[str | int, ...] = ()) -> list[tuple[str | int, ...]]:
    """Return the place of every plain value and of every empty array in a document."""
    if isinstance(value, dict):
        return [found for name in value for found in _places(value[name], (*place, name))]
    if isinstance(value, list) and value:
        return [found for at, item in enumerate(value) for found in _places(item, (*place, at))]
    return [place]


def _another(value: Any) -> Any:
    """Return another value of the same type, in most cases also of the same form."""
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value + 1
    if isinstance(value, list):
        return ["a"]
    text = str(value)
    end = "Z" if text.endswith("Z") else ""
    stem = text.removesuffix(end)
    if stem[-1:].isdigit():
        return stem[:-1] + str((int(stem[-1]) + 1) % 10) + end
    return f"{text}a"


@pytest.mark.parametrize("name", DOCUMENTS)
def test_every_member_of_every_document_counts(run: Path, name: str) -> None:
    """Alter each value of a document once, and find each alteration.

    The time of the manifest is the one value that nothing in the folder repeats. It shows only
    against the digest that was kept elsewhere, as every other value of the manifest does as well.
    """
    kept, sound = _digest(run / "manifest.json"), (run / name).read_bytes()
    document = json.loads(sound)
    unseen = []
    for place in _places(document):
        value = document
        for step in place:
            value = value[step]
        (run / name).write_bytes(encode(changed(document, place, _another(value))))
        if not _found(run):
            unseen.append(place)
        assert (name in {path for path, _ in _found(run, kept)}) is True, place
    assert unseen == ([("recorded_utc",)] if name == "manifest.json" else [])
    (run / name).write_bytes(sound)
    assert _found(run, kept) == []


@pytest.mark.parametrize("name", DOCUMENTS)
def test_every_document_is_missed(run: Path, name: str) -> None:
    """Miss each document that a later one needs, and the last one by its kept digest."""
    kept = _digest(run / "manifest.json")
    (run / name).unlink()
    assert (name, "missing") in _found(run, kept)
    if name == "manifest.json":
        assert check_run(run).status == "unfinished"
    else:
        assert _found(run) == [(name, "missing")]


def test_a_run_without_its_last_documents_shows_only_by_the_kept_digest(run: Path) -> None:
    """Read a run that lost its end as an unfinished one, unless somebody kept the digest."""
    kept = _digest(run / "manifest.json")
    for name in ("manifest.json", "spend.json", "after.json"):
        (run / name).unlink()
        assert check_run(run).status == "unfinished"
    assert _found(run, kept) == [
        ("after.json", "missing"),
        ("spend.json", "missing"),
        ("manifest.json", "missing"),
    ]


@pytest.mark.parametrize("name", DOCUMENTS)
def test_a_document_in_another_form_is_found(run: Path, name: str) -> None:
    """Find the same statements in other bytes, bytes that say nothing, and a link."""
    sound = (run / name).read_bytes()
    (run / name).write_bytes(sound + b"\n")
    assert (name, "not_canonical") in _found(run)
    (run / name).write_bytes(b"")
    code = "invalid_value" if name == "spend.json" else "not_json"
    assert (name, code) in _found(run)
    (run / name).unlink()
    (run.parent / name).write_bytes(sound)
    (run / name).symlink_to(run.parent / name)
    assert _found(run) == [(name, "not_regular_file")]


ALTERATIONS: dict[str, tuple[Callable[[Path], object], list[tuple[str, str]]]] = {
    "a file with another content": (
        lambda output: (output / "sum.txt").write_bytes(b"43\n"),
        [("output/sum.txt", "changed")],
    ),
    "a file that may run now": (
        lambda output: (output / "sum.txt").chmod(0o755),
        [("output/sum.txt", "changed")],
    ),
    "a file that is gone": (
        lambda output: (output / "log" / "end").unlink(),
        [("output/log/end", "missing")],
    ),
    "a new file": (
        lambda output: (output / "log" / "more").write_bytes(b""),
        [("output/log/more", "added")],
    ),
    "a new folder": (lambda output: (output / "more").mkdir(), [("output/more", "added")]),
    "another name": (
        lambda output: (output / "sum.txt").rename(output / "total.txt"),
        [("output/sum.txt", "missing"), ("output/total.txt", "added")],
    ),
    "a link": (
        lambda output: (output / "more").symlink_to("sum.txt"),
        [("output", "changed")],
    ),
    "a file beside the output": (
        lambda output: (output.parent / "more").write_bytes(b""),
        [("more", "added")],
    ),
    "no output": (
        lambda output: output.rename(output.parent.parent / "elsewhere"),
        [("output", "missing"), ("output", "changed")],
    ),
}


@pytest.mark.parametrize("name", ALTERATIONS)
def test_every_change_of_the_output_is_found(run: Path, name: str) -> None:
    """Name each path of the output that is not what the second document says."""
    alter, found = ALTERATIONS[name]
    alter(run / "output")
    assert _found(run) == found


def test_an_output_that_had_no_image_must_still_have_none(tmp_path: Path) -> None:
    """Accept the same refusal as at the end of the run, and find that it can be read now."""
    reads, run = sources(tmp_path), tmp_path / "run"
    open_run(run, plan(reads), reads)
    (run / "output" / "link").symlink_to("nowhere")
    end_run(run, reads, "exited", 0)
    close_run(run, spent("failed"))
    assert check_run(run).status == "sound"
    (run / "output" / "link").unlink()
    assert _found(run) == [("output", "changed")]


def test_a_whole_run_that_is_replaced_shows_only_by_the_kept_digest(run: Path) -> None:
    """Accept another sound run, unless somebody kept the digest of the first one."""
    kept = _digest(run / "manifest.json")
    (run / "output" / "sum.txt").write_bytes(b"43\n")
    _rewrite(run / "after.json", lambda one: _with_sum(one, b"43\n"))
    after = _digest(run / "after.json")
    _rewrite(run / "manifest.json", lambda one: {**one, "after_sha256": after})
    assert check_run(run).status == "sound"
    assert _found(run, kept) == [("manifest.json", "wrong_digest")]


def _with_sum(after: dict[str, Any], content: bytes) -> dict[str, Any]:
    """Return the second document for another content of the file with the sum."""
    [at] = [n for n, one in enumerate(after["output"]["files"]) if one["name"] == "sum.txt"]
    place = ("output", "files", at)
    size = changed(after, (*place, "size"), len(content))
    return changed(size, (*place, "sha256"), hashlib.sha256(content).hexdigest())


def test_documents_that_contradict_one_another_are_found(run: Path) -> None:
    """Find a state that does not follow, although every digest is right."""
    _rewrite(run / "after.json", lambda one: {**one, "code": 1})
    after = _digest(run / "after.json")
    _rewrite(run / "manifest.json", lambda one: {**one, "after_sha256": after})
    assert _found(run) == [("spend.json", "spend_disagrees"), ("manifest.json", "state_disagrees")]
    _rewrite(run / "after.json", lambda one: {**one, "code": 0, "reads": one["reads"][:1]})
    after = _digest(run / "after.json")
    _rewrite(run / "manifest.json", lambda one: {**one, "after_sha256": after})
    assert _found(run) == [("after.json", "reads_disagree")]


def test_a_run_is_unfinished_until_it_is_closed(tmp_path: Path) -> None:
    """Follow the status of a run from the empty folder to the manifest."""
    reads, run = sources(tmp_path), tmp_path / "run"
    status: list[tuple[str, int]] = []

    def look() -> None:
        check = check_run(run)
        there = [one for one in (check.before, check.after, check.manifest) if one is not None]
        status.append((check.status, len(there)))

    (tmp_path / "empty").mkdir()
    assert check_run(tmp_path / "empty").status == "unfinished"
    open_run(run, plan(reads), reads)
    look()
    (run / "output" / "sum.txt").write_bytes(b"42\n")
    look()
    end_run(run, reads, "exited", 0)
    look()
    close_run(run, spent("complete"))
    look()
    assert status == [("unfinished", 1), ("unfinished", 1), ("unfinished", 2), ("sound", 3)]


def test_a_run_that_the_machine_refused_holds_nothing_else(tmp_path: Path) -> None:
    """Tell a refusal from a run, and find what must not follow it."""
    reads, run = sources(tmp_path), tmp_path / "run"
    open_run(run, plan(reads, TOO_MUCH), reads)
    assert (check_run(run).status, _found(run)) == ("not_admitted", [])
    (run / "output" / "sum.txt").write_bytes(b"42\n")
    assert _found(run) == [("output", "not_admitted")]
    other = tmp_path / "other"
    open_run(other, plan(reads), reads)
    end_run(other, reads, "exited", 0)
    (run / "after.json").write_bytes((other / "after.json").read_bytes())
    assert _found(run) == [
        ("after.json", "not_admitted"),
        ("output", "not_admitted"),
        ("before.json", "wrong_digest"),
        ("output/sum.txt", "added"),
    ]


def test_an_output_without_a_first_document_is_found(tmp_path: Path) -> None:
    """Find that something was left in a run whose start nobody wrote down."""
    (tmp_path / "output").mkdir()
    assert check_run(tmp_path).status == "unfinished"
    (tmp_path / "output" / "sum.txt").write_bytes(b"42\n")
    assert _found(tmp_path) == [("output", "not_admitted")]


def test_a_first_document_that_cannot_be_read_proves_no_start(run: Path) -> None:
    """Report the one fault of the first document, and not that nothing was to start."""
    (run / "before.json").write_bytes(b"{}")
    assert _found(run) == [
        ("before.json", "missing_field"),
        ("before.json", "wrong_digest"),
        ("before.json", "wrong_digest"),
    ]


def test_an_entry_that_is_no_entry_is_found_with_its_reason(run: Path) -> None:
    """Say what is wrong with the entry in the words of its own reader."""
    (run / "spend.json").write_bytes(b"[]")
    [finding, *_] = check_run(run).findings
    assert (finding.path, finding.code) == ("spend.json", "invalid_value")
    assert "wrong_type" in finding.detail


def test_a_name_that_is_no_text_is_shown_as_escapes(run: Path) -> None:
    """Report a file beside the documents whose name is no UTF-8."""
    Path(os.fsdecode(os.fsencode(run) + b"/a\xff")).write_bytes(b"")
    assert _found(run) == [("a\\udcff", "added")]


def test_only_a_folder_holds_a_run(run: Path, tmp_path: Path) -> None:
    """Refuse a file, and a path that is not there."""
    for path, code in ((run / "before.json", "not_a_folder"), (tmp_path / "no", "unavailable")):
        with pytest.raises(RunError) as caught:
            check_run(path)
        assert caught.value.code == code


def test_a_document_that_may_not_be_read_gives_no_answer(run: Path) -> None:
    """Refuse to judge a run whose document cannot be opened."""
    (run / "spend.json").chmod(0)
    with pytest.raises(RunError, match=r"spend\.json") as caught:
        check_run(run)
    assert caught.value.code == "unavailable"
