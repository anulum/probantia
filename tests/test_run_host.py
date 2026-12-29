# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the offer of a machine
"""Ask this very machine what it offers, and compare the answer with other programs."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from probantia.run_error import RunError
from probantia.run_host import host_offer
from real_runs import child_environment


def test_the_offer_is_that_of_this_machine(tmp_path: Path) -> None:
    """Name the machine as its own programs do, and offer no more than it has."""
    offer = host_offer(tmp_path)
    names = subprocess.run(["/usr/bin/uname", "-m", "-r"], capture_output=True, check=True)
    assert names.stdout.decode().split() == [offer.kernel, offer.architecture]
    assert 0 <= offer.processors <= len(os.sched_getaffinity(0))
    assert 0 < offer.memory_bytes < os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    (tmp_path / "taken").write_bytes(os.urandom(1 << 20))
    space = os.statvfs(tmp_path)
    whole = space.f_blocks * space.f_frsize
    assert 0 < host_offer(tmp_path).free_bytes <= whole - (1 << 20)


def test_the_offer_follows_the_processors_of_the_process(tmp_path: Path) -> None:
    """Offer one processor to a process that may use only one of them."""
    code = (
        "import os, sys; from pathlib import Path; from probantia.run_host import host_offer;"
        "os.sched_setaffinity(0, {min(os.sched_getaffinity(0))});"
        "print(host_offer(Path(sys.argv[1])).processors)"
    )
    command = [sys.executable, "-c", code, str(tmp_path)]
    found = subprocess.run(
        command, env=child_environment(), capture_output=True, check=True, text=True
    ).stdout
    assert found.strip() in {"0", "1"}


def test_the_offer_asks_every_group_of_the_process(tmp_path: Path) -> None:
    """Read the limits of the group of a real process and of each group above it."""
    code = (
        "import sys; from pathlib import Path; from probantia.run_host import host_offer;"
        "opened = []; sys.addaudithook(lambda name, of: name == 'open' and opened.append(of[0]));"
        "host_offer(Path(sys.argv[1])); print(*opened, sep='\\n')"
    )
    command = [sys.executable, "-c", code, str(tmp_path)]
    found = subprocess.run(
        command, env=child_environment(), capture_output=True, check=True, text=True
    ).stdout
    # The child process is in the group of this one.
    [group] = [
        line.removeprefix("0::/")
        for line in Path("/proc/self/cgroup").read_text(encoding="utf-8").splitlines()
        if line.startswith("0::/")
    ]
    parts = Path("/sys/fs/cgroup", group).parts
    groups = {Path(*parts[:end]) for end in range(4, len(parts) + 1)}
    asked = {str(one / name) for one in groups for name in ("cpu.max", "memory.max")}
    assert asked <= {*found.splitlines()}


def test_the_offer_says_whether_the_folder_is_on_the_root_file_system() -> None:
    """Tell the root file system from the one that the kernel makes for its processes."""
    assert host_offer(Path("/")).root_filesystem
    elsewhere = host_offer(Path("/proc"))
    assert not elsewhere.root_filesystem
    assert elsewhere.free_bytes == 0


def test_a_folder_that_is_not_there_has_no_offer(tmp_path: Path) -> None:
    """Refuse a place where nothing can be stored."""
    with pytest.raises(RunError) as caught:
        host_offer(tmp_path / "nowhere")
    assert caught.value.code == "unavailable"
