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
from types import CodeType, FunctionType

import pytest

from check_repository_metadata import RUNTIME_DEPENDENCIES
from cycle_documents import WHOLE, party
from cycle_documents import encode as encode_events
from cycle_documents import events as read
from fuzz_checks import (
    MAX_DOCUMENT_BYTES,
    answer_at_the_end,
    check_archive,
    check_history,
    check_ledger,
    check_order,
    check_proposal,
    check_roster,
    check_run,
    check_strict_json,
    check_terms,
    named_members,
    require_agreeing_answer,
    require_canonical_form,
    require_files_in_read_folders,
    require_folder_in_the_output,
    require_nothing_else,
    require_one_reading,
    require_plain_text,
    require_same,
    require_same_account,
    require_unattended,
    write_seeds,
)
from order_documents import BROKEN, ORDER, changed
from probantia.planted_cycles import unpack_cycle
from probantia.roster import covered_acts, parse_roster
from probantia.run_error import RunError
from probantia.run_json import parse_after, parse_before, parse_manifest, record_bytes
from probantia.run_order import parse_order
from probantia.spend_ledger import Component
from probantia.spend_record import parse_ledger
from probantia.state import CycleState, Refusal
from probantia.study_terms import parse_study_terms
from probantia.update_error import UpdateError
from probantia.update_json import parse_answer, parse_draft
from run_documents import AFTER, BEFORE, MANIFEST
from run_documents import SOUND as RUN_DOCUMENTS
from run_documents import encode as encode_run
from scheduled_workflow_rules import FUZZ_IMAGES
from spend_documents import FULL, SOUND, encode, ledger
from unattended_cycles import terms
from update_documents import DOCUMENTS, DRAFT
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


def test_the_image_installs_what_the_package_needs() -> None:
    """Pin each package of the run time in the lock of the image as the development lock pins it."""
    development, image = (
        (ROOT / name).read_text(encoding="utf-8")
        for name in ("requirements-dev.txt", "requirements-fuzz.txt")
    )
    for name in RUNTIME_DEPENDENCIES:
        pinned = re.findall(rf"^{name}==.*\n(?:    --hash=.*\n)+", development, re.MULTILINE)
        assert len(pinned) == 1
        assert f"\n{pinned[0]}" in image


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


def test_a_history_gets_an_agreeing_answer() -> None:
    """Come to the comparison for a legal, an empty and a refused history, and for no other document."""
    comparison = require_agreeing_answer.__code__
    whole = list(WHOLE)
    for documents in (
        whole,
        [],
        whole[:3],
        whole[1:],
        [*whole, whole[0]],
        [*whole[:9], *whole[2:]],
    ):
        assert _reached(check_history, encode_events(documents), comparison)
    for data in (b"", b"{}", b"[", b"[1]", encode_events([{**whole[0], "act": "guess"}])):
        assert not _reached(check_history, data, comparison)


def test_an_answer_about_other_events_is_a_finding() -> None:
    """Report an answer that accepts a refused event, and a history that is not in its one form."""
    whole = read(list(WHOLE))
    broken = read([*WHOLE[:4], *WHOLE[5:]])
    refusal = answer_at_the_end(broken)
    assert isinstance(refusal, Refusal) and refusal.sequence == 5
    require_agreeing_answer(broken, refusal)
    state = answer_at_the_end(whole)
    assert isinstance(state, CycleState)
    for answer in (state, replace(refusal, sequence=6)):
        with pytest.raises(AssertionError, match="does not fit the events"):
            require_agreeing_answer(broken, answer)
    turned = tuple(replace(event, records=event.records[::-1]) for event in whole)
    with pytest.raises(AssertionError, match="another history"):
        require_agreeing_answer(turned, state)


def test_a_document_of_a_run_is_read_in_any_layout() -> None:
    """Accept each document of a run also when it is not in its one form, and refuse the rest."""
    for document in RUN_DOCUMENTS.values():
        for data in (encode_run(document), json.dumps(document, indent=1).encode()):
            assert _readings(data) == 1
    for data in (b"", b"[]", b"{", b"\xff", encode_run({**MANIFEST, "state": "sound"})):
        assert _readings(data) == 0


def _readings(data: bytes) -> int:
    """Run the check and return how many documents were written back in it."""
    profile = cProfile.Profile()
    profile.runcall(check_run, data)
    calls = {entry.code: entry.callcount for entry in profile.getstats()}
    assert calls[require_one_reading.__code__] == 1
    # A reader writes its document once to compare the bytes, and the check once more.
    return calls.get(record_bytes.__code__, 0) // 2


