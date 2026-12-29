# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — limits of a control group
"""Read what the limits of its control group leave to a process of processors and memory.

A limit of a group also holds for every group below it, so each group on the way to the root is
asked. Only the unified hierarchy (version 2) is read.
"""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Share:
    """The whole processors and the bytes of memory that a process may use."""

    processors: int
    memory_bytes: int


def _groups(membership: str, mount: Path) -> Generator[Path]:
    """Yield the group of a process and every group above it, the mounted one included."""
    for line in membership.splitlines():
        if line.startswith("0::/"):
            group = mount / line.removeprefix("0::/")
            yield from (group, *(above for above in group.parents if above.is_relative_to(mount)))


def _words(group: Path, name: str) -> list[str]:
    """Return the words of one file of a group; the root has no file for a limit."""
    try:
        return (group / name).read_text(encoding="ascii").split()
    except FileNotFoundError:
        return ["max"]


def _processors(group: Path) -> int | None:
    match _words(group, "cpu.max"):
        case [quota, period] if quota != "max":
            return int(quota) // int(period)
        case _:
            return None


def _memory(group: Path) -> int | None:
    limit = _words(group, "memory.max")[0]
    if limit == "max":
        return None
    used = int(_words(group, "memory.current")[0])
    statistics = _words(group, "memory.stat")
    # What the kernel can drop at once counts as used, although it is free for the next program.
    dropped = int(statistics[statistics.index("inactive_file") + 1])
    return max(0, int(limit) - used + dropped)


def within_limits(share: Share, membership: str, mount: Path) -> Share:
    """Return what the limits on the way from a group to the root leave of a share.

    ``membership`` is the text of ``/proc/PID/cgroup`` and ``mount`` the folder of the hierarchy.
    """
    groups = list(_groups(membership, mount))
    processors = [found for group in groups if (found := _processors(group)) is not None]
    memory = [found for group in groups if (found := _memory(group)) is not None]
    return Share(min([share.processors, *processors]), min([share.memory_bytes, *memory]))
