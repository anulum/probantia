# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of a planted challenge for a program that decides
"""Give installed programs archives of real cycles, sound ones and planted ones."""

from __future__ import annotations

import hashlib
import io
import json
import tarfile
from collections.abc import Callable, Generator, Mapping
from pathlib import Path
from typing import Any

import pytest

from cycle_documents import digest
from probantia.act_programs import ProgramError
from probantia.cycle_command import main as command
from probantia.cycle_folder import CycleFolderError
from probantia.events import EventError
from probantia.planted_cycles import (
    PASSING,
    CaseAnswer,
    Said,
    answer_challenge,
    unpack_cycle,
)
from probantia.steps import ActName
from unattended_cycles import OWN_ROSTER, RELEASE, lead_whole_cycle, now, terms
from whole_cycles import Whole, copy_of

SET: dict[str, Any] = {
    "schema_id": "probantia_experiments.planted_challenge_set.v1",
    "name": "scale",
    "subject": {"name": "own-programs", "sha256": RELEASE},
    "planter": "somebody",
    "realiser": "somebody.else",
    "rule": {
        "alpha": "0.05",
        "minimum_noticed": {"changed": "0.9"},
        "maximum_false_alarms": "0.1",
    },
    "commitment_sha256": digest("the key"),
}


@pytest.fixture(scope="module")
def led(tmp_path_factory: pytest.TempPathFactory) -> Generator[Path]:
    """Return the folder of a cycle that the loop has led to its end."""
    with pytest.MonkeyPatch.context() as patch:
        yield lead_whole_cycle(tmp_path_factory.mktemp("led"), patch).folder


@pytest.fixture
def whole(led: Path, tmp_path: Path) -> Whole:
    """Return a copy of the cycle that a test may change."""
    return copy_of(led, tmp_path / "cycle")


def packed(folder: Path) -> bytes:
    """Return a folder as the archive that a planter hands over."""
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as archive:
        archive.add(folder, arcname=".")
    return data.getvalue()


def before(whole: Whole, act: ActName) -> bytes:
    """Return the cycle as it waits for an act."""
    whole.before(act)
    whole.store()
    return packed(whole.folder)


def handed_over(place: Path, *cases: bytes, **changes: Any) -> Path:
    """Write the bundle of a challenge."""
    named = {hashlib.sha256(data).hexdigest(): data for data in cases}
    (place / "bundle/cases").mkdir(parents=True)
    for name, data in named.items():
        (place / "bundle/cases" / name).write_bytes(data)
    document = json.dumps({**SET, "cases": sorted(named), **changes})
    (place / "bundle/set.json").write_text(document, encoding="utf-8")
    return place / "bundle"


def answered(bundle: Path, act: ActName, program: str | None = None) -> tuple[CaseAnswer, ...]:
    """Let a program answer every case."""
    who = OWN_ROSTER[act] if program is None else program
    return answer_challenge(bundle, act, who, "third-seat", now).cases


def _output(whole: Whole) -> None:
    [table] = whole.folder.glob("runs/*/output/files/results/weights.csv")
    table.write_text("empty pan,1\nsample 1,6\nsample 2,8\n", encoding="utf-8")


def _no_table(whole: Whole) -> None:
    whole.cite("freeze_protocol", "freeze_record", terms(results="."))


def _other_replay(whole: Whole) -> None:
    whole.change("compare_replay", "replay_record", result="differs")


def _too_strong(whole: Whole) -> None:
    ceiling = {"reference": "physical", "strength": "prospective_confirmed"}
    whole.change("assemble_report", "report", ceiling=ceiling)


#: One defect for each act: the first ends the program, the others get its refusal.
PLANTED: Mapping[ActName, Callable[[Whole], None]] = {
    "check_custody": _output,
    "compare_replay": _no_table,
    "decide_admission": _other_replay,
    "decide_report": _too_strong,
}


