# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — documents of a run for tests
"""Hold one sound document of each kind of a run, and change them at one place."""

from __future__ import annotations

import hashlib
import json
from typing import Any

SCHEMA_ID = "probantia.run_record.v1"
#: Stands for a member that a document loses.
GONE = object()


def digest(text: str) -> str:
    """Return the SHA-256 of a text."""
    return hashlib.sha256(text.encode()).hexdigest()


def file(name: str, content: str, *, executable: bool = False) -> dict[str, Any]:
    """Return a file of an image."""
    size = len(content.encode())
    return {"name": name, "size": size, "sha256": digest(content), "executable": executable}


DATA = {"folders": ["day"], "files": [file("day/a.csv", "1\n2\n"), file("notes.txt", "")]}
TOOLS = {"folders": [], "files": [file("step", "#!/bin/sh\n", executable=True)]}

BEFORE: dict[str, Any] = {
    "schema_id": SCHEMA_ID,
    "record": "pre_execution_witness",
    "recorded_utc": "2026-12-27T09:00:00Z",
    "plan": {
        "frame_sha256": digest("frame"),
        "attempt_id": "run-1",
        "command": ["/tools/step", "", "--days=1"],
        "environment": [{"name": "LANG", "value": "C.UTF-8"}, {"name": "SEED", "value": ""}],
        "bounds": {"seconds": 60, "output_bytes": 4096},
        "expected_files": ["sum.txt"],
        "need": {
            "processors": 2,
            "memory_bytes": 1024,
            "free_bytes": 1024,
            "root_filesystem": True,
        },
        "harness": {
            "name": "steps",
            "package": "a-harness",
            "version": "1.0",
            "target": "a_harness:run",
        },
    },
    "reads": [{"name": "data", "image": DATA}, {"name": "tools", "image": TOOLS}],
    "host": {
        "architecture": "x86_64",
        "kernel": "6.8.0-90-generic",
        "processors": 2,
        "memory_bytes": 512,
        "free_bytes": 1024,
        "root_filesystem": True,
    },
    "shortfalls": ["memory"],
}
AFTER: dict[str, Any] = {
    "schema_id": SCHEMA_ID,
    "record": "final_image_witness",
    "before_sha256": digest("before"),
    "recorded_utc": "2026-12-27T09:01:00Z",
    "ending": "exited",
    "code": 0,
    "output": {"folders": ["log"], "files": [file("sum.txt", "3\n")]},
    "reads": [
        {"name": "data", "differences": [{"path": "notes.txt", "kind": "changed"}]},
        {"name": "tools", "differences": {"code": "unsupported_file", "detail": "link"}},
    ],
}
MANIFEST: dict[str, Any] = {
    "schema_id": SCHEMA_ID,
    "record": "run_manifest",
    "before_sha256": digest("before"),
    "after_sha256": digest("after"),
    "spend_entry_sha256": digest("spend"),
    "recorded_utc": "2026-12-27T09:02:00Z",
    "state": "complete",
}
SOUND = {"before": BEFORE, "after": AFTER, "manifest": MANIFEST}

type Place = tuple[str | int, ...]


def changed(document: dict[str, Any], place: Place, value: Any) -> dict[str, Any]:
    """Return a copy with another value at one place, or without the member for ``GONE``."""
    result: dict[str, Any] = json.loads(json.dumps(document))
    holder: Any = result
    for step in place[:-1]:
        holder = holder[step]
    if value is GONE:
        del holder[place[-1]]
    else:
        holder[place[-1]] = value
    return result


def encode(document: Any) -> bytes:
    """Return the one form of a document whose names are ASCII."""
    text = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return text.encode()