def test_a_document_with_two_readings_or_another_form_is_a_finding() -> None:
    """Report bytes that two readers accept, and a document that is not what was read."""
    before, after = parse_before(encode_run(BEFORE)), parse_after(encode_run(AFTER))
    with pytest.raises(AssertionError, match="read as two"):
        require_one_reading(encode_run(BEFORE), [before, after])
    with pytest.raises(AssertionError, match="another form"):
        require_one_reading(encode_run(BEFORE), [parse_manifest(encode_run(MANIFEST))])


def test_an_order_is_read_in_any_layout() -> None:
    """Accept an order as it is written by hand, and pass over what is refused by name."""
    broken = [changed(ORDER, place, value) for place, value, _, _ in BROKEN.values()]
    for document in (ORDER, changed(ORDER, ("release",), None), *broken):
        check_order(json.dumps(document, indent=3).encode())
    for data in (b"", b"[]", b"{", b"\xff"):
        check_order(data)


def test_an_order_that_points_outside_is_a_finding() -> None:
    """Report an order whose frame would lie above the folders that the program reads."""
    order = parse_order(json.dumps(ORDER).encode())
    require_files_in_read_folders(order)
    outside = replace(order, frame=replace(order.frame, path="/etc/hosts"))
    with pytest.raises(AssertionError, match="outside the folders"):
        require_files_in_read_folders(outside)


#: A roster with a program for every act that a program can have.
ROSTER = {
    "schema_id": "probantia.cycle_roster.v1",
    "programs": [
        {"act": act, "program": "any", "party": party("helper"), "seconds": 60}
        for act in covered_acts()
    ],
    "run": {"order": "/order.json", "executor": party("runner")},
    "messenger": {"program": "any", "party": party("postman"), "seconds": 60, "hours": 24},
}


def test_a_roster_is_read_in_any_layout() -> None:
    """Accept a roster as it is written by hand, and pass over what is refused by name."""
    for document in (ROSTER, changed(ROSTER, ("run",), None), changed(ROSTER, ("messenger",), 1)):
        check_roster(json.dumps(document, indent=3).encode())
    for data in (b"", b"[]", b"{", b"\xff"):
        check_roster(data)


def test_a_program_that_would_act_for_a_person_is_a_finding() -> None:
    """Report a roster whose program gives the owner's word, and one with two programs for an act."""
    roster = parse_roster(json.dumps(ROSTER).encode())
    require_unattended(roster)
    [first, *_] = roster.performers
    for more in (first, replace(first, act="freeze_protocol")):
        with pytest.raises(AssertionError, match="must not act"):
            require_unattended(replace(roster, performers=(*roster.performers, more)))


def test_the_terms_of_a_study_are_read_in_any_layout() -> None:
    """Accept the terms as they are written by hand, and pass over what is refused by name."""
    for data in (terms(), terms(results="."), terms(results="../a"), b"", b"[]", b"{"):
        check_terms(data)


def test_results_outside_of_the_output_are_a_finding() -> None:
    """Report terms whose folder leads somewhere else."""
    stated = parse_study_terms(terms())
    require_folder_in_the_output(stated)
    for path in ("../a", "/a", "a/../../b"):
        with pytest.raises(AssertionError, match="outside of the output"):
            require_folder_in_the_output(replace(stated, results=path))


def test_an_archive_stays_in_its_folder(tmp_path: Path) -> None:
    """Pass over archives that are refused, and those with folders, files and devices."""
    lines = (
        b"5events\n0events/one\n0../two\n2link\n6pipe\n5/tmp/three\n0\xff\n\n0a\x00b\n5"
        + b"x" * 300
    )
    for data in (
        b"",
        b"no archive",
        lines,
        *lines.split(b"\n"),
        named_members(b"5events\n0events/one"),
    ):
        check_archive(data)
    (tmp_path / "a").mkdir()
    unpack_cycle(named_members(b"5events\n0events/one"), tmp_path / "a")
    assert (tmp_path / "a/events/one").read_bytes() == b""


@pytest.mark.parametrize(
    ("name", "reason"), [("beside", "beside its folder"), ("cycle/a", "no file")]
)
def test_what_an_archive_may_not_make_is_a_finding(tmp_path: Path, name: str, reason: str) -> None:
    """Report a file outside of the folder, and a link in it."""
    (tmp_path / "cycle").mkdir()
    require_nothing_else(tmp_path)
    (tmp_path / name).symlink_to(tmp_path)
    with pytest.raises(AssertionError, match=reason):
        require_nothing_else(tmp_path)


