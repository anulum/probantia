# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — ordered runs for the tests of the launcher
"""Make everything that a launch needs: an installed harness, a frame, an order and the events."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

import plain_harness
from cycle_documents import FRAME, Document, digest, encode, until
from probantia.run_launch import open_ordered_run
from probantia.run_order import RunOrder, parse_order
from real_runs import child_environment, sources

ROOT = Path(__file__).resolve().parents[1]
#: What the package of the tests offers, by the name of the entry point.
OFFERED = {
    **{name: name for name in ("start", "talk", "fail", "half", "die", "stay", "tell", "mortal")},
    "blind": "blind",
    "absent": "absent",
}
REQUEST = digest("request_execution: execution_request")


def install(
    monkeypatch: pytest.MonkeyPatch,
    site: Path,
    offered: Mapping[str, str] = OFFERED,
    *,
    package: str = "plain-harness",
    version: str = "1.0",
) -> None:
    """Put a package that offers harnesses where this process and its children find it."""
    module = package.replace("-", "_")
    site.mkdir(parents=True, exist_ok=True)
    (site / f"{module}.py").symlink_to(plain_harness.__file__)
    metadata = site / f"{module}-{version}.dist-info"
    metadata.mkdir()
    (metadata / "METADATA").write_text(
        f"Metadata-Version: 2.4\nName: {package}\nVersion: {version}\n", encoding="utf-8"
    )
    rows = "".join(f"{name} = {module}:{target}\n" for name, target in offered.items())
    (metadata / "entry_points.txt").write_text(f"[probantia.harnesses]\n{rows}", encoding="utf-8")
    monkeypatch.syspath_prepend(site)
    before = os.environ.get("PYTHONPATH", child_environment()["PYTHONPATH"])
    monkeypatch.setenv("PYTHONPATH", f"{site}{os.pathsep}{before}")


def measure_children(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    """Have coverage, where it is installed, measure the processes of the harnesses as well."""
    data = os.environ.get("COVERAGE_FILE", str(ROOT / ".tool-cache/coverage/data"))
    settings = folder / "coverage-of-children"
    settings.write_text(
        f"[run]\nbranch = true\nparallel = true\ndata_file = {data}\n"
        f"source =\n  {ROOT / 'src'}\n  {ROOT / 'tests'}\n"
        "disable_warnings = no-data-collected\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("COVERAGE_PROCESS_START", str(settings))


@dataclass
class Launch:
    """One order with its events, and the folder in which the run is to be stored."""

    place: Path
    document: dict[str, Any]
    frame_sha256: str

    @property
    def run(self) -> Path:
        """Return the folder of the run."""
        return self.place / "run"

    @property
    def order(self) -> RunOrder:
        """Return the order as the package reads it."""
        return parse_order(json.dumps(self.document).encode())

    def told(self, act: str) -> list[Document]:
        """Return the events up to an act. Those of a run cite its stored documents."""
        text = json.dumps(until(act)).replace(FRAME, self.frame_sha256)
        documents: list[Document] = json.loads(text)
        for document in documents:
            witness = self.run / "before.json"
            if document["act"] == "start_run" and witness.exists():
                stored = hashlib.sha256(witness.read_bytes()).hexdigest()
                document["records"][0]["sha256"] = stored
        return documents

    def history(self, act: str) -> bytes:
        """Return the events up to an act as the file that holds them."""
        return encode(self.told(act))

    def files(self, act: str = "start_run") -> tuple[str, str, str]:
        """Write the order and the events, and return their paths and that of the run."""
        order, history = self.place / "order.json", self.place / "events.json"
        order.write_text(json.dumps(self.document), encoding="utf-8")
        history.write_bytes(self.history(act))
        return str(order), str(history), str(self.run)

    def opened(self) -> Launch:
        """Open the run."""
        open_ordered_run(self.run, self.order, self.history("grant_compute"))
        return self


def launch(place: Path, harness: str = "start", **changes: Any) -> Launch:
    """Write the program, its numbers and the frame, and order the run."""
    place.mkdir(exist_ok=True)
    reads = sources(place)
    protocol = place / "protocol"
    protocol.mkdir()
    (protocol / "frame.json").write_text('{"question": "what is the sum?"}\n', encoding="utf-8")
    reads["protocol"] = protocol
    document = {
        "schema_id": "probantia.run_order.v1",
        "attempt_id": "add-1",
        "command": [str(reads["tools"] / "add"), str(reads["data"] / "numbers")],
        "environment": [{"name": "PATH", "value": "/usr/bin:/bin"}],
        "bounds": {"seconds": 120, "output_bytes": 4096},
        "expected_files": ["sum.txt"],
        "need": {
            "processors": 0,
            "memory_bytes": 0,
            "free_bytes": 0,
            "root_filesystem": True,
        },
        "harness": harness,
        "host": "host-a",
        "reads": [{"name": name, "path": str(reads[name])} for name in sorted(reads)],
        "frame": {"folder": "protocol", "path": "frame.json"},
        "release": None,
        **changes,
    }
    frame = hashlib.sha256((protocol / "frame.json").read_bytes()).hexdigest()
    return Launch(place, document, frame)
