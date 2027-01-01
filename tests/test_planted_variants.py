# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the deciding programs and the cases that are made from numbers
"""Test that each deciding program gives the answer that is known from how a case was made."""

from __future__ import annotations

import filecmp
import json
import os
import shutil
from collections import Counter
from collections.abc import Generator, Iterable, Iterator
from pathlib import Path
from random import SystemRandom

import pytest

from planted_variants import DEFECTS, HARMLESS, Act, Variant, make
from probantia.act_programs import NoAnswerError
from probantia.event_json import read_events
from probantia.experiments import ExperimentError
from probantia.planted_cycles import PASSING
from probantia.run_error import RunError
from unattended_cycles import lead_whole_cycle
from whole_cycles import Whole

#: The numbers that every run takes, and how many it draws anew. ``make planted-variants`` takes many,
#: and each of its runs others.
COUNT = int(os.environ.get("PROBANTIA_PLANTED_COUNT", "120"))
FIRST = COUNT * int(os.environ.get("PROBANTIA_PLANTED_RUN", "0"))
FIXED = range(FIRST, FIRST + COUNT)
DRAWN = 40
#: How a program of this package ends without an answer.
ENDINGS = (NoAnswerError, ExperimentError, RunError)


@pytest.fixture(scope="module")
def led(tmp_path_factory: pytest.TempPathFactory) -> Generator[Path]:
    """Return the folder of a cycle that the loop has led to its end."""
    with pytest.MonkeyPatch.context() as patch:
        yield lead_whole_cycle(tmp_path_factory.mktemp("led"), patch).folder


def answer(case: Variant, folder: Path) -> str:
    """Let the program take its act, and say what became of the cycle."""
    try:
        outcome, _, _ = Whole(case.folder, read_events(case.history)).take(case.act, folder)
    except ENDINGS:
        return "refused"
    return "accepted" if outcome == PASSING[case.act] else "refused"


def answers(
    led: Path, place: Path, act: Act, numbers: Iterable[int]
) -> Iterator[tuple[int, Variant, str]]:
    """Make each case, let the program answer it, and leave nothing of it behind."""
    for number in numbers:
        case = make(led, place / "case", act, number)
        yield number, case, answer(case, place / "answer")
        shutil.rmtree(place / "case")
        shutil.rmtree(place / "answer")


@pytest.mark.parametrize("act", DEFECTS)
def test_every_numbered_case_gets_the_right_answer(led: Path, tmp_path: Path, act: Act) -> None:
    """Notice every defect and let every harmless change pass; name the number of a wrong answer.

    The report counts the answers for each kind. Its bound holds with 95 % for this mixture of kinds:
    with a greater rate of missed defects, so many right answers in a row come in one of 20 runs.
    """
    drawn = [SystemRandom().randrange(1_000_000, 1_000_000_000) for _ in range(DRAWN)]
    said = [
        (number, case.kind, case.right, answered, case.what)
        for number, case, answered in answers(led, tmp_path, act, [*FIXED, *drawn])
    ]
    wrong = [f"{act} {n}: {kind}, {what}, is {a}" for n, kind, right, a, what in said if a != right]
    defects = sum(right == "refused" for _, _, right, _, _ in said)
    report = {
        "act": act,
        "first": FIRST,
        "count": COUNT,
        "drawn": drawn,
        "answers": dict(sorted(Counter(f"{kind} {a}" for _, kind, _, a, _ in said).items())),
        "defects": defects,
        "wrong": wrong,
        "bound_without_a_wrong_answer": 1 - 0.05 ** (1 / defects),
    }
    folder = Path(os.environ.get("PROBANTIA_PLANTED_REPORTS", tmp_path))
    (folder / f"{act}.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    assert wrong == []
    seen = {kind for number, kind, _, _, _ in said if number in FIXED}
    assert seen == {one.__name__ for one in (*DEFECTS[act], *HARMLESS[act])}


@pytest.mark.parametrize("act", DEFECTS)
def test_a_number_makes_the_same_case_again(led: Path, tmp_path: Path, act: Act) -> None:
    """Make each case of ten numbers twice, and find the same history and the same files."""
    for number in range(10):
        one = make(led, tmp_path / f"{number}-one", act, number)
        two = make(led, tmp_path / f"{number}-two", act, number)
        assert (one.kind, one.what, one.history) == (two.kind, two.what, two.history)
        names = [str(path.relative_to(one.folder)) for path in one.folder.rglob("*")]
        assert sorted(names) == sorted(
            str(x.relative_to(two.folder)) for x in two.folder.rglob("*")
        )
        files = [name for name in names if (one.folder / name).is_file()]
        assert filecmp.cmpfiles(one.folder, two.folder, files, shallow=False)[1:] == ([], [])
