# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — process that calls a harness
"""Load a harness, let it start a program and say on a descriptor how the program ended.

:mod:`probantia._harness_call` runs :func:`main` in a process of its own. That reads the call as one
JSON object from its standard input. It writes what the program printed, or why the harness refused,
into the output of the run, and then its answer to the descriptor of its only argument. When
anything goes wrong on the way, there is no answer.
"""

from __future__ import annotations

import json
import os
import sys
from importlib.metadata import EntryPoint
from pathlib import Path
from typing import Any, cast

from probantia._strict_json import JsonValue, canonical_bytes
from probantia.harnesses import HARNESSES, StartProgram


def _store(path: Path, data: bytes) -> None:
    with path.open("xb") as handle:
        handle.write(data)


def _refused(output: Path, code: str, detail: str) -> dict[str, JsonValue]:
    _store(output / "refusal.json", canonical_bytes({"code": code, "detail": detail}))
    return {"ending": "not_started", "code": None}


def _answer(call: dict[str, Any]) -> dict[str, JsonValue]:
    output, release = Path(call["output"]), call["release"]
    try:
        entry = EntryPoint(name=call["name"], value=call["target"], group=HARNESSES)
        start = cast(StartProgram, entry.load())
    except Exception as error:  # a package can raise anything while it is imported
        return _refused(output, "harness_not_loadable", type(error).__name__)
    try:
        report = start(
            Path(call["frame"]),
            call["frame_sha256"],
            tuple(call["command"]),
            folder=Path(call["folder"]),
            seconds=call["seconds"],
            output_bytes=call["output_bytes"],
            environment=call["environment"],
            release=None if release is None else Path(release),
        )
    except Exception as error:
        code, detail = getattr(error, "code", None), getattr(error, "detail", None)
        if isinstance(code, str) and isinstance(detail, str):
            return _refused(output, code, detail)
        raise
    _store(output / "stdout", report.stdout)
    _store(output / "stderr", report.stderr)
    return {"ending": report.ending, "code": report.code}


def main() -> None:
    """Answer one call."""
    answer = _answer(json.load(sys.stdin.buffer))
    with os.fdopen(int(sys.argv[1]), "wb") as handle:
        handle.write(canonical_bytes(answer))
