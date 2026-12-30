# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — command of the proposals
"""Propose a change and answer it through the command, with files as a user has them."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest
from probantia_admission.payload import ModelAnswer
from probantia_admission.record import (
    Edge,
    Node,
    load_record,
    record_sha256,
    store_record,
    verify_edge,
)

from probantia.command import main as probantia
from probantia.model_update import expected_effect, propose
from probantia.update_command import main
from probantia.update_json import MAX_DOCUMENT_BYTES, parse_draft
from run_documents import changed
from update_documents import (
    ANSWER,
    DAMPING,
    DRAFT,
    PROPOSER,
    TRANSPORT,
    decision,
    disposition,
    receipt,
)

DATA = json.dumps(DRAFT).encode()
INVALID = {"code": "invalid_arguments", "status": "invalid_invocation"}


def _run(*arguments: str | Path) -> tuple[int, dict[str, Any]]:
    """Run the command and return its exit code and its one report."""
    stream = io.StringIO()
    code = main([str(one) for one in arguments], output=stream)
    assert stream.getvalue().count("\n") == 1
    return code, json.loads(stream.getvalue())


class Desk:
    """The files of somebody who proposes: the draft, its receipts and a folder for the records."""

    def __init__(self, place: Path) -> None:
        self.place = place
        self.draft = place / "draft.json"
        self.draft.write_bytes(DATA)
        self.receipts = [self.record(DAMPING), self.record(TRANSPORT)]
        self.folder = place / "records"
        self.folder.mkdir()

    @property
    def proposal(self) -> Node:
        """The proposal that the draft makes, asked for in a test and never in the fixture."""
        return propose(parse_draft(DATA), [DAMPING, TRANSPORT])[0]

    @property
    def proposed(self) -> str:
        """The identity of the proposal."""
        return record_sha256(self.proposal)

    @property
    def edges(self) -> tuple[Edge, ...]:
        """The edges from the proposal to the receipts."""
        return propose(parse_draft(DATA), [DAMPING, TRANSPORT])[1]

    def record(self, record: Node | Edge) -> Path:
        """Store a record beside the draft."""
        path = self.place / f"{record_sha256(record)}.json"
        store_record(record, path)
        return path

    def answer(self, **changes: Any) -> Path:
        """Write an answer to the proposal of the draft."""
        path = self.place / "answer.json"
        document = {**ANSWER, "proposal_sha256": self.proposed, **changes}
        path.write_text(json.dumps(document), encoding="utf-8")
        return path

    def written(self) -> dict[str, Node | Edge]:
        """Read back every record of the folder by its name."""
        return {path.stem: load_record(path) for path in self.folder.iterdir()}


@pytest.fixture
def desk(tmp_path: Path) -> Desk:
    """Lay out the draft and its receipts."""
    return Desk(tmp_path)


def test_check_says_that_the_receipts_carry_the_proposal_and_writes_nothing(desk: Desk) -> None:
    """Name the proposal that would be written, with its text."""
    code, report = _run("check", desk.draft, *desk.receipts)
    assert code == 0
    assert report == {
        "status": "carried",
        "faults": [],
        "expected_effect": expected_effect(parse_draft(DATA).effects),
        "proposal_sha256": desk.proposed,
    }
    assert desk.written() == {}


def test_check_lists_every_fault(desk: Desk) -> None:
    """Report a receipt that nobody names and a withdrawal in one answer."""
    first = record_sha256(DAMPING)
    withdrawn = desk.record(disposition(first, "withdrawn"))
    weak = receipt("weak")
    code, report = _run("check", desk.draft, *desk.receipts, withdrawn, desk.record(weak))
    assert (code, report["status"], report["proposal_sha256"]) == (5, "refused", None)
    assert report["faults"] == [
        {"code": "receipt_unused", "quantity": None, "subject": record_sha256(weak)},
        {"code": "receipt_withdrawn", "quantity": "damping rate", "subject": first},
    ]


def test_write_stores_the_proposal_with_its_edges(desk: Desk) -> None:
    """Name each file by its digest, and find the same files when it is asked again."""
    code, report = _run("write", desk.draft, desk.folder, *desk.receipts)
    edges = [record_sha256(edge) for edge in desk.edges]
    assert code == 0
    assert report == {
        "status": "stored",
        "node": {"sha256": desk.proposed, "written": True},
        "edges": [{"sha256": sha256, "written": True} for sha256 in edges],
    }
    assert desk.written() == {
        desk.proposed: desk.proposal,
        **dict(zip(edges, desk.edges, strict=True)),
    }
    code, again = _run("write", desk.draft, desk.folder, *desk.receipts[::-1])
    assert code == 0
    assert again == {
        "status": "stored",
        "node": {"sha256": desk.proposed, "written": False},
        "edges": [{"sha256": sha256, "written": False} for sha256 in edges],
    }


def test_a_refused_proposal_writes_nothing(desk: Desk) -> None:
    """Say which rule refused the draft, and leave the folder empty."""
    code, report = _run("write", desk.draft, desk.folder, desk.receipts[0])
    assert (code, report["status"], report["code"]) == (5, "refused", "receipt_missing")
    assert desk.written() == {}


@pytest.mark.parametrize("content", [b"{}", None], ids=["another file", "another record"])
def test_a_file_under_the_name_of_a_record_is_kept(desk: Desk, content: bytes | None) -> None:
    """Refuse to replace what somebody else stored, and write no edge without its proposal."""
    taken = desk.folder / f"{desk.proposed}.json"
    if content is None:
        store_record(DAMPING, taken)
    else:
        taken.write_bytes(content)
    before = taken.read_bytes()
    code, report = _run("write", desk.draft, desk.folder, *desk.receipts)
    assert (code, report["status"]) == (2, "occupied")
    assert report["code"] == ("record_exists" if content is None else "missing_field")
    assert [path.name for path in desk.folder.iterdir()] == [taken.name]
    assert taken.read_bytes() == before


def test_answers_are_stored_until_one_settles_the_proposal(desk: Desk) -> None:
    """Defer a proposal, reject it, and take no answer after that."""
    asked = desk.record(desk.proposal)
    code, first = _run("answer", desk.answer(decision="deferred"), desk.folder, asked)
    assert (code, first["status"]) == (0, "stored")
    deferred = desk.folder / f"{first['node']['sha256']}.json"
    rejected = desk.answer(decision="rejected")
    code, second = _run("answer", rejected, desk.folder, asked, deferred)
    assert (code, second["status"]) == (0, "stored")
    records = desk.written()
    assert len(records) == 4
    answers: list[tuple[dict[str, Any], ModelAnswer]] = [(first, "deferred"), (second, "rejected")]
    for report, said in answers:
        node = records[report["node"]["sha256"]]
        assert node == decision(desk.proposed, said)
        (edge,) = report["edges"]
        verify_edge(records[edge["sha256"]], node, desk.proposal)
    settled = desk.folder / f"{second['node']['sha256']}.json"
    accepted = desk.answer(decision="accepted")
    code, third = _run("answer", accepted, desk.folder, asked, deferred, settled)
    assert (code, third["status"], third["code"]) == (5, "refused", "answered_already")
    assert len(desk.written()) == 4


def test_nobody_answers_the_own_proposal(desk: Desk) -> None:
    """Refuse the role that proposed, and store nothing."""
    code, report = _run(
        "answer", desk.answer(owner_role_id=PROPOSER), desk.folder, desk.record(desk.proposal)
    )
    assert (code, report["status"], report["code"]) == (5, "refused", "own_proposal")
    assert desk.written() == {}


def test_a_file_that_gives_nothing_is_named_by_its_place(desk: Desk) -> None:
    """Say which argument cannot be read, for a missing, a broken and an unfitting file."""
    broken = desk.place / "broken.json"
    broken.write_bytes(json.dumps(changed(DRAFT, ("model",), "")).encode())
    absent = desk.place / "absent.json"
    link = desk.place / "link.json"
    link.symlink_to(desk.draft)
    asked, answer = desk.record(desk.proposal), desk.answer()
    first, second = desk.receipts
    cases: list[tuple[list[str | Path], int, str, int, str]] = [
        (["check", absent, first], 3, "unavailable", 1, "file_unavailable"),
        (["check", broken, first], 2, "unreadable", 1, "invalid_value"),
        (["check", link, first], 2, "unreadable", 1, "not_regular_file"),
        (["check", answer, first], 2, "unreadable", 1, "invalid_value"),
        (["check", desk.draft, first, absent], 3, "unavailable", 3, "file_unavailable"),
        (["check", desk.draft, desk.draft], 2, "unreadable", 2, "missing_field"),
        (
            ["write", desk.draft, desk.folder, first, second, absent],
            3,
            "unavailable",
            5,
            "file_unavailable",
        ),
        (["answer", desk.draft, desk.folder, asked], 2, "unreadable", 1, "invalid_value"),
        (["answer", answer, desk.folder, absent], 3, "unavailable", 3, "file_unavailable"),
        (["answer", answer, desk.folder, asked, absent], 3, "unavailable", 4, "file_unavailable"),
    ]
    for arguments, exit_code, status, at, reason in cases:
        code, report = _run(*arguments)
        assert (code, report["status"], report["argument"]) == (exit_code, status, at), arguments
        assert report["code"] == reason
    assert desk.written() == {}


def test_a_document_that_is_too_long_is_refused(desk: Desk) -> None:
    """Refuse the first byte too many, and never read a document as if it ended before."""
    desk.draft.write_bytes(DATA + b" " * (MAX_DOCUMENT_BYTES - len(DATA)))
    assert _run("check", desk.draft, *desk.receipts)[0] == 0
    desk.draft.write_bytes(DATA + b" " * (MAX_DOCUMENT_BYTES + 1 - len(DATA)))
    code, report = _run("check", desk.draft, *desk.receipts)
    assert (code, report["status"], report["code"]) == (2, "unreadable", "document_too_large")


def test_a_folder_that_is_not_there_is_no_place_for_records(desk: Desk) -> None:
    """Create no folder that nobody asked for."""
    missing = desk.place / "nowhere"
    code, report = _run("write", desk.draft, missing, *desk.receipts)
    assert (code, report) == (3, {"status": "unavailable", "code": "folder_unavailable"})
    assert not missing.exists()


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["check"],
        ["check", "draft"],
        ["write", "draft", "folder"],
        ["answer", "answer", "folder"],
        ["propose", "draft", "folder", "record"],
    ],
)
def test_other_arguments_are_refused(arguments: list[str]) -> None:
    """Refuse a command without a record and an unknown word."""
    assert _run(*arguments) == (4, INVALID)


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_help_prints_the_usage(flag: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Print the three commands, also through the command of the project."""
    assert probantia(["proposal", flag]) == 0
    usage = capsys.readouterr().out
    assert usage.startswith("usage: probantia proposal check DRAFT RECORD...")
    assert "Exit 0 carried or stored" in usage


def test_the_process_arguments_are_the_default(
    desk: Desk, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Read the arguments of the process and write to its standard output."""
    arguments = ["check", desk.draft, *desk.receipts]
    monkeypatch.setattr("sys.argv", ["probantia", *map(str, arguments)])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["status"] == "carried"


def test_a_report_that_cannot_be_written_is_no_success(desk: Desk) -> None:
    """Turn a zero into three on a closed output, and keep a higher code."""
    closed = io.StringIO()
    closed.close()
    assert main(["check", str(desk.draft), *map(str, desk.receipts)], output=closed) == 3
    assert main(["check", str(desk.draft), str(desk.receipts[0])], output=closed) == 5
