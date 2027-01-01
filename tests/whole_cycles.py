# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — a whole cycle that the tests can change
"""Copy a cycle that has gone to its end, change one thing in it, and call a program for an act."""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from probantia.admission_program import decide_by_gates
from probantia.cycle_folder import read_cycle
from probantia.event_json import write_events
from probantia.events import Citation, Event, FreezeTerms
from probantia.report_programs import hold_report_to_receipt, report_within_ceiling
from probantia.run_programs import (
    check_run_custody,
    compare_with_experiment,
    open_run_output,
    replay_run,
)
from probantia.steps import ActName, Evidence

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

    def change(self, act: ActName, kind: Evidence, /, **members: Any) -> None:
        """Change members of a record that a program wrote, and cite the result."""
        document = json.loads(self.cited(act, kind).read_bytes())
        self.cite(act, kind, json.dumps({**document, **members}).encode())

    def release(self, act: ActName, sha256: str) -> None:
        """Let the freeze name another release for the program of an act."""
        self.events = tuple(
            replace(
                one,
                terms=replace(
                    one.terms,
                    programs=tuple(
                        replace(named, distribution_sha256=sha256) if named.act == act else named
                        for named in one.terms.programs
                    ),
                ),
            )
            if isinstance(one.terms, FreezeTerms)
            else one
            for one in self.events
        )

    def store(self) -> None:
        """Let the folder keep exactly these events, numbered anew, as its recorder writes them."""
        for path in (self.folder / "events").iterdir():
            path.unlink()
        self.events = tuple(replace(one, sequence=at) for at, one in enumerate(self.events, 1))
        for event in json.loads(write_events(self.events)):
            text = json.dumps(event, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
            path = self.folder / "events" / f"{event['sequence']:08}.json"
            path.write_text(text, encoding="utf-8")

    def take(self, act: ActName, folder: Path) -> tuple[str, list[dict[str, Any]], Any]:
        """Call the program for an act and return its outcome, its records and its terms."""
        folder.mkdir()
        answer = PROGRAMS[act](
            act, write_events(self.events), cycle=self.folder.absolute(), folder=folder
        )
        said = [json.loads((folder / path).read_bytes()) for _, path in answer.records]
        return answer.outcome, said, answer.terms


def copy_of(led: Path, folder: Path) -> Whole:
    """Return a copy of a cycle in a new folder."""
    shutil.copytree(led, folder, symlinks=True)
    return Whole(folder, read_cycle(folder).events)