@pytest.mark.parametrize("act", PASSING)
def test_a_sound_cycle_is_accepted_and_a_planted_one_refused(
    whole: Whole, tmp_path: Path, act: ActName
) -> None:
    """Answer both in the order of the set, and change nothing in the bundle."""
    sound = before(whole, act)
    PLANTED[act](whole)
    whole.store()
    planted = packed(whole.folder)
    wanted: dict[str, Said] = {hashlib.sha256(sound).hexdigest(): "accepted"}
    wanted[hashlib.sha256(planted).hexdigest()] = "refused"
    bundle = handed_over(tmp_path, planted, sound)
    said = answered(bundle, act)
    assert said == tuple(CaseAnswer(name, wanted[name]) for name in sorted(wanted))
    assert sorted(one.name for one in (bundle / "cases").iterdir()) == sorted(wanted)


def _archive(*members: tuple[str, bytes, bytes | None]) -> bytes:
    """Return an archive with members of a name, a kind and, for a file, its bytes."""
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as archive:
        for name, kind, content in members:
            member = tarfile.TarInfo(name)
            member.type = kind
            member.linkname = "cycle.json" if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE) else ""
            member.size = len(content or b"")
            archive.addfile(member, io.BytesIO(content or b""))
    return data.getvalue()


def _compressed(data: bytes) -> bytes:
    packed_again = io.BytesIO()
    with tarfile.open(fileobj=packed_again, mode="w:gz") as archive:
        archive.addfile(tarfile.TarInfo("cycle.json"))
    return packed_again.getvalue()


def _only_headers(count: int) -> bytes:
    """Return an archive of extended headers, each of which speaks about the next one."""
    kinds = (tarfile.XHDTYPE, tarfile.GNUTYPE_LONGNAME)
    members = [tarfile.TarInfo("header") for _ in range(count)]
    for at, member in enumerate(members):
        member.type = kinds[at % 2]
    return b"".join(member.tobuf(tarfile.USTAR_FORMAT) for member in members)


UNSEEN: dict[str, tuple[bytes, str]] = {
    "no archive": (b"a cycle" * 100, "no_archive"),
    "a compressed one": (_compressed(b""), "no_archive"),
    "a cut one": (_archive(("cycle.json", tarfile.REGTYPE, b"x" * 2000))[:1024], "no_archive"),
    "a chain of headers": (_only_headers(3000), "no_archive"),
    "a file without its folder": (
        _archive(("events/one", tarfile.REGTYPE, b"{}")),
        "no_archive",
    ),
    "a file twice": (_archive(*[("a", tarfile.REGTYPE, b"")] * 2), "no_archive"),
    "a symbolic link": (_archive(("a", tarfile.SYMTYPE, None)), "not_regular_file"),
    "a hard link": (_archive(("a", tarfile.LNKTYPE, None)), "not_regular_file"),
    "a pipe": (_archive(("a", tarfile.FIFOTYPE, None)), "not_regular_file"),
    "a file above": (_archive(("../a", tarfile.REGTYPE, b"")), "path_outside"),
    "a folder above": (_archive(("a/../../b", tarfile.DIRTYPE, None)), "path_outside"),
    "a path from the root": (_archive(("/a", tarfile.REGTYPE, b"")), "path_outside"),
    "nothing": (_archive(), "not_a_cycle"),
}


@pytest.mark.usefixtures("led")
def test_what_is_no_cycle_stays_unanswered(tmp_path: Path) -> None:
    """State for each case why the program never saw it, and go on with the next."""
    bundle = handed_over(tmp_path, *(data for data, _ in UNSEEN.values()))
    said = {one.sha256: (one.answer, one.reason) for one in answered(bundle, "check_custody")}
    for data, reason in UNSEEN.values():
        assert said[hashlib.sha256(data).hexdigest()] == ("unanswered", reason)
    assert len(said) == len(UNSEEN)
    assert not list(tmp_path.glob("a"))


