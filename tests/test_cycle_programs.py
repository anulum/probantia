# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of what the programs of a cycle refuse
"""Change one thing in a whole cycle, and ask the program that has to notice it."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable, Generator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest

from probantia.act_programs import NoAnswerError
from probantia.admission_program import decide_by_gates
from probantia.cycle_folder import read_cycle
from probantia.event_json import write_events
from probantia.events import Citation, Event, FreezeTerms, Party
from probantia.report_programs import hold_report_to_receipt, report_within_ceiling
from probantia.run_programs import (
    check_run_custody,
    compare_with_experiment,
    open_run_output,
    replay_run,
)
from probantia.steps import ActName, Evidence
from unattended_cycles import lead_whole_cycle, terms
from weighings import SCORER

PROGRAMS: dict[ActName, Any] = {
    "open_outcomes": open_run_output,
    "check_custody": check_run_custody,
    "replay_run": replay_run,
    "compare_replay": compare_with_experiment,
    "decide_admission": decide_by_gates,
    "assemble_report": report_within_ceiling,
    "decide_report": hold_report_to_receipt,
}


@dataclass
class Whole:
    """A copy of a cycle that went from its hypothesis to the decision about its report."""

    folder: Path
    events: tuple[Event, ...]

    def before(self, act: ActName) -> None:
        """Forget the newest event with an act and everything after it."""
        at = max(place for place, one in enumerate(self.events) if one.act == act)
        self.events = self.events[:at]

    def cite(self, act: ActName, kind: Evidence, data: bytes) -> None:
        """Let the newest event with an act cite and keep another record."""
        sha256 = hashlib.sha256(data).hexdigest()
        (self.folder / "records" / sha256).write_bytes(data)
        at = max(place for place, one in enumerate(self.events) if one.act == act)
        records = tuple(
            Citation(one.kind, sha256) if one.kind == kind else one
            for one in self.events[at].records
        )
        changed = replace(self.events[at], records=records)
        self.events = (*self.events[:at], changed, *self.events[at + 1 :])

    def cited(self, act: ActName, kind: Evidence) -> Path:
        """Return the file of a cited record."""
        event = [one for one in self.events if one.act == act][-1]
        [sha256] = [one.sha256 for one in event.records if one.kind == kind]
        return self.folder / "records" / sha256

    def change(self, act: ActName, kind: Evidence, **members: Any) -> None:
        """Change members of a record that a program wrote, and cite the result."""
        document = json.loads(self.cited(act, kind).read_bytes())
        self.cite(act, kind, json.dumps({**document, **members}).encode())

    def take(self, act: ActName, folder: Path) -> tuple[str, list[dict[str, Any]], Any]:
        """Call the program for an act and return its outcome, its records and its terms."""
        folder.mkdir()
        answer = PROGRAMS[act](
            act, write_events(self.events), cycle=self.folder.absolute(), folder=folder
        )
        said = [json.loads((folder / path).read_bytes()) for _, path in answer.records]
        return answer.outcome, said, answer.terms


@pytest.fixture(scope="module")
def led(tmp_path_factory: pytest.TempPathFactory) -> Generator[Path]:
    """Return the folder of a cycle that the loop has led to its end."""
    with pytest.MonkeyPatch.context() as patch:
        yield lead_whole_cycle(tmp_path_factory.mktemp("led"), patch).folder


@pytest.fixture
def whole(led: Path, tmp_path: Path) -> Whole:
    """Return a copy of the cycle that a test may change."""
    folder = tmp_path / "cycle"
    shutil.copytree(led, folder, symlinks=True)
    return Whole(folder, read_cycle(folder).events)


def test_each_program_gives_the_same_answer_again(whole: Whole) -> None:
    """Take every act of the copy once more, from the last one back to the first."""
    for act in reversed(PROGRAMS):
        event = [one for one in whole.events if one.act == act][-1]
        whole.before(act)
        outcome, said, _ = whole.take(act, whole.folder / "work" / act)
        assert (outcome, len(said)) == (event.outcome, 1)


def _output(whole: Whole) -> None:
    [table] = whole.folder.glob("runs/*/output/files/results/weights.csv")
    table.write_text("empty pan,1\nsample 1,6\nsample 2,8\n", encoding="utf-8")


def _no_run(whole: Whole) -> None:
    [run] = whole.folder.glob("runs/*")
    shutil.rmtree(run)


def _record(act: ActName, kind: Evidence, data: bytes) -> Callable[[Whole], None]:
    return lambda whole: whole.cite(act, kind, data)


def _member(act: ActName, kind: Evidence, **members: Any) -> Callable[[Whole], None]:
    return lambda whole: whole.change(act, kind, **members)


def _terms(**changes: Any) -> Callable[[Whole], None]:
    return _record("freeze_protocol", "freeze_record", terms(**changes))


def _other_bytes(act: ActName, kind: Evidence) -> Callable[[Whole], None]:
    def change(whole: Whole) -> None:
        whole.cited(act, kind).write_bytes(b"x")

    return change


def _gone(act: ActName, kind: Evidence) -> Callable[[Whole], None]:
    return lambda whole: whole.cited(act, kind).unlink()


def _no_order(whole: Whole) -> None:
    for path in (whole.folder / "records").iterdir():
        if b"probantia.run_order.v1" in path.read_bytes():
            path.unlink()


def _other_order(whole: Whole) -> None:
    for path in (whole.folder / "records").iterdir():
        data = path.read_bytes()
        if b"probantia.run_order.v1" in data:
            document = json.loads(data)
            path.unlink()
            path.write_text(json.dumps({**document, "attempt_id": "other"}), encoding="utf-8")


def _without(act: ActName) -> Callable[[Whole], None]:
    def change(whole: Whole) -> None:
        whole.events = tuple(one for one in whole.events if one.act != act)

    return change


def _absent(whole: Whole) -> None:
    """Let the opening cite a statement of absence in place of its record."""
    at = max(place for place, one in enumerate(whole.events) if one.act == "open_outcomes")
    changed = replace(
        whole.events[at],
        outcome="missing",
        records=(Citation("statement_of_absence", "5" * 64),),
    )
    whole.events = (*whole.events[:at], changed, *whole.events[at + 1 :])


def _software(*digests: str) -> Callable[[Whole], None]:
    def change(whole: Whole) -> None:
        whole.events = tuple(
            replace(one, terms=replace(one.terms, software_sha256s=digests))
            if isinstance(one.terms, FreezeTerms)
            else one
            for one in whole.events
        )

    return change


def _no_scorer(whole: Whole) -> None:
    (whole.folder / "records" / hashlib.sha256(SCORER).hexdigest()).unlink()


GATE = {"distribution": "probantia", "version": "0.0.0", "commit_sha": "0" * 40}
REFUSED: dict[str, tuple[ActName, Callable[[Whole], None], str]] = {
    "a changed output": ("open_outcomes", _output, "the run is altered"),
    "no run": ("open_outcomes", _no_run, "no run in the folder"),
    "another manifest": (
        "open_outcomes",
        _record("finish_run", "run_manifest", b"{}"),
        "the run is altered",
    ),
    "a foreign opening": (
        "check_custody",
        _record("open_outcomes", "opening_record", b"{}"),
        "were not opened by a program",
    ),
    "another opening": (
        "check_custody",
        _member("open_outcomes", "opening_record", output_sha256="0" * 64),
        "not the one that was opened",
    ),
    "a changed verdict": (
        "check_custody",
        _other_bytes("give_verdict", "domain_verdict"),
        "has other bytes",
    ),
    "no order": ("replay_run", _no_order, "does not keep the order"),
    "another order": ("replay_run", _other_order, "does not keep the order"),
    "no request": ("replay_run", _without("request_execution"), "cites no execution_request"),
    "no opening": ("check_custody", _absent, "cites no opening_record"),
    "a foreign replay": (
        "compare_replay",
        _record("replay_run", "replay_output", b"[]"),
        "was not replayed by a program",
    ),
    "a replay without a folder": (
        "compare_replay",
        _member("replay_run", "replay_output", replay_folder=7),
        "names no folder",
    ),
    "a replay elsewhere": (
        "compare_replay",
        _member("replay_run", "replay_output", replay_folder="../../led"),
        "outside the cycle",
    ),
    "a broken experiment": ("compare_replay", _terms(experiment="broken", results="."), "a fault"),
    "another plan": ("compare_replay", _terms(plan_sha256="3" * 64), "another plan"),
    "another plan at the gates": ("decide_admission", _terms(plan_sha256="3" * 64), "another plan"),
    "a broken experiment at the gates": (
        "decide_admission",
        _terms(experiment="broken", results="."),
        "a fault",
    ),
    "refused results": ("decide_admission", _terms(results="."), "refuses the results: no_weights"),
    "another gate": ("decide_admission", _terms(gate=GATE), "another release"),
    "another scorer": ("decide_admission", _software("4" * 64), "does not name the scorer"),
    "no scorer": ("decide_admission", _no_scorer, "does not keep"),
    "no verdict": ("decide_admission", _gone("give_verdict", "domain_verdict"), "does not keep"),
    "a changed comparison": (
        "decide_admission",
        _other_bytes("compare_replay", "replay_record"),
        "has other bytes",
    ),
    "a foreign report": (
        "decide_report",
        _record("assemble_report", "report", b"{}"),
        "not written in the form",
    ),
    "another count": (
        "decide_report",
        _member("assemble_report", "report", counts={}),
        "something else: counts",
    ),
    "more in the report": (
        "decide_report",
        _member("assemble_report", "report", praise="splendid"),
        "something else: more",
    ),
}


@pytest.mark.parametrize("name", REFUSED)
def test_what_is_not_as_recorded_ends_the_program(whole: Whole, tmp_path: Path, name: str) -> None:
    """Take an act after one change, and get no answer but the reason."""
    act, change, reason = REFUSED[name]
    whole.before(act)
    change(whole)
    with pytest.raises(NoAnswerError, match=reason):
        whole.take(act, tmp_path / "answer")


def test_a_replay_that_breaks_is_none(whole: Whole, tmp_path: Path) -> None:
    """End the program when the repeated run fails."""
    whole.before("replay_run")
    place = tmp_path / "breaks"
    whole.folder.rename(tmp_path / "moved")
    place.mkdir()
    (tmp_path / "moved").rename(place / "cycle")
    whole.folder = place / "cycle"
    with pytest.raises(NoAnswerError, match="no complete run"):
        whole.take("replay_run", whole.folder / "again")


@pytest.mark.parametrize(
    ("members", "outcome"),
    [
        (
            {"ceiling": {"reference": "simulator", "strength": "internal_development"}},
            "reference_overreach",
        ),
        (
            {"ceiling": {"reference": "physical", "strength": "prospective_confirmed"}},
            "strength_overreach",
        ),
        ({"ceiling": None}, "reference_overreach"),
        ({"use": {}}, "use_not_covered_by_rights"),
    ],
)
def test_a_report_beyond_its_receipt_is_refused(
    whole: Whole, tmp_path: Path, members: dict[str, Any], outcome: str
) -> None:
    """Give the refusal of the table for a claim or a use that nobody admitted."""
    whole.before("decide_report")
    whole.change("assemble_report", "report", **members)
    assert whole.take("decide_report", tmp_path / "answer")[0] == outcome


def test_a_replay_that_differs_is_refused_by_the_gates(whole: Whole, tmp_path: Path) -> None:
    """Keep the receipt of the refusal, and let no report follow from it."""
    whole.before("decide_admission")
    whole.change("compare_replay", "replay_record", result="differs")
    outcome, [receipt], stated = whole.take("decide_admission", tmp_path / "answer")
    assert (outcome, stated) == ("refused", None)
    assert receipt["payload"]["ground"] == "replay_not_reproduced"


def submitted(whole: Whole, folder: Path) -> dict[str, Any]:
    """Take the admission and return the submission that the program has written."""
    whole.take("decide_admission", folder)
    found: dict[str, Any] = json.loads((folder / "submission.json").read_bytes())
    return found


def frozen(whole: Whole, **changes: Any) -> Event:
    """Return the freeze of a cycle with other terms."""
    [event] = [one for one in whole.events if one.act == "freeze_protocol"]
    assert isinstance(event.terms, FreezeTerms)
    return replace(event, terms=replace(event.terms, **changes))


def test_the_submission_states_what_the_cycle_shows(whole: Whole, tmp_path: Path) -> None:
    """Take the counts from the experiment and the relations from the parties of the freeze."""
    whole.before("decide_admission")
    stated = submitted(whole, tmp_path / "first")
    counts = {name: stated["cohort"][name] for name in ("enrolled", "paired", "scored_zero")}
    assert counts == {"enrolled": 3, "paired": 2, "scored_zero": 1}
    assert stated["replay"]["agreed"] is True
    author = frozen(whole).terms
    assert isinstance(author, FreezeTerms)
    far = Party("far-away", "another-vendor")
    for at, (evaluator, custodian, words) in enumerate(
        (
            (author.author, far, ("same_seat", "distinct_vendor")),
            (far, author.author, ("distinct_vendor", "none_or_author")),
        )
    ):
        other = frozen(whole, evaluator=evaluator, custodian=custodian)
        whole.events = tuple(other if one.act == other.act else one for one in whole.events)
        procedure = submitted(whole, tmp_path / f"more-{at}")["procedure"]
        assert (procedure["evaluator"], procedure["custodian"]) == words


def test_only_the_newest_freeze_counts(whole: Whole, tmp_path: Path) -> None:
    """Pass over an earlier freeze with another scorer and other terms."""
    whole.before("decide_admission")
    older = replace(
        frozen(whole, software_sha256s=("4" * 64,)),
        records=(Citation("freeze_record", "4" * 64),),
    )
    whole.events = (older, *whole.events)
    outcome, _, stated = whole.take("decide_admission", tmp_path / "answer")
    owner = frozen(replace(whole, events=whole.events[1:])).terms
    assert isinstance(owner, FreezeTerms)
    assert outcome == "admitted"
    assert stated["rights_authority"] == {
        "role": "domain_owner",
        "party": {"name": owner.domain_owner.name, "vendor": owner.domain_owner.vendor},
    }


def test_what_an_experiment_cannot_tell_is_not_reproduced(whole: Whole, tmp_path: Path) -> None:
    """Compare two folders without a table of weights."""
    whole.before("compare_replay")
    whole.cite("freeze_protocol", "freeze_record", terms(results="."))
    outcome, [compared], _ = whole.take("compare_replay", tmp_path / "answer")
    assert (outcome, compared["result"]) == ("not_reproduced", "undecided")


@pytest.mark.parametrize("late", [True, False])
def test_a_late_registration_lowers_what_was_sealed(
    whole: Whole, tmp_path: Path, late: bool
) -> None:
    """State that the labels were open when the forecasts were registered after the run or never."""
    whole.before("decide_admission")
    [registered] = [one for one in whole.events if one.act == "register_forecasts"]
    whole.events = tuple(one for one in whole.events if one != registered)
    if late:
        whole.events = (*whole.events, registered)
    stated = submitted(whole, tmp_path / "answer")["procedure"]
    assert stated["openings"] == {
        "sealed_until_after_registration": 0,
        "opened_before_registration": 2,
        "missing": 0,
    }


def test_no_report_follows_from_a_refusal(whole: Whole, tmp_path: Path) -> None:
    """Refuse to write a report about evidence that was not admitted."""
    whole.before("assemble_report")
    last = whole.events[-1]
    assert last.act == "decide_admission"
    whole.events = (*whole.events[:-1], replace(last, outcome="refused", terms=None))
    with pytest.raises(NoAnswerError, match="was admitted"):
        whole.take("assemble_report", tmp_path / "answer")