_PLAN, _HOST = ("plan",), ("host",)
_IMAGE = ("reads", 0, "image")
_VALUE, _TYPE = "invalid_value", "wrong_type"
_LONG = "a" * 129
#: The document, the place, its new value, the refusal of the reader, and whether the schema
#: refuses the change as well.
BROKEN: dict[str, tuple[str, Place, Any, str, bool]] = {
    "another schema": ("before", ("schema_id",), "probantia.run_record.v2", "wrong_schema", True),
    "another kind": ("after", ("record",), "run_manifest", "wrong_schema", True),
    "a time with a line end": (
        "before",
        ("recorded_utc",),
        "2026-12-27T09:00:00Z\n",
        _VALUE,
        True,
    ),
    "a day that is none": ("before", ("recorded_utc",), "2026-02-30T09:00:00Z", _VALUE, False),
    "a time of another zone": (
        "manifest",
        ("recorded_utc",),
        "2026-12-27T09:02:00+01:00",
        _VALUE,
        True,
    ),
    "a digest in capitals": ("before", (*_PLAN, "frame_sha256"), "A" * 64, _VALUE, True),
    "a digest with a line end": (
        "manifest",
        ("after_sha256",),
        digest("after") + "\n",
        _VALUE,
        True,
    ),
    "an attempt in a sentence": ("before", (*_PLAN, "attempt_id"), "It ran", _VALUE, True),
    "an attempt with a line end": ("before", (*_PLAN, "attempt_id"), "run-1\n", _VALUE, True),
    "an attempt of 129 characters": ("before", (*_PLAN, "attempt_id"), _LONG, _VALUE, True),
    "no program": ("before", (*_PLAN, "command"), [], "empty_set", True),
    "an empty program": ("before", (*_PLAN, "command", 0), "", "empty_set", True),
    "an argument with a null": ("before", (*_PLAN, "command", 1), "a\0b", _VALUE, True),
    "a variable without a name": ("before", (*_PLAN, "environment", 0, "name"), "", _VALUE, True),
    "a variable with a sign": ("before", (*_PLAN, "environment", 0, "name"), "A=B", _VALUE, True),
    "variables out of order": (
        "before",
        (*_PLAN, "environment", 0, "name"),
        "TZ",
        _VALUE,
        False,
    ),
    "a variable twice": ("before", (*_PLAN, "environment", 0, "name"), "SEED", _VALUE, False),
    "no time": ("before", (*_PLAN, "bounds", "seconds"), 0, _VALUE, True),
    "an output below zero": ("before", (*_PLAN, "bounds", "output_bytes"), -1, _VALUE, True),
    "an expected file above": ("before", (*_PLAN, "expected_files", 0), "../sum.txt", _VALUE, True),
    "a need below zero": ("before", (*_PLAN, "need", "processors"), -1, _VALUE, True),
    "a permission as a number": ("before", (*_PLAN, "need", "root_filesystem"), 1, _TYPE, True),
    "a harness without a name": ("before", (*_PLAN, "harness", "name"), "", _VALUE, True),
    "a version with a space": ("before", (*_PLAN, "harness", "version"), "1 0", _VALUE, True),
    "a package with a line end": (
        "before",
        (*_PLAN, "harness", "package"),
        "a-harness\n",
        _VALUE,
        True,
    ),
    "a harness that lies nowhere": ("before", (*_PLAN, "harness", "target"), "", _VALUE, True),
    "a harness as a word": ("before", (*_PLAN, "harness"), "steps", _TYPE, True),
    "a folder name in capitals": ("before", ("reads", 0, "name"), "Data", _VALUE, True),
    "a folder name with a line end": ("before", ("reads", 0, "name"), "data\n", _VALUE, True),
    "a folder name of 65 letters": ("before", ("reads", 0, "name"), "a" * 65, _VALUE, True),
    "folders out of order": ("before", ("reads", 0, "name"), "work", _VALUE, False),
    "a path that is absolute": ("before", (*_IMAGE, "folders", 0), "/day", _VALUE, True),
    "a path to the folder itself": ("before", (*_IMAGE, "folders", 0), ".", _VALUE, True),
    "a path with a way up": ("before", (*_IMAGE, "files", 0, "name"), "day/../a", _VALUE, True),
    "a path that ends above": ("before", (*_IMAGE, "files", 0, "name"), "day/..", _VALUE, True),
    "a path with two slashes": ("before", (*_IMAGE, "files", 0, "name"), "day//a", _VALUE, True),
    "a path that ends in a slash": ("before", (*_IMAGE, "folders", 0), "day/", _VALUE, True),
    "a path with a null": ("before", (*_IMAGE, "files", 1, "name"), "n\0", _VALUE, True),
    "an empty path": ("before", (*_IMAGE, "folders", 0), "", _VALUE, True),
    "a file without its folder": ("before", (*_IMAGE, "folders"), [], _VALUE, False),
    "a file that is a folder": (
        "before",
        (*_IMAGE, "folders"),
        ["day", "notes.txt"],
        _VALUE,
        False,
    ),
    "a file twice": ("before", (*_IMAGE, "files", 0, "name"), "notes.txt", _VALUE, False),
    "a size below zero": ("before", (*_IMAGE, "files", 0, "size"), -1, _VALUE, True),
    "a right as a word": ("before", (*_IMAGE, "files", 0, "executable"), "no", _TYPE, True),
    "a kernel with a space": ("before", (*_HOST, "kernel"), "Linux 6", _VALUE, True),
    "a machine without a name": ("before", (*_HOST, "architecture"), "", _VALUE, True),
    "processors below zero": ("before", (*_HOST, "processors"), -1, _VALUE, True),
    "a shortfall that is no word": ("before", ("shortfalls", 0), "money", _VALUE, True),
    "a shortfall twice": ("before", ("shortfalls",), ["memory", "memory"], _VALUE, True),
    "a shortfall that is not said": ("before", ("shortfalls",), [], _VALUE, False),
    "a shortfall that is none": (
        "before",
        ("shortfalls",),
        ["processors", "memory"],
        _VALUE,
        False,
    ),
    "an ending that is no word": ("after", ("ending",), "crashed", _VALUE, True),
    "an exit without its code": ("after", ("code",), None, _TYPE, True),
    "an exit code below zero": ("after", ("code",), -1, _VALUE, True),
    "an exit code of 256": ("after", ("code",), 256, _VALUE, True),
    "a code at a time limit": ("after", ("ending",), "time_limit", _VALUE, True),
    "a code at an output limit": ("after", ("ending",), "output_limit", _VALUE, True),
    "a code that nobody saw": ("after", ("ending",), "unobserved", _VALUE, True),
    "a signal of no number": ("after", ("ending",), "signalled", _VALUE, True),
    "an output refused by no word": (
        "after",
        ("output",),
        {"code": "too_ugly", "detail": "a"},
        _VALUE,
        True,
    ),
    "an output refused without a place": (
        "after",
        ("output",),
        {"code": "unavailable", "detail": ""},
        _VALUE,
        True,
    ),
    "a difference that is no word": (
        "after",
        ("reads", 0, "differences", 0, "kind"),
        "moved",
        _VALUE,
        True,
    ),
    "a difference above": (
        "after",
        ("reads", 0, "differences", 0, "path"),
        "../a",
        _VALUE,
        True,
    ),
    "a difference twice": (
        "after",
        ("reads", 0, "differences"),
        [{"path": "a", "kind": "added"}, {"path": "a", "kind": "changed"}],
        _VALUE,
        False,
    ),
    "a read folder twice": ("after", ("reads", 0, "name"), "tools", _VALUE, False),
    "a state that is no word": ("manifest", ("state",), "sound", _VALUE, True),
}
