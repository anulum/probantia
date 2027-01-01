# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — what a program sees of its cycle
"""Give a program that takes an act what the cycle in its folder holds, checked where it is read.

A program is handed the history and the folder of the cycle. Everything else it finds here: the
record that the newest event with an act cites, the terms that the study froze, the run whose
start the cycle recorded, and the order after which that run was planned. Whatever is missing or
is not as it was recorded ends the program, so that no event says anything about it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from probantia._run_store import BEFORE, read_document
from probantia._strict_json import JsonValue, canonical_bytes, parse_strict
from probantia.act_programs import NoAnswerError
from probantia.event_json import read_events
from probantia.events import Event, FreezeTerms
from probantia.run_check import RunCheck, check_run
from probantia.run_error import RunError
from probantia.run_launch import is_order_of
from probantia.run_order import RunOrder, parse_order
from probantia.run_record import Plan
from probantia.steps import ActName, Evidence
from probantia.study_terms import StudyTerms, parse_study_terms

ACT_RECORD_SCHEMA_ID = "probantia.act_record.v1"
RUNS = "runs"
RECORDS = "records"
_MAX_RECORD_BYTES = 16 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class Answer:
    """What a program of this package answers about its act."""

    outcome: str
    records: Sequence[tuple[str, str]]
    terms: dict[str, object] | None = None


def recorded(folder: Path, name: str, act: ActName, content: dict[str, JsonValue]) -> str:
    """Write the record of an act into the folder of the program and return its name."""
    document: JsonValue = {"schema_id": ACT_RECORD_SCHEMA_ID, "act": act, **content}
    (folder / name).write_bytes(canonical_bytes(document))
    return name


def cited_start(events: Sequence[Event]) -> str:
    """Return the digest of the witness that the newest start of a run cites."""
    [cited] = next(event.records for event in reversed(events) if event.act == "start_run")
    return cited.sha256


def started_run(cycle: Path, events: Sequence[Event]) -> Path | None:
    """Return the folder of the run whose witness the newest start cites, or None."""
    wanted = cited_start(events)
    for witness in sorted((cycle / RUNS).glob(f"*/{BEFORE}")):
        run = witness.parent
        if hashlib.sha256(read_document(run, BEFORE)).hexdigest() == wanted:
            return run
    return None


class CycleView:
    """A cycle as a program sees it: its events, its records and its newest run."""

    def __init__(self, history: bytes, cycle: Path) -> None:
        self.events = read_events(history)
        self.cycle = cycle

    def cited(self, act: ActName, kind: Evidence) -> str:
        """Return the digest of a record that the newest event with an act cites."""
        newest = next((event for event in reversed(self.events) if event.act == act), None)
        for one in newest.records if newest is not None else ():
            if one.kind == kind:
                return one.sha256
        raise NoAnswerError(f"{act} cites no {kind}")

    def path(self, sha256: str) -> Path:
        """Return where the file of a record lies when the cycle keeps it."""
        return self.cycle / RECORDS / sha256

    def kept(self, sha256: str) -> bytes:
        """Return the bytes of a record that the cycle keeps, by its digest."""
        try:
            data = self.path(sha256).read_bytes()
        except FileNotFoundError:
            raise NoAnswerError(f"the cycle does not keep {sha256}") from None
        if hashlib.sha256(data).hexdigest() != sha256:
            raise NoAnswerError(f"the record {sha256} has other bytes")
        return data

    def record(self, act: ActName, kind: Evidence) -> bytes:
        """Return the bytes of the record that the newest event with an act cites."""
        return self.kept(self.cited(act, kind))

    def written(self, act: ActName, kind: Evidence) -> dict[str, JsonValue] | None:
        """Return the record that a program of this package wrote about an act, or None for another."""
        value = parse_strict(self.record(act, kind), max_bytes=_MAX_RECORD_BYTES)
        if not isinstance(value, dict):
            return None
        named = (value.get("schema_id"), value.get("act"))
        return value if named == (ACT_RECORD_SCHEMA_ID, act) else None

    @property
    def freeze(self) -> FreezeTerms:
        """Return what the newest freeze fixes."""
        return next(
            event.terms for event in reversed(self.events) if isinstance(event.terms, FreezeTerms)
        )

    @property
    def terms(self) -> StudyTerms:
        """Return the terms that the study froze, which the freeze cites as its record."""
        return parse_study_terms(self.record("freeze_protocol", "freeze_record"))

    def sound_run(self) -> tuple[Path, RunCheck]:
        """Return the newest run when it is complete and as it was recorded."""
        run = started_run(self.cycle, self.events)
        if run is None:
            raise NoAnswerError("no run in the folder has the witness that the start cites")
        return run, sound(run, self.cited("finish_run", "run_manifest"))

    def order(self, plan: Plan) -> RunOrder:
        """Return the kept order after which a run was planned."""
        for path in sorted((self.cycle / RECORDS).iterdir()):
            try:
                order = parse_order(path.read_bytes())
            except RunError:
                continue
            if is_order_of(order, plan):
                return order
        raise NoAnswerError("the cycle does not keep the order of the run")


def sound(run: Path, manifest_sha256: str) -> RunCheck:
    """Check a stored run against its manifest and refuse one that is not sound and complete."""
    found = check_run(run, manifest_sha256)
    if found.status != "sound" or found.manifest is None or found.manifest.state != "complete":
        said = ", ".join(f"{one.path}: {one.code}" for one in found.findings)
        raise NoAnswerError(f"the run is {found.status}: {said}" if said else "no complete run")
    return found