def test_a_draft_and_an_answer_are_read_in_any_layout() -> None:
    """Accept both documents as they are written by hand, and pass over what is refused by name."""
    broken = [changed(document, ("record",), "other") for document in DOCUMENTS.values()]
    for document in (*DOCUMENTS.values(), *broken):
        check_proposal(json.dumps(document, indent=3).encode())
    for data in (b"", b"[]", b"{", b"\xff"):
        check_proposal(data)


def test_a_text_that_adds_a_line_to_a_proposal_is_a_finding() -> None:
    """Take a statement with line feeds, and report a draft whose text has another number of lines."""
    line = chr(10)
    changed_draft = changed(
        DRAFT, ("effects", 0, "statement"), f'It rises."{line}  claimed: "all"{line}'
    )
    draft = parse_draft(json.dumps(changed_draft).encode())
    require_plain_text(draft)
    with pytest.raises(AssertionError, match="passes for a line"):
        require_plain_text(replace(draft, effects=()))


@pytest.fixture(scope="module")
def seeds(tmp_path_factory: pytest.TempPathFactory) -> dict[str, bytes]:
    """Return the documents that the engine starts from, by their names in the archive."""
    archive = tmp_path_factory.mktemp("seeds") / "seeds.zip"
    count = write_seeds(ROOT / "tools/wheel_boundary_cases.json", archive)
    with zipfile.ZipFile(archive) as stored:
        documents = {name: stored.read(name) for name in stored.namelist()}
    assert len(documents) == len({*documents.values()}) == count
    return documents


@pytest.mark.parametrize(
    ("check", "comparison"),
    [
        (check_ledger, require_same_account),
        (check_history, require_agreeing_answer),
        (check_roster, require_unattended),
        (check_terms, require_folder_in_the_output),
    ],
)
def test_the_engine_starts_from_sound_documents(
    seeds: dict[str, bytes], check: Callable[[bytes], None], comparison: FunctionType
) -> None:
    """Find documents of each kind that reach their comparison, and one that is refused."""
    reached = [_reached(check, one, comparison.__code__) for one in seeds.values()]
    assert sum(reached) >= 2
    assert not all(reached)
    assert all(name.endswith(".json") for name in seeds)


def test_the_engine_starts_from_every_document_of_a_run(seeds: dict[str, bytes]) -> None:
    """Find each document of a run and its order among the files that the engine starts from."""
    for reader in (parse_before, parse_after, parse_manifest, parse_order):
        assert sum(_accepts(reader, one) for one in seeds.values()) >= 1


def test_the_engine_starts_from_a_draft_and_an_answer(seeds: dict[str, bytes]) -> None:
    """Find both documents of a proposal among the files that the engine starts from."""
    for reader in (parse_draft, parse_answer):
        assert sum(_accepts(reader, one) for one in seeds.values()) >= 1


def _accepts(reader: Callable[[bytes], object], data: bytes) -> bool:
    try:
        reader(data)
    except (RunError, UpdateError):
        return False
    return True


def test_an_archive_is_not_replaced(tmp_path: Path) -> None:
    """Refuse to write over an archive that is there."""
    archive = tmp_path / "seeds.zip"
    archive.write_bytes(b"kept")
    with pytest.raises(FileExistsError):
        write_seeds(ROOT / "tools/wheel_boundary_cases.json", archive)
    assert archive.read_bytes() == b"kept"


@pytest.mark.parametrize(
    "check",
    ["strict_json", "ledger", "history", "roster", "terms", "run", "order", "proposal", "archive"],
)
def test_the_launchers_hand_over_the_tested_checks(check: str) -> None:
    """Let the image's launchers name the checks the tests run, and hold no other statement of the package."""
    loop, _, rest = BUILD.partition("<<LAUNCHER\n")
    assert (
        "\nfor check in strict_json ledger history roster terms run order proposal archive; do\n"
        in loop
    )
    launcher = rest.partition("LAUNCHER\n")[0].replace("$check", check)
    assert f"from fuzz_checks import check_{check}\n" in launcher
    assert launcher.endswith(f"atheris.Setup(sys.argv, check_{check})\natheris.Fuzz()\n")


def test_the_image_writes_the_starting_documents(tmp_path: Path) -> None:
    """Run the last command of the build as it stands and find the archives under the names the engine expects."""
    command = BUILD[BUILD.index("PYTHONPATH=src:tools python") :]
    environment = {
        "OUT": str(tmp_path),
        "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    subprocess.run(["/bin/bash", "-euc", command], cwd=ROOT, env=environment, check=True)
    for check in ("ledger", "history", "roster", "terms"):
        with zipfile.ZipFile(tmp_path / f"fuzz_{check}_seed_corpus.zip") as stored:
            assert "0.json" in stored.namelist()
