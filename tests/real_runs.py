# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — real runs for tests
"""Make real runs of a small program that adds the numbers of a file."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import probantia
from probantia.run_folder import close_run, end_run, open_run
from probantia.run_record import Bounds, Harness, Need, Plan, RunState, Variable
from probantia.spend_entry import Entry, Missing, TerminalState

FRAME = "f" * 64
#: Writes the sum of the numbers in the first file into ``sum.txt`` of the working folder.
PROGRAM = """#!/bin/sh
total=0
while read -r number; do total=$((total + number)); done < "$1"
mkdir log
echo "$total" > sum.txt
echo done > log/end
"""
NEED = Need(processors=0, memory_bytes=0, free_bytes=0, root_filesystem=True)
#: More than any machine offers.
TOO_MUCH = replace(NEED, processors=2**40, memory_bytes=2**52, free_bytes=2**52)


def child_environment() -> dict[str, str]:
    """Return the variables with which a child process imports this package and these helpers."""
    places = (Path(probantia.__file__).parents[1], Path(__file__).parent)
    return {**os.environ, "PYTHONPATH": os.pathsep.join(map(str, places))}


def sources(folder: Path) -> dict[str, Path]:
    """Make the two folders that the program reads: its own and that of the numbers."""
    tools, data = folder / "tools", folder / "data"
    tools.mkdir()
    data.mkdir()
    (tools / "add").write_text(PROGRAM, encoding="utf-8")
    (tools / "add").chmod(0o755)
    (data / "numbers").write_text("19\n23\n", encoding="utf-8")
    return {"tools": tools, "data": data}


def plan(reads: Mapping[str, Path], need: Need = NEED) -> Plan:
    """Return the plan to add the numbers."""
    command = (str(reads["tools"] / "add"), str(reads["data"] / "numbers"))
    environment = (Variable("LANG", "C"),)
    return Plan(FRAME, "add-1", command, environment, Bounds(600, 4096), ("sum.txt",), need)


def start(run: Path, planned: Plan) -> int:
    """Start the planned program in the output of the run and return its exit code."""
    variables = {one.name: one.value for one in planned.environment}
    return subprocess.run(
        planned.command, cwd=run / "output", env=variables, check=False
    ).returncode


def spent(state: RunState, attempt: str = "add-1") -> Entry:
    """Return what the attempt used: nothing that anybody measured."""
    unknown = (Missing("processor_time", "host-a", "not_collected"),)
    ends: dict[RunState, TerminalState] = {
        "complete": "completed",
        "failed": "failed",
        "incomplete": "abandoned",
    }
    return Entry(attempt, ends[state], "a" * 64, (), unknown)


def closed_run(folder: Path, harness: Harness | None = None) -> Path:
    """Make a complete run, whose plan may name a harness, and return its folder."""
    reads = sources(folder)
    planned = replace(plan(reads), harness=harness)
    run = folder / "run"
    open_run(run, planned, reads)
    end_run(run, reads, "exited", start(run, planned))
    close_run(run, spent("complete"))
    return run