def test_a_folder_comes_out_of_its_archive_as_it_went_in(tmp_path: Path) -> None:
    """Keep empty folders, the bytes and whether a file is a program, and nothing else."""
    source, target = tmp_path / "source", tmp_path / "target"
    (source / "runs/empty").mkdir(parents=True)
    for name, mode in (("cycle.json", 0o600), ("runs/program", 0o744)):
        (source / name).write_text(name, encoding="utf-8")
        (source / name).chmod(mode)
    target.mkdir()
    unpack_cycle(packed(source), target)
    found = {str(one.relative_to(target)): one for one in target.rglob("*")}
    assert sorted(found) == ["cycle.json", "runs", "runs/empty", "runs/program"]
    assert found["runs/program"].read_text(encoding="utf-8") == "runs/program"
    modes = {name: one.stat().st_mode & 0o777 for name, one in found.items() if one.is_file()}
    assert modes == {"cycle.json": 0o644, "runs/program": 0o755}


def test_a_cycle_that_does_not_wait_for_the_act_stays_unanswered(
    whole: Whole, tmp_path: Path
) -> None:
    """Hand over a cycle at another act, one out of order and one whose record was changed."""
    early = before(whole, "replay_run")
    whole.cited("give_verdict", "domain_verdict").write_bytes(b"x")
    changed = packed(whole.folder)
    whole.cited("give_verdict", "domain_verdict").unlink()
    whole.events = (whole.events[1], whole.events[0])
    whole.store()
    said = answered(handed_over(tmp_path, early, changed, packed(whole.folder)), "compare_replay")
    assert sorted(str(one.reason) for one in said) == ["altered", "not_awaited", "not_legal"]


def test_a_cycle_that_names_another_release_stays_unanswered(whole: Whole, tmp_path: Path) -> None:
    """Take no act with a program that the freeze does not name."""
    whole.before("check_custody")
    whole.release("check_custody", digest("another wheel"))
    whole.store()
    [said] = answered(handed_over(tmp_path, packed(whole.folder)), "check_custody")
    assert (said.answer, said.reason) == ("unanswered", "another_program")


@pytest.mark.parametrize(
    ("changes", "place"),
    [
        ({"schema_id": "probantia_experiments.planted_challenge_key.v1"}, "the set is no"),
        ({"subject": "own-programs"}, "the set.subject.sha256"),
        ({"subject": {"name": "own-programs"}}, "the set.subject.sha256"),
        ({"cases": ["one"]}, "the set.cases"),
        ({"cases": None}, "the set.cases"),
    ],
)
def test_a_set_of_another_form_is_refused(
    tmp_path: Path, changes: dict[str, Any], place: str
) -> None:
    """Name the member before any program is looked for."""
    with pytest.raises(EventError, match=place):
        answered(handed_over(tmp_path, b"", **changes), "check_custody", "no-such-program")


@pytest.mark.parametrize("text", ["[]", "{", '{"a": 1, "a": 2}'])
def test_a_set_that_is_no_strict_object_is_refused(tmp_path: Path, text: str) -> None:
    """Refuse an array, a cut text and a member that is there twice."""
    bundle = handed_over(tmp_path)
    (bundle / "set.json").write_text(text, encoding="utf-8")
    with pytest.raises(EventError):
        answered(bundle, "check_custody")


@pytest.mark.usefixtures("led")
def test_nothing_starts_before_the_bundle_is_checked(tmp_path: Path) -> None:
    """Refuse another release, an unknown program, a name, a changed case and one that is gone."""
    other = handed_over(tmp_path / "a", b"", subject={"sha256": digest("another wheel")})
    with pytest.raises(ProgramError, match="another_release"):
        answered(other, "check_custody")
    bundle = handed_over(tmp_path / "b", b"one", b"two")
    with pytest.raises(ProgramError, match="unknown_program"):
        answered(bundle, "check_custody", "no-such-program")
    with pytest.raises(EventError, match="runner"):
        answer_challenge(bundle, "check_custody", OWN_ROSTER["check_custody"], "Third Seat", now)
    first, second = sorted((bundle / "cases").iterdir())
    second.write_bytes(b"three")
    with pytest.raises(CycleFolderError, match="altered: a case"):
        answered(bundle, "check_custody")
    first.unlink()
    with pytest.raises(CycleFolderError, match="file_unavailable"):
        answered(bundle, "check_custody")


