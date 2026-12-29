# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the finder of harnesses
"""Find harnesses by the metadata of real packages in folders of the test."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from launches import install
from probantia.harnesses import find_harness, installed_harnesses
from probantia.run_error import RunError
from probantia.run_record import Harness


def test_harnesses_are_found_by_the_metadata_of_their_packages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Name every harness with its package, by name and package, and load none of them."""
    before = installed_harnesses()
    both = {"step": "start", "a talk": "talk"}
    install(monkeypatch, tmp_path / "last", both, package="step-b", version="2.0")
    install(monkeypatch, tmp_path / "first", {"step": "start"}, package="step-a", version="1.1")
    found = [one for one in installed_harnesses() if one not in before]
    assert found == [
        Harness("a talk", "step-b", "2.0", "step_b:talk"),
        Harness("step", "step-a", "1.1", "step_a:start"),
        Harness("step", "step-b", "2.0", "step_b:start"),
    ]
    assert not {"step_a", "step_b"} & sys.modules.keys()


def test_another_entry_point_is_no_harness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Pass over what a package names in another group, such as its commands."""
    before = installed_harnesses()
    install(monkeypatch, tmp_path, {}, package="tool")
    (tmp_path / "tool-1.0.dist-info" / "entry_points.txt").write_text(
        "[console_scripts]\nstep = tool:start\n", encoding="utf-8"
    )
    assert installed_harnesses() == before


def test_a_name_belongs_to_one_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Return the only harness of a name, and never choose between two."""
    install(monkeypatch, tmp_path / "a", {"alone": "start", "both": "talk"}, package="one-a")
    install(monkeypatch, tmp_path / "b", {"both": "start"}, package="one-b")
    assert find_harness("alone") == Harness("alone", "one-a", "1.0", "one_a:start")
    for name, code, detail in (
        ("Alone", "unknown_harness", "no installed package offers it"),
        ("both", "ambiguous_harness", "more than one package offers it: one-a, one-b"),
    ):
        with pytest.raises(RunError) as error:
            find_harness(name)
        assert (error.value.code, error.value.detail) == (code, detail)
