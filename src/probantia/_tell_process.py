# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — one message in a process of its own
"""Load a messenger, let it deliver one message and write the path of its receipt to a descriptor.

:mod:`probantia._child_call` runs :func:`main` in a process of its own. That reads the call as one
JSON object from its standard input and works in the empty folder of the message. When anything
goes wrong on the way, there is no answer.
"""

from __future__ import annotations

import json
import os
import sys
from importlib.metadata import EntryPoint
from pathlib import Path
from typing import cast

from probantia.blockers import MESSENGERS_GROUP, Tell


def main() -> None:
    """Deliver one message."""
    call = json.load(sys.stdin.buffer)
    folder = Path(call["folder"])
    os.chdir(folder)
    entry = EntryPoint(name=call["name"], value=call["target"], group=MESSENGERS_GROUP)
    tell = cast(Tell, entry.load())
    message = Path(call["message"]).read_bytes()
    receipt = tell(message, to=call["to"], party=call["party"], folder=folder)
    with os.fdopen(int(sys.argv[1]), "wb") as handle:
        handle.write(json.dumps({"receipt": receipt}, allow_nan=False).encode())
