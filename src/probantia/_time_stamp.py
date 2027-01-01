# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the time stamp of an authority over registered forecasts
"""Check the time stamp that an authority gave to registered forecasts.

An authority for time stamps signs a digest together with its own time, in the form of RFC 3161. The
system's ``openssl`` checks the signature and the certificates of the answer, against the roots that
the study has frozen and at the moment that the stamp states, so that a stamp holds later too, when
the certificate of its authority has ended. This module chooses the call and reads the time; it
computes no signature.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

from probantia._child_call import call_tool

OPENSSL = "/usr/bin/openssl"
# A minute only stops a call that hangs; the two calls take milliseconds.
SECONDS = 60
MAX_TEXT_BYTES = 1_048_576
#: How far the clock of an authority may be off that does not say so.
UNSTATED = timedelta(minutes=1)
_MONTHS: Sequence[str] = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
_TIME = re.compile(
    rf"(?m)^Time stamp: ({'|'.join(_MONTHS)}) {{1,2}}(\d{{1,2}}) "
    r"(\d\d):(\d\d):(\d\d)(?:\.\d+)? (\d{4}) GMT$"
)
_ACCURACY = re.compile(r"(?m)^Accuracy: (0x[0-9A-F]{1,8}|unspecified) seconds, ")


def stamped_digest(forecasts: Sequence[str]) -> str:
    """Return the digest that a stamp over registered forecasts has to hold.

    It is the digest of the forecast. Of several it is that of the text with one digest a line, in
    the order of the event.
    """
    if len(forecasts) == 1:
        return forecasts[0]
    return sha256("".join(f"{one}\n" for one in forecasts).encode()).hexdigest()


def _latest(text: str) -> datetime | None:
    """Return the last moment at which a printed stamp can have been given."""
    time, accuracy = _TIME.search(text), _ACCURACY.search(text)
    if time is None:
        return None
    day, hours, minutes, whole, year = map(int, time.groups()[1:])
    midnight = datetime(year, _MONTHS.index(time[1]) + 1, day, tzinfo=UTC)
    stated = midnight + timedelta(hours=hours, minutes=minutes, seconds=whole)
    if accuracy is None:
        return stated + UNSTATED
    # A fraction of a second can stand in the time and in the accuracy, and neither is read.
    seconds = 0 if accuracy[1] == "unspecified" else int(accuracy[1], 16)
    return stated + timedelta(seconds=seconds + 2)


def latest_moment(
    stamp: Path, digest: str, roots: Path, *, openssl: str = OPENSSL
) -> datetime | None:
    """Return the moment before which an authority has seen a digest.

    A program that cannot be started raises ``OSError``.

    Parameters
    ----------
    stamp : Path
        The answer of the authority, a time-stamp response in DER.
    digest : str
        What it must have stamped.
    roots : Path
        The certificates that the study trusts, in PEM.
    openssl : str
        The program that checks.

    Returns
    -------
    datetime | None
        The stated time and the greatest error of the clock, or nothing when the stamp is broken,
        is about something else or does not lead to one of the roots. ``openssl`` says why on the
        standard error.
    """
    shown = [openssl, "ts", "-reply", "-in", str(stamp), "-text"]
    _, text = call_tool(shown, seconds=SECONDS, limit=MAX_TEXT_BYTES)
    latest = _latest(text.decode("utf-8", "replace"))
    if latest is None:
        return None
    checked = [openssl, "ts", "-verify", "-in", str(stamp), "-digest", digest]
    checked += ["-CAfile", str(roots), "-attime", str(int(latest.timestamp()))]
    code, _ = call_tool(checked, seconds=SECONDS, limit=MAX_TEXT_BYTES)
    return latest if code == 0 else None
