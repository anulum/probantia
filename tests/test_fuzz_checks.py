# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — fuzzing tests
"""Run the fuzzers' checks on the documents worth keeping and hold their image to the selected releases."""

from __future__ import annotations

import cProfile
import json
import re
import subprocess
import sys
import zipfile
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from types import CodeType

import pytest

from fuzz_checks import (
    MAX_DOCUMENT_BYTES,
    check_ledger,
    check_strict_json,
    require_canonical_form,
    require_same,
    require_same_account,
    write_seeds,
)
from probantia.spend_ledger import Component
from probantia.spend_record import parse_ledger
from scheduled_workflow_rules import FUZZ_IMAGES
from spend_documents import FULL, SOUND, encode, ledger
from workflow_rules import SETUP_UV_INPUTS

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = (ROOT / ".clusterfuzzlite/Dockerfile").read_text(encoding="utf-8")
BUILD = (ROOT / ".clusterfuzzlite/build.sh").read_text(encoding="utf-8")


def _reached(check: Callable[[bytes], None], data: bytes, comparison: CodeType) -> bool:
    """Run a check and return whether it came to a comparison."""
    profile = cProfile.Profile()
    profile.runcall(check, data)
    return any(entry.code is comparison for entry in profile.getstats())


def _compared(data: bytes) -> bool:
    """Run the check and return whether it came to the comparison of the canonical form."""
    return _reached(check_strict_json, data, require_canonical_form.__code__)


@pytest.mark.parametrize(
    "data",
    [
        b'{"b":[1,-0,true,null],"a":{"":"\\u0041\\/"}}',
        # The standard library escapes this character only in its ASCII mode, the canonical form never.
        b'"\x7f"',
        '{"é":"\U0001f600","z":"\u2028"}'.encode(),
        b" [ ] ",
    ],
)
def test_accepted_documents_keep_their_canonical_form(data: bytes) -> None:
    """Accept values of every kind and come to the comparison, which the independent encoder joins for ASCII."""
    assert _compared(data)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff\xfe",
        b'{"a":1,"a":1}',
        b"1.5",
        b"9007199254740992",
        b'"\\ud800"',
        b"[" * 100_000,
        b"[" * 65 + b"]" * 65,
        b" " * (MAX_DOCUMENT_BYTES + 1),
    ],
)
def test_refused_documents_end_the_check(data: bytes) -> None:
    """Treat a named refusal as an answer, never as a finding, and compare nothing."""
    assert not _compared(data)


@pytest.mark.parametrize(
    ("claimed", "reason"),
    [
        (b'{"a": 1}', "does not read back as itself"),
        (b'{"a":2}', "differs from the independent encoder"),
    ],
)
def test_a_wrong_canonical_form_is_a_finding(claimed: bytes, reason: str) -> None:
    """Report bytes that are not in the canonical form, and those of another value."""
    with pytest.raises(AssertionError, match=reason):
        require_canonical_form({"a": 1}, claimed)


def test_the_image_builds_with_the_selected_releases() -> None:
    """Pin both images by digest and use the uv release and the interpreter of the other workflows."""
    images = re.findall(r"^FROM (\S+)", DOCKERFILE, re.MULTILINE)
    assert len(images) == 2 and all(re.search(r"@sha256:[0-9a-f]{64}$", image) for image in images)
    assert f"/uv:{SETUP_UV_INPUTS['version']}@" in images[0]
    assert f"uv venv --python {SETUP_UV_INPUTS['python-version']} " in DOCKERFILE
    assert "--require-hashes --only-binary :all:" in DOCKERFILE
    receipt = json.loads((ROOT / "workflow-provenance.json").read_bytes())["fuzzing_images"]
    assert receipt["images"] == [
        *images,
        *(image.removeprefix("docker://") for image in FUZZ_IMAGES),
    ]


def test_a_ledger_keeps_its_account() -> None:
    """Come to the comparison for each sound ledger, and end the check for every other document."""
    comparison = require_same_account.__code__
    for name, document in SOUND.items():
        ledger_given = document["record"] == "ledger"
        assert _reached(check_ledger, encode(document), comparison) == ledger_given, name
    for data in (b"", b"[]", b"{", b'{"schema_id":"x"}', b"\xff"):
        assert not _reached(check_ledger, data, comparison)


def test_two_answers_about_one_document_have_to_agree() -> None:
    """Take equal answers, and report different ones in the words of the check."""
    require_same((1, "a"), (1, "a"), "never said")
    with pytest.raises(AssertionError, match="read differently"):
        require_same((1, "a"), (1, "b"), "read differently")


def test_another_ledger_is_a_finding() -> None:
    """Report a ledger with another account, and one whose canonical bytes differ in the budget."""
    sound = parse_ledger(encode(ledger()))
    require_same_account(sound, sound)
    for other in (
        parse_ledger(encode(FULL)),
        replace(sound, budget=()),
        replace(sound, components=(Component("cost", "money", "USD"),)),
    ):
        with pytest.raises(AssertionError, match="another ledger"):
            require_same_account(sound, other)


@pytest.fixture(scope="module")
def seeds(tmp_path_factory: pytest.TempPathFactory) -> dict[str, bytes]:
    """Return the documents that the engine starts from, by their names in the archive."""
    archive = tmp_path_factory.mktemp("seeds") / "seeds.zip"
    count = write_seeds(ROOT / "tools/wheel_boundary_cases.json", archive)
    with zipfile.ZipFile(archive) as stored:
        documents = {name: stored.read(name) for name in stored.namelist()}
    assert len(documents) == len({*documents.values()}) == count
    return documents


def test_the_engine_starts_from_sound_ledgers(seeds: dict[str, bytes]) -> None:
    """Find ledgers among them that reach their comparison, and one document that is refused."""
    reached = [_reached(check_ledger, one, require_same_account.__code__) for one in seeds.values()]
    assert sum(reached) >= 2
    assert not all(reached)
    assert all(name.endswith(".json") for name in seeds)


def test_an_archive_is_not_replaced(tmp_path: Path) -> None:
    """Refuse to write over an archive that is there."""
    archive = tmp_path / "seeds.zip"
    archive.write_bytes(b"kept")
    with pytest.raises(FileExistsError):
        write_seeds(ROOT / "tools/wheel_boundary_cases.json", archive)
    assert archive.read_bytes() == b"kept"


@pytest.mark.parametrize("check", ["strict_json", "ledger"])
def test_the_launchers_hand_over_the_tested_checks(check: str) -> None:
    """Let the image's launchers name the checks the tests run, and hold no other statement of the package."""
    loop, _, rest = BUILD.partition("<<LAUNCHER\n")
    assert "\nfor check in strict_json ledger; do\n" in loop
    launcher = rest.partition("LAUNCHER\n")[0].replace("$check", check)
    assert f"from fuzz_checks import check_{check}\n" in launcher
    assert launcher.endswith(f"atheris.Setup(sys.argv, check_{check})\natheris.Fuzz()\n")


def test_the_image_writes_the_starting_documents(tmp_path: Path) -> None:
    """Run the last command of the build as it stands and find the archive under the name the engine expects."""
    command = BUILD[BUILD.index("PYTHONPATH=src:tools python") :]
    environment = {
        "OUT": str(tmp_path),
        "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    subprocess.run(["/bin/bash", "-euc", command], cwd=ROOT, env=environment, check=True)
    archive = tmp_path / "fuzz_ledger_seed_corpus.zip"
    with zipfile.ZipFile(archive) as stored:
        assert "0.json" in stored.namelist()
