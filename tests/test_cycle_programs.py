# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of what the programs of a cycle refuse
"""Change one thing in a whole cycle, and ask the program that has to notice it."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable, Generator
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from probantia_admission.record import ArtifactIdentity, Edge, record_bytes

from probantia._strict_json import canonical_bytes
from probantia.act_programs import NoAnswerError
from probantia.cycle_folder import read_cycle
from probantia.events import (
    AdmissionTerms,
    Ceiling,
    Citation,
    Event,
    FreezeTerms,
    Party,
    Strength,
)
from probantia.steps import ActName, Evidence
from time_stamps import Authority
from unattended_cycles import lead_whole_cycle, terms
from weighings import SCORER
from whole_cycles import PROGRAMS, Whole, copy_of


def test_the_programs_lead_a_study_to_the_decision_about_its_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lead the whole cycle in a test, so that a program that breaks it fails here and in no fixture."""
    last = read_cycle(lead_whole_cycle(tmp_path, monkeypatch).folder).events[-1]
    assert (last.act, last.outcome) == ("decide_report", "admissible")


@pytest.fixture(scope="module")
def led(tmp_path_factory: pytest.TempPathFactory) -> Generator[Path]:
    """Return the folder of a cycle that the loop has led to its end."""
    with pytest.MonkeyPatch.context() as patch:
        yield lead_whole_cycle(tmp_path_factory.mktemp("led"), patch).folder


@pytest.fixture
def whole(led: Path, tmp_path: Path) -> Whole:
    """Return a copy of the cycle that a test may change."""
    return copy_of(led, tmp_path / "cycle")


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


def _member(act: ActName, kind: Evidence, /, **members: Any) -> Callable[[Whole], None]:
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


def _named_as_replay(copy: bool) -> Callable[[Whole], None]:
    """Let the record of the replay name the run itself, or a copy of it."""

    def change(whole: Whole) -> None:
        [run] = whole.folder.glob("runs/*")
        place = whole.folder / "work/again" if copy else run
        if copy:
            shutil.copytree(run, place)
        whole.change(
            "replay_run",
            "replay_output",
            replay_folder=str(place.relative_to(whole.folder)),
            replay_manifest_sha256=whole.cited("finish_run", "run_manifest").name,
        )

    return change


def _claimed(strength: str) -> Callable[[Whole], None]:
    """Let the history and the report claim a strength that the receipt does not state."""

    def change(whole: Whole) -> None:
        at = max(place for place, one in enumerate(whole.events) if one.act == "decide_admission")
        stated = whole.events[at].terms
        assert isinstance(stated, AdmissionTerms)
        ceiling = Ceiling("physical", cast("Strength", strength))
        admission = replace(whole.events[at], terms=replace(stated, ceiling=ceiling))
        whole.events = (*whole.events[:at], admission, *whole.events[at + 1 :])
        claim = {"reference": "physical", "strength": strength}
        whole.change("assemble_report", "report", ceiling=claim)

    return change


def _refused(whole: Whole) -> None:
    """Let the newest decision about the evidence be a refusal, which states no ceiling."""
    whole.events = tuple(
        replace(one, outcome="refused", terms=None) if one.act == "decide_admission" else one
        for one in whole.events
    )


def _receipt(**members: Any) -> Callable[[Whole], None]:
    """Let the admission cite the receipt with other members of its payload."""

    def change(whole: Whole) -> None:
        receipt = json.loads(whole.cited("decide_admission", "admission_receipt").read_bytes())
        receipt["payload"].update(members)
        whole.cite("decide_admission", "admission_receipt", canonical_bytes(receipt))

    return change