def said(*words: object) -> tuple[int, dict[str, Any]]:
    """Run the command and return its exit code and its report."""
    output = io.StringIO()
    code = command(["answer", *map(str, words)], output=output)
    document: dict[str, Any] = json.loads(output.getvalue())
    return code, document


def test_the_command_writes_the_answers_for_the_score(whole: Whole, tmp_path: Path) -> None:
    """Count the answers, state every reason, and never replace a file."""
    act: ActName = "check_custody"
    sound = before(whole, act)
    _output(whole)
    cases = {"accepted": sound, "refused": packed(whole.folder), "unanswered": b"no archive"}
    bundle, file = handed_over(tmp_path, *cases.values()), tmp_path / "answers.json"
    names = {hashlib.sha256(data).hexdigest(): answer for answer, data in cases.items()}
    words = (bundle, act, OWN_ROSTER["check_custody"], "third-seat", file)
    code, report = said(*words)
    data = file.read_bytes()
    value = json.loads((bundle / "set.json").read_bytes())
    canonical = json.dumps(value, separators=(",", ":"), sort_keys=True).encode()
    set_sha256 = hashlib.sha256(canonical).hexdigest()
    assert (code, report) == (
        0,
        {
            "status": "answered",
            "set_sha256": set_sha256,
            "answers_sha256": hashlib.sha256(data).hexdigest(),
            "accepted": 1,
            "refused": 1,
            "unanswered": [
                {"sha256": hashlib.sha256(b"no archive").hexdigest(), "reason": "no_archive"}
            ],
        },
    )
    assert json.loads(data) == {
        "schema_id": "probantia_experiments.planted_challenge_answers.v1",
        "set_sha256": set_sha256,
        "runner": "third-seat",
        "answers": [{"sha256": name, "answer": names[name]} for name in sorted(names)],
    }
    unavailable = {"status": "unavailable", "code": "file_unavailable"}
    for taken in (file, tmp_path / "absent/answers.json"):
        assert said(*words[:-1], taken) == (3, unavailable)
    assert file.read_bytes() == data


@pytest.mark.usefixtures("led")
def test_the_command_says_what_it_refuses(tmp_path: Path) -> None:
    """Give a code of its own to a set, a program, a file and an act that no program decides."""
    bundle, file = handed_over(tmp_path, b"case"), tmp_path / "answers.json"
    more = ("third-seat", file)
    code, report = said(bundle, "check_custody", "no-such-program", *more)
    assert (code, report["status"], report["code"]) == (5, "refused", "unknown_program")
    code, report = said(tmp_path, "check_custody", OWN_ROSTER["check_custody"], *more)
    assert (code, report["status"], report["code"]) == (3, "unavailable", "file_unavailable")
    code, report = said(bundle, "check_custody", OWN_ROSTER["check_custody"], "Third Seat", file)
    assert (code, report["status"]) == (2, "unreadable")
    assert said(bundle, "replay_run", OWN_ROSTER["replay_run"], *more)[0] == 4
    # Whether there is a place for the answers is asked before anything is read.
    taken = tmp_path / "taken"
    taken.write_bytes(b"")
    unavailable = (3, {"status": "unavailable", "code": "file_unavailable"})
    for place in (taken, tmp_path / "absent/answers.json"):
        absent = tmp_path / "no-bundle"
        words = ("check_custody", OWN_ROSTER["check_custody"], "third-seat", place)
        assert said(absent, *words) == unavailable
    long = tmp_path / ("x" * 300)
    assert said(bundle, "check_custody", OWN_ROSTER["check_custody"], "third-seat", long)[0] == 3
    assert not file.exists()
