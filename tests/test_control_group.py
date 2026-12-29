# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the limits of control groups
"""Read limits in the form in which the kernel writes them, and those of this very process."""

from __future__ import annotations

from pathlib import Path

import pytest

from probantia._control_group import Share, within_limits

MIB = 1 << 20
#: What a machine offers without any limit.
WHOLE = Share(8, 32 * MIB)


def _group(folder: Path, processors: str, memory: str, used: int = 0, cache: int = 0) -> None:
    """Write the files of one group as the kernel shows them."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "cpu.max").write_text(f"{processors} 100000\n", encoding="ascii")
    (folder / "memory.max").write_text(f"{memory}\n", encoding="ascii")
    (folder / "memory.current").write_text(f"{used}\n", encoding="ascii")
    statistics = f"anon {used - cache}\nfile {cache}\nactive_file 7\ninactive_file {cache}\n"
    (folder / "memory.stat").write_text(statistics, encoding="ascii")


def test_a_group_without_limits_leaves_everything(tmp_path: Path) -> None:
    """Say nothing where the kernel writes that there is no limit."""
    _group(tmp_path / "a", "max", "max", 5 * MIB)
    assert within_limits(WHOLE, "0::/a\n", tmp_path) == WHOLE


def test_a_limit_above_the_share_changes_nothing(tmp_path: Path) -> None:
    """Leave what the machine has when its groups would allow more."""
    _group(tmp_path / "a", "900000", str(64 * MIB))
    assert within_limits(WHOLE, "0::/a\n", tmp_path) == WHOLE


def test_the_tightest_group_on_the_way_decides(tmp_path: Path) -> None:
    """Ask every group from that of the process up to the root of the hierarchy."""
    _group(tmp_path / "a" / "b" / "c", "800000", str(64 * MIB), MIB)
    _group(tmp_path / "a" / "b", "250000", "max")
    _group(tmp_path / "a", "max", str(8 * MIB), 5 * MIB)
    assert within_limits(WHOLE, "0::/a/b/c\n", tmp_path) == Share(2, 3 * MIB)
    _group(tmp_path, "100000", str(2 * MIB), MIB)  # the root of a container has limits as well
    assert within_limits(WHOLE, "0::/a/b/c\n", tmp_path) == Share(1, MIB)
    assert within_limits(WHOLE, "0::/\n", tmp_path) == Share(1, MIB)


def test_a_group_beside_the_way_does_not_count(tmp_path: Path) -> None:
    """Leave out a group that neither holds the process nor lies above it."""
    _group(tmp_path / "a", "300000", "max")
    _group(tmp_path / "b", "100000", str(MIB))
    assert within_limits(WHOLE, "0::/a\n", tmp_path) == Share(3, WHOLE.memory_bytes)
    _group(tmp_path / "mount" / "a", "300000", "max")
    _group(tmp_path, "100000", str(MIB))
    assert within_limits(WHOLE, "0::/a\n", tmp_path / "mount") == Share(3, WHOLE.memory_bytes)


def test_memory_that_the_kernel_can_drop_is_left(tmp_path: Path) -> None:
    """Count the inactive cache as free, and say zero for a group above its limit."""
    _group(tmp_path / "a", "max", str(8 * MIB), 7 * MIB, 4 * MIB)
    assert within_limits(WHOLE, "0::/a\n", tmp_path).memory_bytes == 5 * MIB
    _group(tmp_path / "a", "max", str(8 * MIB), 9 * MIB)
    assert within_limits(WHOLE, "0::/a\n", tmp_path).memory_bytes == 0


def test_a_part_of_a_processor_is_no_whole_one(tmp_path: Path) -> None:
    """Round the share of time down to whole processors."""
    _group(tmp_path / "a", "99999", "max")
    assert within_limits(WHOLE, "0::/a\n", tmp_path).processors == 0


@pytest.mark.parametrize(
    "membership", ["", "4:memory:/a\n1:name=systemd:/a\n", "0::/gone\n", "10::/a\n"]
)
def test_without_the_unified_hierarchy_no_limit_is_known(tmp_path: Path, membership: str) -> None:
    """Know no limit of the old hierarchies, nor of a group that is no longer there."""
    _group(tmp_path / "a", "100000", str(MIB))
    assert within_limits(WHOLE, membership, tmp_path) == WHOLE


def test_a_line_of_an_old_hierarchy_names_no_group(tmp_path: Path) -> None:
    """Leave such a line alone, even when a folder has its text as a name."""
    _group(tmp_path / "4:memory:" / "a", "100000", str(MIB))
    assert within_limits(WHOLE, "4:memory:/a\n", tmp_path) == WHOLE


def test_the_unified_line_counts_beside_the_old_ones(tmp_path: Path) -> None:
    """Find the one line of the unified hierarchy among those of the old ones."""
    _group(tmp_path / "a", "100000", str(MIB))
    assert within_limits(WHOLE, "4:memory:/b\n0::/a\n", tmp_path) == Share(1, MIB)