def _true_for_one(whole: Whole) -> None:
    """Write ``true`` in the place of a count of one, which is equal for the interpreter."""
    report = json.loads(whole.cited("assemble_report", "report").read_bytes())
    counts = {name: True if count == 1 else count for name, count in report["counts"].items()}
    assert counts == report["counts"]
    whole.change("assemble_report", "report", counts=counts)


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
EDGE = Edge(
    ArtifactIdentity("probantia", "0.0.0", "0" * 40, "role-gate"),
    "references",
    "1" * 64,
    "2" * 64,
    None,
)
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
    "the run as its own replay": ("compare_replay", _named_as_replay(copy=False), "no repetition"),
    "a copy of the run as its replay": (
        "compare_replay",
        _named_as_replay(copy=True),
        "no repetition",
    ),
    "a replay of another run": (
        "compare_replay",
        _member("replay_run", "replay_output", run_manifest_sha256="0" * 64),
        "repeats another run",
    ),
    "the replay of another act": (
        "compare_replay",
        _member("replay_run", "replay_output", act="open_outcomes"),
        "was not replayed by a program",
    ),
    "no results to compare": ("compare_replay", _terms(results="absent"), "no folder with"),
    "no results at the gates": ("decide_admission", _terms(results="absent"), "no folder with"),
    "a foreign comparison": (
        "decide_admission",
        _member("compare_replay", "replay_record", act="replay_run"),
        "was not compared by a program",
    ),
    "a comparison of other results": (
        "decide_admission",
        _member("compare_replay", "replay_record", first_sha256="0" * 64),
        "one of other results",
    ),
    "a comparison under another plan": (
        "decide_admission",
        _member("compare_replay", "replay_record", plan_sha256="0" * 64),
        "of another plan",
    ),
    "a broken experiment": ("compare_replay", _terms(experiment="broken", results="."), "a fault"),
    "another plan": ("compare_replay", _terms(plan_sha256="3" * 64), "has another plan"),
    "another plan at the gates": (
        "decide_admission",
        _terms(plan_sha256="3" * 64),
        "has another plan",
    ),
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
    "no certificates": (
        "decide_admission",
        _terms(anchor={"tier": "external_independent", "roots_sha256": "6" * 64}),
        "does not keep",
    ),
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
    "a report of another act": (
        "decide_report",
        _member("assemble_report", "report", act="decide_report"),
        "not written in the form",
    ),
    "true for a count of one": ("decide_report", _true_for_one, "something else: counts"),
    "a claim above the receipt": (
        "decide_report",
        _claimed("prospective_confirmed"),
        "another ceiling than the receipt",
    ),
    "a receipt about other evidence": (
        "decide_report",
        _receipt(verified_digests=["0" * 64]),
        "one of other evidence",
    ),
    "a receipt under other terms": (
        "decide_report",
        _receipt(trust_policy_sha256="0" * 64),
        "one of other evidence",
    ),
    "a receipt that is no record": (
        "decide_report",
        _record("decide_admission", "admission_receipt", b"{}"),
        "is no record",
    ),
    "an edge for a receipt": (
        "decide_report",
        _record("decide_admission", "admission_receipt", record_bytes(EDGE)),
        "no receipt of an admission",
    ),
    "a receipt of a refusal": (
        "decide_report",
        _receipt(
            admission_status="refused",
            ceiling=None,
            ground="custody_digest_mismatch",
            affected_sha256s=["0" * 64],
        ),
        "no receipt of an admission",
    ),
    "no admission": ("decide_report", _refused, "no evidence of the cycle"),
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


def _anchored(whole: Whole, authority: Authority, **anchor: str) -> None:
    """Freeze the roots of an authority, and register the forecast with its stamp."""
    roots = hashlib.sha256(authority.roots).hexdigest()
    (whole.folder / "records" / roots).write_bytes(authority.roots)
    stated = {"tier": "external_independent", "roots_sha256": roots, **anchor}
    whole.cite("freeze_protocol", "freeze_record", terms(anchor=stated))
    forecast = whole.cited("register_forecasts", "forecast").name
    stamp = authority.stamp(forecast, "accuracy = secs:1")
    whole.cite("register_forecasts", "registration_anchor", stamp)


