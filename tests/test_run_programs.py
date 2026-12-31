# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the programs that open, check, replay and compare a run
"""Lead real runs through the programs of this package, and change what they rely on."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from probantia.cycle_folder import read_cycle
from probantia.events import Ceiling
from unattended_cycles import WEIGHS, Laboratory, go_on, install_programs, now, terms
from weighings import SCORER
from weighings import installed as install_experiment

SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"
RUN_ACTS = ("start_run", "finish_run", "open_outcomes")
CHECKED = ("check_custody", "replay_run", "compare_replay")
WAVERS = WEIGHS.replace("sample 1,5\nsample 2,8", "sample 1,'$$'\nsample 2,8")


@pytest.fixture
def weigh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., Laboratory]:
    """Return a function that prepares a cycle whose run weighs, up to the word of the owner."""

    def prepared(script: str = WEIGHS, **changes: Any) -> Laboratory:
        made = Laboratory(tmp_path, monkeypatch)
        (tmp_path / "run-files/tools/add").write_text(script, encoding="utf-8")
        site = tmp_path / "programs"
        install_programs(monkeypatch, site, package="own-programs", own=True)
        install_experiment(site, "scale", "1.0", {"weighings": "Scored"}, "scale_of_runs")
        made.terms, made.scorer = terms(**changes), SCORER
        made.allow_run(now())
        return made

    return prepared


def record(made: Laboratory, act: str) -> dict[str, Any]:
    """Return the record that the newest event with an act cites first."""
    event = [one for one in read_cycle(made.folder).events if one.act == act][-1]
    path = made.folder / "records" / event.records[0].sha256
    found: dict[str, Any] = json.loads(path.read_bytes())
    assert (found["schema_id"], found["act"]) == ("probantia.act_record.v1", act)
    return found


def test_a_run_is_opened_checked_repeated_and_compared(weigh: Callable[..., Laboratory]) -> None:
    """Take the four acts for a study of which the programs know nothing but its terms."""
    made = weigh()
    first = go_on(made)
    assert (tuple(one.act for one in first.taken), first.stopped) == (RUN_ACTS, None)
    opened = record(made, "open_outcomes")
    assert [one["name"] for one in opened["files"]][:2] == [
        "files/results/forecasts.csv",
        "files/results/weights.csv",
    ]
    made.give("give_verdict", now(), kept=b"The scale is good.\n")
    second = go_on(made)
    assert second.stopped is None
    assert tuple(one.act for one in second.taken)[:3] == CHECKED
    custody = record(made, "check_custody")
    assert custody["output_sha256"] == opened["output_sha256"]
    elsewhere = {one["kind"] for one in custody["elsewhere"]}
    assert "frame" in elsewhere and "domain_verdict" not in elsewhere
    replay = record(made, "replay_run")
    place = made.folder / replay["replay_folder"]
    assert (place / "output/files/results/weights.csv").exists()
    assert replay["run_manifest_sha256"] == opened["run_manifest_sha256"]
    compared = record(made, "compare_replay")
    assert (compared["result"], compared["experiment"]["name"]) == ("agrees", "weighings")
    assert compared["first_sha256"] == compared["second_sha256"]
    assert second.taken[3].outcome == "admitted"
    assert second.state.ceiling == Ceiling("physical", "internal_development")
    report = record(made, "assemble_report")
    assert (report["outcome"]["word"], report["counts"]["paired"]) == ("supported", 2)
    assert report["parties"]["evaluator"]["relation_to_author"] == "distinct_party_same_vendor"
    assert record(made, "decide_report")["ceiling"] == report["ceiling"]
    assert (second.taken[-1].act, second.taken[-1].outcome) == ("decide_report", "admissible")


def test_a_replay_with_another_result_does_not_reproduce(
    weigh: Callable[..., Laboratory],
) -> None:
    """Let the experiment decide on two runs of a program whose numbers waver."""
    made = weigh(WAVERS)
    go_on(made)
    made.give("give_verdict", now(), kept=b"The scale is good.\n")
    done = go_on(made)
    assert (done.taken[-1].act, done.taken[-1].outcome) == ("compare_replay", "not_reproduced")
    compared = record(made, "compare_replay")
    assert (compared["result"], compared["deciding"]) == ("differs", ["sample 1 differs."])
