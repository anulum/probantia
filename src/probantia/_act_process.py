# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — process that lets a program take an act
"""Load a program, let it take one act and write its answer to a descriptor.

:mod:`probantia._child_call` runs :func:`main` in a process of its own. That reads the call as one
JSON object from its standard input and works in the empty folder of the act. When anything goes
wrong on the way, there is no answer.
"""

from __future__ import annotations

import json
import os
import sys
from importlib.metadata import EntryPoint
from pathlib import Path
from typing import cast

from probantia.act_programs import ACTS_GROUP, TakeAct


def main() -> None:
    """Answer one call."""
    call = json.load(sys.stdin.buffer)
    folder = Path(call["folder"])
    os.chdir(folder)
    entry = EntryPoint(name=call["name"], value=call["target"], group=ACTS_GROUP)
    take = cast(TakeAct, entry.load())
    history = Path(call["history"]).read_bytes()
    answer = take(call["act"], history, cycle=Path(call["cycle"]), folder=folder)
    said = {
        "outcome": answer.outcome,
        "records": [[kind, path] for kind, path in answer.records],
        "terms": answer.terms,
    }
    with os.fdopen(int(sys.argv[1]), "wb") as handle:
        handle.write(json.dumps(said, allow_nan=False).encode())
