# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the program that lets the ten gates decide about the evidence of a cycle
"""Write the submission of a cycle and let the gates of Probantia Admission decide about it.

A submission states how a study was run. A person who fills it in by hand can state what the cycle
does not show, so this program derives every member: the counts from what the experiment says about
the results, the parties and their relations from the freeze, the order in time from the events,
the replay from its comparison, and the use from the terms that the study froze.

The only clock of a cycle is that of its recorder. A stronger anchor is stated only when the study
froze whose time stamp it trusts and such a stamp shows the forecasts before the run began. There is
no custody envelope, whatever else is known, and the claim ceiling follows from both.

Examples
--------
Called without a cycle, a program gives no answer:

>>> from pathlib import Path
>>> decide_by_gates("decide_admission", b"[]", cycle=Path("a"), folder=Path("b"))
Traceback (most recent call last):
...
probantia.act_programs.NoAnswerError: freeze_protocol cites no freeze_record
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import cast

from probantia_admission.adapter import (
    Declaration,
    Examination,
    Inspection,
    Outcome,
    answer_bytes,
    cohort,
)
from probantia_admission.payload import AdmissionReceipt
from probantia_admission.receipts import admit
from probantia_admission.record import (
    ArtifactIdentity,
    Node,
    load_record,
    project_record,
    store_record,
)

from probantia import __version__
from probantia._closed_object import plain
from probantia._cycle_view import Answer, CycleView
from probantia._run_store import OUTPUT
from probantia._standing import relation
from probantia._strict_json import JsonValue, canonical_bytes
from probantia._time_stamp import latest_moment, stamped_digest
from probantia.act_programs import NoAnswerError
from probantia.experiments import examine_experiment, find_experiment
from probantia.folder_image import folder_image, image_sha256
from probantia.run_launch import FILES
from probantia.run_record import Before
from probantia.study_terms import Producer, StudyTerms

__all__ = ["decide_by_gates"]

_EVALUATORS = {
    "same_party": "same_seat",
    "distinct_party_same_vendor": "distinct_seat_same_vendor",
    "distinct_vendor": "distinct_vendor",
}
_CUSTODIANS = _EVALUATORS | {"same_party": "none_or_author"}


def examined_results(view: CycleView, terms: StudyTerms) -> tuple[Declaration, Inspection, Outcome]:
    """Return what the experiment of the study says about the results of the newest run."""
    run, _ = view.sound_run()
    experiment = find_experiment(terms.experiment)
    results = run / OUTPUT / FILES / terms.results
    if not results.is_dir():
        raise NoAnswerError("the run left no folder with the results")
    found = examine_experiment(experiment, [results])
    if not isinstance(found, Examination):
        said = ", ".join(f"{one.code} at {one.where}" for one in found)
        raise NoAnswerError(f"the experiment has a fault: {said}")
    if found.declaration.freeze_sha256s[-1:] != (terms.plan_sha256,):
        raise NoAnswerError("the installed experiment has another plan than the frozen one")
    [bundle] = found.bundles
    if bundle.outcome is None:
        raise NoAnswerError(f"the experiment refuses the results: {bundle.inspection.ground}")
    return found.declaration, bundle.inspection, bundle.outcome


class _Submission:
    """The folder of a submission while it is filled."""

    def __init__(self, folder: Path, terms: StudyTerms, author: str) -> None:
        self.folder = folder
        self.producer = terms.producer
        self.author = author
        self.artifacts: list[JsonValue] = []

    def file(self, name: str, role: str, data: bytes, attempt: str | None = None) -> str:
        """Lay down an artefact in its role and return its digest."""
        (self.folder / name).write_bytes(data)
        digest = sha256(data).hexdigest()
        self.artifacts.append(
            {
                "name": name,
                "role": role,
                "sha256": digest,
                "file": name,
                "attestation": None,
                "attempt_id": attempt,
                "carries_target_data": False,
                "signed_statement": "none",
            }
        )
        return digest

    def record(self, name: str, kind: str, payload: dict[str, JsonValue]) -> str:
        """Store a record in its canonical form and return the name of its file."""
        said: JsonValue = {
            "artifact_identity": {
                "schema_id": "probantia_admission.record_identity.v1",
                "producer_distribution": self.producer.distribution,
                "producer_version": self.producer.version,
                "producer_commit_sha": self.producer.commit_sha,
                "author_role_id": self.author,
            },
            "node_kind": kind,
            "payload": payload,
        }
        store_record(project_record(canonical_bytes(said)).record, self.folder / name)
        return name


def _gate(stated: Producer) -> ArtifactIdentity:
    """Return the identity of the deciding release, which has to be the installed one."""
    if (stated.distribution, stated.version) != ("probantia", __version__):
        raise NoAnswerError("the terms name another release for the gates")
    return ArtifactIdentity(stated.distribution, stated.version, stated.commit_sha, "role-gate")


def _registered_first(acts: Sequence[str]) -> bool:
    """Say whether the forecasts were registered before the run that was opened."""
    started = len(acts) - 1 - acts[::-1].index("start_run")
    return "register_forecasts" in acts[:started]


def _anchor(view: CycleView, terms: StudyTerms) -> JsonValue:
    """Return the tier of the anchor of the registration, and what the check of its stamp found."""
    weakest: JsonValue = {"tier": "author_clock", "stamped_sha256": None, "no_later_than": None}
    newest = {one.act: one for one in view.events}
    registration = newest.get("register_forecasts")
    if terms.anchor is None or registration is None:
        return weakest
    forecasts = [one.sha256 for one in registration.records if one.kind == "forecast"]
    stamp = view.cited("register_forecasts", "registration_anchor")
    for kept in (stamp, terms.anchor.roots_sha256):
        view.kept(kept)
    digest = stamped_digest(forecasts)
    latest = latest_moment(view.path(stamp), digest, view.path(terms.anchor.roots_sha256))
    began = datetime.fromisoformat(newest["start_run"].recorded_utc)
    return {
        "tier": terms.anchor.tier if latest is not None and latest < began else "author_clock",
        "stamped_sha256": digest,
        "no_later_than": None if latest is None else latest.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def decide_by_gates(act: str, history: bytes, *, cycle: Path, folder: Path) -> Answer:
    """Submit the verdict of the domain with the results behind it, and keep the receipt.

    Parameters
    ----------
    act : str
        ``decide_admission``.
    history : bytes
        The events of the cycle as one JSON array.
    cycle : Path
        The folder of the cycle.
    folder : Path
        The empty folder in which the submission and the receipt are kept.

    Returns
    -------
    Answer
        ``admitted`` with the ceiling that was computed and with the domain owner as the authority
        for a withdrawal, or ``refused``. The receipt names the ground.

    Raises
    ------
    NoAnswerError
        When the freeze does not name the scorer of the experiment, and wherever something that the
        submission needs is missing or changed.
    """
    view = CycleView(history, cycle)
    terms, freeze = view.terms, view.freeze
    run, found = view.sound_run()
    attempt = cast(Before, found.before).plan.attempt_id
    declaration, inspection, outcome = examined_results(view, terms)
    scorer = declaration.scorer_sha256
    if scorer not in freeze.software_sha256s:
        raise NoAnswerError("the freeze does not name the scorer of the experiment")
    compared = view.written("compare_replay", "replay_record")
    if compared is None:
        raise NoAnswerError("the replay was not compared by a program of this package")
    results = image_sha256(folder_image(run / OUTPUT / FILES / terms.results))
    if (compared.get("first_sha256"), compared.get("plan_sha256")) != (results, terms.plan_sha256):
        raise NoAnswerError("the comparison is one of other results or of another plan")
    laid = _Submission(folder, terms, "role-domain")
    verdict = laid.file(
        "verdict", "evidence", view.record("give_verdict", "domain_verdict"), attempt
    )
    opened = laid.file(
        "opening", "evidence", view.record("open_outcomes", "opening_record"), attempt
    )
    approval = laid.file("terms", "approval", view.record("freeze_protocol", "freeze_record"))
    counts = laid.file("counts", "counts", answer_bytes(inspection))
    replay = laid.file("replay", "replay", view.record("compare_replay", "replay_record"))
    laid.file("scorer", "scorer", view.kept(scorer))
    use = cast("dict[str, JsonValue]", plain(terms.use))
    numbers = cohort(inspection, scored_zero=outcome.scored_zero, record_sha256=counts)
    openings = numbers.paired or numbers.enrolled
    first = _registered_first([one.act for one in view.events])
    anchor = cast("dict[str, JsonValue]", _anchor(view, terms))
    (folder / "anchor.json").write_bytes(canonical_bytes(anchor))
    submission: JsonValue = {
        "schema_id": "probantia_admission.submission.v1",
        "attempt_id": attempt,
        "artifacts": laid.artifacts,
        "subject": laid.record(
            "evaluation.json",
            "evaluation_ref",
            {
                "scorer_sha256": scorer,
                "metric": terms.metric,
                "result_sha256": verdict,
                "evaluator_role_id": "role-evaluator",
            },
        ),
        "grants": [
            laid.record(
                name,
                "rights_grant",
                {"artifact_sha256": artefact, "approving_reference": approval, **use},
            )
            for name, artefact in (("grant-verdict.json", verdict), ("grant-opening.json", opened))
        ],
        "dispositions": [],
        "repairs": None,
        "envelope": {"state": "no_envelope", "sha256": None, "older_anchor": None},
        "requested_use": use,
        "cohort": plain(numbers),
        "submitted_as": "original",
        "scorer_sha256": scorer,
        "frozen_scorer_sha256": scorer,
        "replay": {"agreed": compared.get("result") == "agrees", "record_sha256": replay},
        "procedure": {
            "reference": terms.reference,
            "openings": {
                "sealed_until_after_registration": openings if first else 0,
                "opened_before_registration": 0 if first else openings,
                "missing": 0,
            },
            "anchor_tier": anchor["tier"],
            "chronology_order": "resolved",
            "evaluator": _EVALUATORS[relation(freeze.author, freeze.evaluator)],
            "custodian": _CUSTODIANS[relation(freeze.author, freeze.custodian)],
        },
    }
    (folder / "submission.json").write_bytes(canonical_bytes(submission))
    receipts = folder / "receipts"
    receipts.mkdir()
    at = view.events[-1].recorded_utc
    admit(folder / "submission.json", at, folder / "terms", receipts, _gate(terms.gate))
    [path] = receipts.glob("*.receipt.json")
    receipt = cast(AdmissionReceipt, cast(Node, load_record(path)).payload)
    cited = [("admission_receipt", str(path.relative_to(folder)))]
    if receipt.admission_status != "admitted":
        return Answer("refused", cited)
    authority = {"role": "domain_owner", "party": plain(freeze.domain_owner)}
    return Answer(
        "admitted", cited, {"ceiling": plain(receipt.ceiling), "rights_authority": authority}
    )
