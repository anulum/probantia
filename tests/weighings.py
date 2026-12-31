# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — a small experiment for tests, and variants of it with a fault
"""Forecast what samples weigh, and answer as an adapter.

A bundle holds ``weights.csv`` and ``forecasts.csv`` with a row ``unit,grams`` for each sample. The
protocol plans a weighing of the empty pan, which is not scored, and two samples. A forecast is good
when it misses by at most one gram.

:func:`installed` puts a package with these experiments into a folder as an installer leaves it, so
that a program which looks along its path finds it there.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from probantia_admission.adapter import (
    Bundle,
    Comparison,
    Declaration,
    Inspection,
    Outcome,
    PlannedUnit,
    UnitState,
)

DECLARATION = Declaration(
    name="weighings",
    freeze_sha256s=("1" * 64,),
    units=(
        PlannedUnit("empty pan", None),
        PlannedUnit("sample 1", None),
        PlannedUnit("sample 2", None),
    ),
    refusal_grounds=("no_weights",),
    outcome_words=("supported", "not_supported"),
    decided_by="experiment",
    scorer_sha256="2" * 64,
)
WEIGHTS, FORECASTS = "weights.csv", "forecasts.csv"
SCORER = b"A forecast is good when it misses by at most one gram.\n"


def grams(bundle: Bundle, name: str) -> dict[str, int]:
    """Read one table of a bundle."""
    rows = (bundle.folder / name).read_text(encoding="utf-8").splitlines()
    return {unit: int(value) for unit, value in (row.split(",") for row in rows)}


class Weighings:
    """The experiment without a fault."""

    declaration = DECLARATION

    def state(self, unit: str, bundle: Bundle) -> UnitState:
        """Say what became of one weighing."""
        if unit not in grams(bundle, WEIGHTS):
            return UnitState(unit, "missing", "It was not weighed.")
        if unit == "empty pan":
            return UnitState(unit, "excluded", "The empty pan shows the drift of the scale.")
        return UnitState(unit, "scored", None)

    def inspect(self, bundle: Bundle) -> Inspection:
        """Refuse a bundle without weights."""
        if WEIGHTS not in bundle.files:
            return Inspection("no_weights", ())
        return Inspection(None, tuple(self.state(one.name, bundle) for one in DECLARATION.units))

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Support the forecasts when each of them is good."""
        inspection = self.inspect(bundle)
        if inspection.ground is not None:
            return None
        weights, forecasts = grams(bundle, WEIGHTS), grams(bundle, FORECASTS)
        scored = [one.unit for one in inspection.units if one.state == "scored"]
        errors = [abs(weights[unit] - forecasts[unit]) for unit in scored]
        word = "supported" if max(errors) <= 1 else "not_supported"
        return Outcome(word, errors.count(0), "experiment")

    def compare(self, first: Bundle, second: Bundle) -> Comparison:
        """Compare the weights, and only report another number of files."""
        if not {WEIGHTS} <= {*first.files} & {*second.files}:
            return Comparison("undecided", ("One bundle has no weights.",), ())
        one, two = grams(first, WEIGHTS), grams(second, WEIGHTS)
        names = sorted({*one, *two})
        deciding = tuple(f"{name} differs." for name in names if one.get(name) != two.get(name))
        more = len(second.files) - len(first.files)
        reported = (f"The second has {more} more files.",) if more else ()
        return Comparison("differs" if deciding else "agrees", deciding, reported)


class Scored(Weighings):
    """The same experiment, frozen a second time and with a scorer that somebody can read."""

    declaration = replace(
        DECLARATION,
        freeze_sha256s=("9" * 64, *DECLARATION.freeze_sha256s),
        scorer_sha256=hashlib.sha256(SCORER).hexdigest(),
    )


class Talks(Weighings):
    """It prints while it works, as a script does."""

    def inspect(self, bundle: Bundle) -> Inspection:
        """Print what it reads."""
        print("weights of", *sorted(bundle.files))
        return super().inspect(bundle)


class NeedsWeights(Weighings):
    """It breaks where it should refuse."""

    def inspect(self, bundle: Bundle) -> Inspection:
        """Read the weights without looking whether they are there."""
        return Inspection(None, tuple(self.state(one.name, bundle) for one in DECLARATION.units))


def installed(
    site: Path, package: str, version: str, experiments: Mapping[str, str], module: str
) -> None:
    """Put a package into a folder: a module with the experiments of this file, and its metadata."""
    site.mkdir(exist_ok=True)
    (site / f"{module}.py").write_text(
        "from weighings import NeedsWeights, Scored, Talks, Weighings, bundle\n", encoding="utf-8"
    )
    metadata = site / f"{package.replace('-', '_')}-{version}.dist-info"
    metadata.mkdir()
    (metadata / "METADATA").write_text(
        f"Metadata-Version: 2.4\nName: {package}\nVersion: {version}\n", encoding="utf-8"
    )
    rows = "".join(f"{name} = {module}:{target}\n" for name, target in experiments.items())
    (metadata / "entry_points.txt").write_text(f"[probantia.experiments]\n{rows}", encoding="utf-8")


def bundle(
    folder: Path, *, weights: str | None, forecasts: str = "sample 1,5\nsample 2,9\n"
) -> Path:
    """Write a bundle."""
    folder.mkdir()
    (folder / FORECASTS).write_text(forecasts, encoding="utf-8")
    if weights is not None:
        (folder / WEIGHTS).write_text(weights, encoding="utf-8")
    return folder
