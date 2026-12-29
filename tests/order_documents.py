# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — orders for the tests of their reader
"""Hold one sound order of a run, and every way to break a rule of one place."""

from __future__ import annotations

from typing import Any

from run_documents import GONE, Place, changed

__all__ = ["BROKEN", "GONE", "ORDER", "changed"]

ORDER: dict[str, Any] = {
    "schema_id": "probantia.run_order.v1",
    "attempt_id": "run-1",
    "command": ["/tools/step", "", "--days=1"],
    "environment": [{"name": "LANG", "value": "C.UTF-8"}, {"name": "SEED", "value": ""}],
    "bounds": {"seconds": 60, "output_bytes": 4096},
    "expected_files": ["day/sum.txt", "sum.txt"],
    "need": {
        "processors": 2,
        "memory_bytes": 1024,
        "free_bytes": 1024,
        "root_filesystem": True,
    },
    "harness": "isolated-step",
    "host": "host-a",
    "reads": [{"name": "data", "path": "/data"}, {"name": "protocol", "path": "/protocol v1"}],
    "frame": {"folder": "protocol", "path": "frames/frame.json"},
    "release": {"folder": "protocol", "path": "release.json"},
}

_VALUE, _TYPE = "invalid_value", "wrong_type"
#: The first number that a program with binary fractions cannot tell from its neighbour.
_TOO_LARGE = 2**53
#: The place, its new value, the refusal of the reader, and whether the schema refuses it as well.
BROKEN: dict[str, tuple[Place, Any, str, bool]] = {
    "another schema": (("schema_id",), "probantia.run_order.v2", "wrong_schema", True),
    "an attempt in a sentence": (("attempt_id",), "It ran", _VALUE, True),
    "an attempt with a line feed": (("attempt_id",), "run-1\n", _VALUE, True),
    "no program": (("command",), [], "empty_set", True),
    "a program without a path": (("command", 0), "step", _VALUE, True),
    "an argument with a null": (("command", 1), "a\0b", _VALUE, True),
    "a variable with a sign": (("environment", 0, "name"), "A=B", _VALUE, True),
    "variables out of order": (("environment", 0, "name"), "TZ", _VALUE, False),
    "no time": (("bounds", "seconds"), 0, _VALUE, True),
    "more than a year": (("bounds", "seconds"), 366 * 24 * 3600 + 1, _VALUE, True),
    "an output below zero": (("bounds", "output_bytes"), -1, _VALUE, True),
    "an output beyond every number": (
        ("bounds", "output_bytes"),
        _TOO_LARGE,
        "integer_out_of_range",
        True,
    ),
    "an expected file above": (("expected_files", 1), "../sum.txt", _VALUE, True),
    "an expected file twice": (("expected_files", 0), "sum.txt", _VALUE, False),
    "a need below zero": (("need", "processors"), -1, _VALUE, True),
    "processors beyond every number": (
        ("need", "processors"),
        _TOO_LARGE,
        "integer_out_of_range",
        True,
    ),
    "a memory below zero": (("need", "memory_bytes"), -1, _VALUE, True),
    "a memory beyond every number": (
        ("need", "memory_bytes"),
        _TOO_LARGE,
        "integer_out_of_range",
        True,
    ),
    "a space below zero": (("need", "free_bytes"), -1, _VALUE, True),
    "a space beyond every number": (
        ("need", "free_bytes"),
        _TOO_LARGE,
        "integer_out_of_range",
        True,
    ),
    "a permission as a number": (("need", "root_filesystem"), 1, _TYPE, True),
    "a harness without a name": (("harness",), "", _VALUE, True),
    "a harness with a space": (("harness",), "a step", _VALUE, True),
    "a harness with a line feed": (("harness",), "a-step\n", _VALUE, True),
    "a host with a line feed": (("host",), "host-a\n", _VALUE, True),
    "a host in capitals": (("host",), "Host-A", _VALUE, True),
    "a folder name in capitals": (("reads", 0, "name"), "Data", _VALUE, True),
    "a folder without a path": (("reads", 0, "path"), "", _VALUE, True),
    "a folder with a way of its own": (("reads", 0, "path"), "data", _VALUE, True),
    "a folder with a null": (("reads", 0, "path"), "/a\0", _VALUE, True),
    "folders out of order": (("reads", 0, "name"), "z", _VALUE, False),
    "a frame that lies above": (("frame", "path"), "../frame.json", _VALUE, True),
    "a frame in no folder": (("frame", "folder"), "tools", _VALUE, False),
    "a frame that is absent": (("frame",), None, _TYPE, True),
    "a release in no folder": (("release", "folder"), "tools", _VALUE, False),
    "a release as a path": (("release",), "release.json", _TYPE, True),
}