def _begun(whole: Whole, later: timedelta) -> None:
    """Let the run begin at another time, and everything after it follow."""
    at = [one.act for one in whole.events].index("start_run")
    moved = (
        (datetime.fromisoformat(one.recorded_utc) + later).strftime("%Y-%m-%dT%H:%M:%SZ")
        for one in whole.events[at:]
    )
    rest = (
        replace(one, recorded_utc=time) for one, time in zip(whole.events[at:], moved, strict=True)
    )
    whole.events = (*whole.events[:at], *rest)


@pytest.mark.parametrize("tier", ["external_independent", "isolated_internal_anchor"])
def test_a_stamp_before_the_run_is_an_anchor(whole: Whole, tmp_path: Path, tier: str) -> None:
    """Raise the ceiling when the frozen authority has seen the forecast before the run began."""
    whole.before("decide_admission")
    _anchored(whole, Authority(tmp_path / "authority"), tier=tier)
    _begun(whole, timedelta(hours=1))
    outcome, [receipt], stated = whole.take("decide_admission", tmp_path / "answer")
    assert (outcome, stated["ceiling"]["strength"]) == ("admitted", "development_comparison")
    submission = json.loads((tmp_path / "answer/submission.json").read_bytes())
    assert submission["procedure"]["anchor_tier"] == tier
    assert receipt["payload"]["ceiling"] == stated["ceiling"]
    found = json.loads((tmp_path / "answer/anchor.json").read_bytes())
    began = next(one.recorded_utc for one in whole.events if one.act == "start_run")
    assert found["tier"] == tier and found["no_later_than"] < began
    assert found["stamped_sha256"] == whole.cited("register_forecasts", "forecast").name


def test_any_other_stamp_leaves_the_clock_of_the_recorder(whole: Whole, tmp_path: Path) -> None:
    """State the weakest anchor for a stamp after the start, a foreign one and a sentence."""
    whole.before("decide_admission")
    found = {"tier": "author_clock", "stamped_sha256": None, "no_later_than": None}
    assert submitted(whole, tmp_path / "none")["procedure"]["anchor_tier"] == "author_clock"
    assert json.loads((tmp_path / "none/anchor.json").read_bytes()) == found
    authority = Authority(tmp_path / "authority")
    _anchored(whole, authority)
    late = submitted(whole, tmp_path / "late")
    assert late["procedure"]["anchor_tier"] == "author_clock"
    latest = json.loads((tmp_path / "late/anchor.json").read_bytes())["no_later_than"]
    for seconds, tier in ((0, "author_clock"), (1, "external_independent")):
        begun = next(one.recorded_utc for one in whole.events if one.act == "start_run")
        later = datetime.fromisoformat(latest) - datetime.fromisoformat(begun)
        _begun(whole, later + timedelta(seconds=seconds))
        stated = submitted(whole, tmp_path / f"edge-{seconds}")
        assert stated["procedure"]["anchor_tier"] == tier
    for name, anchor in (
        ("foreign", authority.stamp("7" * 64, "accuracy = secs:1")),
        ("sentence", b"Registered before the run.\n"),
    ):
        whole.cite("register_forecasts", "registration_anchor", anchor)
        stated = submitted(whole, tmp_path / name)
        assert stated["procedure"]["anchor_tier"] == "author_clock"
        assert json.loads((tmp_path / name / "anchor.json").read_bytes())["no_later_than"] is None


def test_without_a_registration_there_is_nothing_to_stamp(whole: Whole, tmp_path: Path) -> None:
    """State the weakest anchor and open labels when nobody registered a forecast."""
    whole.before("decide_admission")
    _anchored(whole, Authority(tmp_path / "authority"))
    whole.events = tuple(one for one in whole.events if one.act != "register_forecasts")
    procedure = submitted(whole, tmp_path / "answer")["procedure"]
    assert procedure["anchor_tier"] == "author_clock"
    assert procedure["openings"]["sealed_until_after_registration"] == 0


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
