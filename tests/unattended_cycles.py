# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — cycles that need nobody, for the tests
"""Install programs that take acts, and lead a cycle in a folder to the point where they begin."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from collections.abc import Mapping
from datetime import UTC, datetime
from itertools import takewhile
from pathlib import Path
from typing import Any

import pytest

from cycle_documents import ENGINE, FRAME, KEEPER, RUNNER, WHOLE, WRITER, Document, digest, party
from launches import Launch, install, launch, measure_children
from probantia import __version__
from probantia.advance import Advance, advance
from probantia.cycle_folder import Recorded, add_event, open_cycle
from probantia.roster import ROSTER_SCHEMA_ID, parse_roster
from probantia.steps import PROGRAM_ACTS
from real_runs import child_environment
from weighings import DECLARATION, SCORER
from weighings import installed as install_experiment

#: What the package of the tests offers, by the name of the entry point.
OFFERED = (
    "take",
    "refuse",
    "lose",
    "die",
    "stay",
    "other_word",
    "other_kind",
    "no_file",
    "outside",
    "number",
    "no_record",
    "more_terms",
    "long",
    "forge",
    "forge_a_word",
    "forge_a_triple",
    "two_records",
    "absent",
)
#: What the package installs: a module that takes every program from the file of these tests.
SOURCE = b"from plain_programs import *\n"
#: The messengers of the same package.
MESSENGERS = ("tell", "tell_with_one_receipt", "tell_nobody", "tell_a_number", "tell_nowhere")
#: The programs of the package under test, under names of their own: where that package is installed, it
#: offers them itself, and a name that two packages offer is refused.
OWN = {
    f"own-{name.replace('_', '-')}": name
    for name in (
        "open_run_output",
        "check_run_custody",
        "replay_run",
        "compare_with_experiment",
        "decide_by_gates",
        "report_within_ceiling",
        "hold_report_to_receipt",
    )
}
OWN_SOURCE = """from probantia.admission_program import decide_by_gates
from probantia.report_programs import hold_report_to_receipt, report_within_ceiling
from probantia.run_programs import (
    check_run_custody, compare_with_experiment, open_run_output, replay_run
)
"""
#: The digest of the archive from which the package was installed, as its installer says.
RELEASE = digest("the wheel of plain programs")
#: Who takes which act in the hand-written cycle, but for the launcher.
PARTIES = {
    "propose_hypothesis": party("helper"),
    "draft_frame": WRITER,
    "request_execution": party("helper"),
    "open_outcomes": KEEPER,
    "check_custody": KEEPER,
    "replay_run": party("repeater"),
    "compare_replay": ENGINE,
    "decide_admission": ENGINE,
    "assemble_report": party("helper"),
    "decide_report": ENGINE,
}


def install_programs(
    monkeypatch: pytest.MonkeyPatch,
    site: Path,
    *,
    package: str = "plain-programs",
    offered: tuple[str, ...] = OFFERED,
    release: str | None = RELEASE,
    own: bool = False,
) -> Path:
    """Put a package that offers programs where this process and its children find it.

    The metadata are those that an installer writes for an archive: the digest of the archive and
    that of every file. The path of the module is returned. A package with the ``own`` programs
    has nothing else in it, and passes on what the metadata of the tested package offer.
    """
    module = f"installed_{package.replace('-', '_')}"
    site.mkdir(parents=True, exist_ok=True)
    source = OWN_SOURCE.encode() if own else SOURCE
    (site / f"{module}.py").write_bytes(source)
    metadata = site / f"{package.replace('-', '_')}-1.0.dist-info"
    metadata.mkdir()
    acts = OWN if own else {name.replace("_", "-"): name for name in offered}
    messengers = {} if own else {name.replace("_", "-"): name for name in MESSENGERS}
    rows, told = (
        "".join(f"{name} = {module}:{target}\n" for name, target in named.items())
        for named in (acts, messengers)
    )
    files = {
        "METADATA": f"Metadata-Version: 2.4\nName: {package}\nVersion: 1.0\n",
        "entry_points.txt": f"[probantia.acts]\n{rows}[probantia.messengers]\n{told}",
    }
    if release is not None:
        origin = {"url": "file:///a.whl", "archive_info": {"hashes": {"sha256": release}}}
        files["direct_url.json"] = json.dumps(origin)
    listed = {f"{module}.py": source}
    for name, text in files.items():
        (metadata / name).write_text(text, encoding="utf-8")
        listed[f"{metadata.name}/{name}"] = text.encode()
    record = "".join(f"{name},sha256={_short(data)},{len(data)}\n" for name, data in listed.items())
    (metadata / "RECORD").write_text(f"{record}{metadata.name}/RECORD,,\n", encoding="utf-8")
    monkeypatch.syspath_prepend(site)
    before = os.environ.get("PYTHONPATH", child_environment()["PYTHONPATH"])
    monkeypatch.setenv("PYTHONPATH", f"{site}{os.pathsep}{before}")
    return site / f"{module}.py"


def _short(data: bytes) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()


class Laboratory:
    """A cycle in a folder, with the order of a real run and with the installed programs."""

    def __init__(self, place: Path, monkeypatch: pytest.MonkeyPatch, **changes: Any) -> None:
        self.place = place
        self.launch: Launch = launch(place / "run-files", **changes)
        install(monkeypatch, place / "harnesses")
        self.module = install_programs(monkeypatch, place / "programs")
        self.order = place / "order.json"
        self.order.write_text(json.dumps(self.launch.document), encoding="utf-8")
        measure_children(monkeypatch, place)
        #: What the freeze cites and the cycle keeps: the terms of the study and its scorer.
        self.terms: bytes | None = None
        self.scorer: bytes | None = None
        self.folder = place / "cycle"
        open_cycle(self.folder, "example-cycle")

    def said(self, act: str, *, other: str | None = None, vouched: bool = True) -> Document:
        """Return the hand-written event of an act for this frame and this package.

        The freeze names another release for the act ``other``.
        """
        [found] = [one for one in WHOLE if one["act"] == act]
        event: Document = json.loads(json.dumps(found).replace(FRAME, self.launch.frame_sha256))
        for one in event["terms"]["programs"] if act == "freeze_protocol" else ():
            release = digest("another wheel") if one["act"] == other else RELEASE
            one["distribution_sha256"] = release
            one["challenge"]["subject_sha256"] = release
            if not vouched:
                one["challenge"] = None
        return {
            name: value
            for name, value in event.items()
            if name not in ("cycle", "sequence", "recorded_utc")
        }

    def give(self, act: str, now: str, *, kept: bytes | None = None, **changes: Any) -> None:
        """Record the event of somebody else, which must be allowed, and keep its first record."""
        event, files = self.said(act, **changes), dict[str, bytes]()
        frozen = act == "freeze_protocol"
        if frozen and self.scorer is not None:
            files[hashlib.sha256(self.scorer).hexdigest()] = self.scorer
            event["terms"]["software_sha256s"] = [*files]
        for data in (self.terms if frozen else kept,):
            if data is not None:
                event["records"][0]["sha256"] = sha256 = hashlib.sha256(data).hexdigest()
                files[sha256] = data
        answer = add_event(self.folder, event, files, now)
        assert isinstance(answer, Recorded), answer

    def allow_run(self, now: str, **changes: Any) -> None:
        """Record every event before the start of the run."""
        self.lead("start_run", now, **changes)

    def lead(self, act: str, now: str, **changes: Any) -> None:
        """Record every event before an act; the changes are those of the freeze."""
        for one in takewhile(lambda one: one["act"] != act, WHOLE):
            more = changes if one["act"] == "freeze_protocol" else {}
            self.give(one["act"], now, **more)

    def roster(
        self,
        programs: Mapping[str, str] | None = None,
        *,
        run: bool = True,
        messenger: str | None = None,
    ) -> Document:
        """Return a roster; without a choice the same program takes every act and nobody is told."""
        letters = {"program": messenger, "party": party("postman"), "seconds": 600, "hours": 24}
        chosen = dict.fromkeys(PARTIES, "take") if programs is None else programs
        return {
            "schema_id": ROSTER_SCHEMA_ID,
            "programs": [
                {"act": act, "program": name, "party": PARTIES[act], "seconds": 600}
                for act, name in chosen.items()
            ],
            "run": {"order": str(self.order), "executor": RUNNER} if run else None,
            "messenger": letters if messenger else None,
        }


assert set(PROGRAM_ACTS) < set(PARTIES)
#: A roster that leaves the acts after the run to the programs of the tested package.
OWN_ROSTER = dict.fromkeys(PARTIES, "take") | {
    "open_outcomes": "own-open-run-output",
    "check_custody": "own-check-run-custody",
    "replay_run": "own-replay-run",
    "compare_replay": "own-compare-with-experiment",
    "decide_admission": "own-decide-by-gates",
    "assemble_report": "own-report-within-ceiling",
    "decide_report": "own-hold-report-to-receipt",
}
#: A program that weighs: it always gives the same table, and another one its own number.
WEIGHS = """#!/bin/sh
mkdir results
printf 'empty pan,1\nsample 1,5\nsample 2,8\n' > results/weights.csv
printf 'sample 1,5\nsample 2,9\n' > results/forecasts.csv
echo 42 > sum.txt
"""


def terms(**changes: Any) -> bytes:
    """Return the terms of the study of the weighings."""
    document = {
        "schema_id": "probantia.study_terms.v1",
        "experiment": "weighings",
        "plan_sha256": DECLARATION.freeze_sha256s[-1],
        "results": "results",
        "metric": "error of the forecast in grams",
        "reference": "physical",
        "use": {
            "derivative_scope": "none",
            "permitted_use": "evaluation",
            "audience": "internal",
            "purpose": "check of a scale",
        },
        "producer": {"distribution": "scale", "version": "1.0", "commit_sha": "0" * 40},
        "gate": {"distribution": "probantia", "version": __version__, "commit_sha": "0" * 40},
        "anchor": None,
        **changes,
    }
    return json.dumps(document, indent=1).encode()


def now() -> str:
    """Return the time of the clock."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def go_on(made: Laboratory) -> Advance:
    """Let the loop take what it can."""
    who = parse_roster(json.dumps(made.roster(OWN_ROSTER)).encode())
    return advance(made.folder, who, now)


def lead_whole_cycle(place: Path, monkeypatch: pytest.MonkeyPatch) -> Laboratory:
    """Lead a cycle whose run weighs to the decision about its report, with the own programs.

    The run fails in a folder whose path has a part ``breaks``.
    """
    made = Laboratory(place, monkeypatch)
    script = WEIGHS + "case $PWD in */breaks/*) exit 3;; esac\n"
    (place / "run-files/tools/add").write_text(script, encoding="utf-8")
    install_programs(monkeypatch, place / "programs", package="own-programs", own=True)
    experiments = {"weighings": "Scored", "broken": "NeedsWeights"}
    install_experiment(place / "programs", "scale", "1.0", experiments, "scale_of_the_led")
    made.terms, made.scorer = terms(), SCORER
    made.allow_run(now())
    go_on(made)
    made.give("give_verdict", now(), kept=b"The scale is good.\n")
    assert go_on(made).stopped is None
    return made
