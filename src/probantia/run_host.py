# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — offer of a machine
"""Say what this machine offers to the calling process: processors, memory and space.

A machine can hold far more than a process may use. The numbers are therefore the smaller ones of
what the machine has free and what the limits of the control group leave. Another program can take
the memory or the space a moment later; nothing is reserved.

Examples
--------
>>> offer = host_offer(Path("/"))
>>> offer.root_filesystem
True
"""

from __future__ import annotations

import os
from pathlib import Path

from probantia._control_group import Share, within_limits
from probantia.run_error import RunError
from probantia.run_record import Host

__all__ = ["host_offer"]


def _available_memory(facts: str) -> int:
    """Return the bytes that the kernel estimates as available without swapping."""
    lines = dict(line.split(":", 1) for line in facts.splitlines())
    return int(lines["MemAvailable"].split()[0]) * 1024


def host_offer(folder: Path) -> Host:
    """Return what the machine offers to this process now.

    Parameters
    ----------
    folder : Path
        A folder on the file system on which the run is to be stored.

    Returns
    -------
    Host
        The machine type and the kernel, the processors and the memory that the process may use,
        the space that a program without special rights may fill, and whether ``folder`` lies on
        the root file system.

    Raises
    ------
    RunError
        ``unavailable`` when the folder or a fact of the machine cannot be read.
    """
    try:
        space = os.statvfs(folder)
        on_root = os.stat(folder).st_dev == os.stat("/").st_dev
        memory = _available_memory(Path("/proc/meminfo").read_text(encoding="ascii"))
        membership = Path("/proc/self/cgroup").read_text(encoding="utf-8")
        share = Share(len(os.sched_getaffinity(0)), memory)
        share = within_limits(share, membership, Path("/sys/fs/cgroup"))
    except OSError:
        raise RunError("unavailable", "the folder or the machine cannot be read") from None
    system = os.uname()
    return Host(
        architecture=system.machine,
        kernel=system.release,
        processors=share.processors,
        memory_bytes=share.memory_bytes,
        free_bytes=space.f_bavail * space.f_frsize,
        root_filesystem=on_root,
    )
