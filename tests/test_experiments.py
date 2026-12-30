# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of finding and asking installed experiments
"""Install small packages with experiments into folders, find them, and ask them about real files."""

from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import pytest
from probantia_admission.adapter import AdapterFault, Examination

from probantia.experiments import (
    ExperimentError,
    InstalledExperiment,
    examine_experiment,
    find_experiment,
    installed_experiments,
)
from weighings import DECLARATION, bundle, installed

SOUND = "empty pan,1\nsample 1,5\nsample 2,8\n"


def test_experiments_are_found_by_the_metadata_of_their_packages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Name every experiment with its package, by name and package, and load none of them."""
    before = installed_experiments()
    last, first = tmp_path / "last", tmp_path / "first"
    installed(last, "scale-b", "2.0", {"weighings": "Weighings", "a talk": "Talks"}, "scale_b")
    installed(first, "scale-a", "1.1", {"weighings": "Weighings"}, "scale_a")
    for site in (first, last):
        monkeypatch.syspath_prepend(site)
    found = [one for one in installed_experiments() if one not in before]
    assert found == [
        InstalledExperiment("a talk", "scale-b", "2.0", "scale_b:Talks"),
        InstalledExperiment("weighings", "scale-a", "1.1", "scale_a:Weighings"),
        InstalledExperiment("weighings", "scale-b", "2.0", "scale_b:Weighings"),
    ]
    assert not {"scale_a", "scale_b"} & sys.modules.keys()


def test_another_entry_point_is_no_experiment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pass over what a package names in another group, such as its commands."""
    before = installed_experiments()
    installed(tmp_path, "tool", "1.0", {}, "tool_module")
    (tmp_path / "tool-1.0.dist-info" / "entry_points.txt").write_text(
        "[console_scripts]\nweighings = tool_module:Weighings\n", encoding="utf-8"
    )
    monkeypatch.syspath_prepend(tmp_path)
    assert installed_experiments() == before


def test_a_name_belongs_to_one_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Return the only experiment of a name, and never choose between two."""
    installed(tmp_path / "a", "scale-a", "1.0", {"alone": "Weighings", "both": "Talks"}, "one_a")
    installed(tmp_path / "b", "scale-b", "1.0", {"both": "Weighings"}, "one_b")
    for site in ("a", "b"):
        monkeypatch.syspath_prepend(tmp_path / site)
    assert find_experiment("alone").package == "scale-a"
    for name, code, detail in (
        ("Alone", "unknown_experiment", "no installed package has it"),
        ("both", "ambiguous_experiment", "more than one has it: scale-a, scale-b"),
    ):
        with pytest.raises(ExperimentError) as error:
            find_experiment(name)
        assert (error.value.code, error.value.detail) == (code, detail)
        assert str(error.value) == f"{code}: {detail}"


def test_an_experiment_answers_about_folders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Load the package only now, and return its declaration, its answers and the comparison."""
    installed(tmp_path / "site", "scale", "1.0", {"weighings": "Weighings"}, "scale_asked")
    monkeypatch.syspath_prepend(tmp_path / "site")
    folders = [
        bundle(tmp_path / "full", weights=SOUND),
        bundle(tmp_path / "bare", weights=None),
    ]
    experiment = find_experiment("weighings")
    assert "scale_asked" not in sys.modules
    found = examine_experiment(experiment, folders)
    assert "scale_asked" in sys.modules
    assert isinstance(found, Examination)
    assert found.declaration == DECLARATION
    assert [one.inspection.ground for one in found.bundles] == [None, "no_weights"]
    assert found.comparisons[0][1].result == "undecided"


@pytest.mark.parametrize(
    ("target", "exception"),
    [
        ("scale_missing:Weighings", "ModuleNotFoundError"),
        ("scale_broken:Nothing", "AttributeError"),
        ("scale_broken:bundle", "TypeError"),
    ],
)
def test_a_package_that_cannot_be_loaded_is_a_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: str, exception: str
) -> None:
    """Say of an experiment that it broke, and nothing about the bundle."""
    installed(tmp_path / "site", "scale", "1.0", {}, "scale_broken")
    monkeypatch.syspath_prepend(tmp_path / "site")
    experiment = InstalledExperiment("weighings", "scale", "1.0", target)
    faults = examine_experiment(experiment, [bundle(tmp_path / "full", weights=SOUND)])
    questions = ("declaration", "inspect(0)", "outcome(0)", "compare(0, 0)")
    assert faults == tuple(AdapterFault("raised", where, exception) for where in questions)


def test_a_refusal_crosses_to_another_process() -> None:
    """Keep the code and the detail when a worker hands the refusal over."""
    with ProcessPoolExecutor(1, get_context("spawn")) as pool:
        there = pool.submit(find_experiment, "no such experiment").exception(timeout=300)
    assert isinstance(there, ExperimentError)
    assert (there.code, there.detail) == ("unknown_experiment", "no installed package has it")
