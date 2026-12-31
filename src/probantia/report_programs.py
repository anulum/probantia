# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — programs that write the report of a cycle and hold it to the receipt
"""Write what a cycle has shown into one document, and refuse a report that says more.

The report has no words of its own. It holds the verdict of the domain by its digest, what the
experiment of the study says about the results with the counts behind it, the receipt with its
claim ceiling, the use that the study froze, and how far the evaluator and the custodian stand
from the author. The second program derives all of it once more from the cycle, so a report that
somebody else has written, or that was changed, passes only when it says the same.

Examples
--------
Called without a cycle, a program gives no answer:

>>> from pathlib import Path
>>> report_within_ceiling("assemble_report", b"[]", cycle=Path("a"), folder=Path("b"))
Traceback (most recent call last):
...
probantia.act_programs.NoAnswerError: freeze_protocol cites no freeze_record
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

from probantia_admission.adapter import cohort

from probantia._closed_object import plain
from probantia._cycle_view import ACT_RECORD_SCHEMA_ID, Answer, CycleView, recorded
from probantia._standing import relation
from probantia._strict_json import JsonValue, parse_strict
from probantia.act_programs import NoAnswerError
from probantia.admission_program import examined_results
from probantia.events import AdmissionTerms

__all__ = ["hold_report_to_receipt", "report_within_ceiling"]

_MAX_REPORT_BYTES = 16 * 1024 * 1024


def _admission(view: CycleView) -> AdmissionTerms:
    """Return the terms of the newest admission."""
    for event in reversed(view.events):
        if isinstance(event.terms, AdmissionTerms):
            return event.terms
    raise NoAnswerError("no evidence of the cycle was admitted")


def _content(view: CycleView) -> dict[str, JsonValue]:
    """Derive from the cycle everything that its report may say."""
    terms, freeze = view.terms, view.freeze
    declaration, inspection, outcome = examined_results(view, terms)
    verdict = view.cited("give_verdict", "domain_verdict")
    counts = cohort(inspection, scored_zero=outcome.scored_zero, record_sha256=verdict)
    numbers = cast("dict[str, JsonValue]", plain(counts))
    del numbers["record_sha256"]
    return {
        "frame_sha256": view.cited("draft_frame", "frame"),
        "experiment": {
            "name": terms.experiment,
            "plan_sha256": terms.plan_sha256,
            "scorer_sha256": declaration.scorer_sha256,
        },
        "outcome": {"word": outcome.word, "decided_by": outcome.decided_by},
        "counts": numbers,
        "metric": terms.metric,
        "verdict_sha256": verdict,
        "receipt_sha256": view.cited("decide_admission", "admission_receipt"),
        "ceiling": plain(_admission(view).ceiling),
        "use": plain(terms.use),
        "parties": {
            role: {"party": plain(party), "relation_to_author": relation(freeze.author, party)}
            for role, party in (
                ("author", freeze.author),
                ("domain_owner", freeze.domain_owner),
                ("executor", freeze.executor),
                ("custodian", freeze.custodian),
                ("evaluator", freeze.evaluator),
            )
        },
    }


def report_within_ceiling(act: str, history: bytes, *, cycle: Path, folder: Path) -> Answer:
    """Write the report of a cycle whose evidence was admitted.

    Parameters
    ----------
    act : str
        ``assemble_report``.
    history : bytes
        The events of the cycle as one JSON array.
    cycle : Path
        The folder of the cycle.
    folder : Path
        The empty folder for the report.

    Returns
    -------
    Answer
        ``recorded`` with the report and the ceiling of the receipt.
    """
    view = CycleView(history, cycle)
    name = recorded(folder, "report.json", "assemble_report", _content(view))
    return Answer("recorded", [("report", name)], {"ceiling": plain(_admission(view).ceiling)})


def _overreach(said: dict[str, JsonValue], derived: dict[str, JsonValue]) -> str | None:
    """Return the outcome that refuses a report for what it claims, or None."""
    claimed, allowed = said.get("ceiling"), derived["ceiling"]
    if claimed != allowed:
        same = (
            isinstance(claimed, dict)
            and isinstance(allowed, dict)
            and claimed.get("reference") == allowed["reference"]
        )
        return "strength_overreach" if same else "reference_overreach"
    return None if said.get("use") == derived["use"] else "use_not_covered_by_rights"


def hold_report_to_receipt(act: str, history: bytes, *, cycle: Path, folder: Path) -> Answer:
    """Decide whether a report says what the cycle has shown, and no more.

    Parameters
    ----------
    act : str
        ``decide_report``.
    history : bytes
        The events of the cycle as one JSON array.
    cycle : Path
        The folder of the cycle.
    folder : Path
        The empty folder for the decision.

    Returns
    -------
    Answer
        ``admissible``, or a refusal for another reference, another strength or another use than
        the receipt and the terms allow. A report in which anything else differs is not one of
        this cycle and ends the program.

    Raises
    ------
    NoAnswerError
        When the report has another form or says something else than the cycle shows.
    """
    view = CycleView(history, cycle)
    derived = _content(view)
    said = parse_strict(view.record("assemble_report", "report"), max_bytes=_MAX_REPORT_BYTES)
    if not isinstance(said, dict) or said.get("schema_id") != ACT_RECORD_SCHEMA_ID:
        raise NoAnswerError("the report was not written in the form of this package")
    refusal = _overreach(said, derived)
    if refusal is None:
        other = sorted(name for name in derived if said.get(name) != derived[name])
        if other or len(said) != len(derived) + 2:
            raise NoAnswerError(f"the report says something else: {', '.join(other) or 'more'}")
    content: dict[str, JsonValue] = {
        "report_sha256": view.cited("assemble_report", "report"),
        "receipt_sha256": derived["receipt_sha256"],
        "ceiling": derived["ceiling"],
    }
    decision = recorded(folder, "decision.json", "decide_report", content)
    return Answer(refusal or "admissible", [("report_decision", decision)])
