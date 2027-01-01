# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — how much of a history an authority for time stamps has seen
"""Say which events of a history stood there, and by when, on the word of somebody outside.

A history says of itself when each event was recorded, and whoever may write into its folder can
replace it by another legal one. The digest of the history names all its events with their times. A
time stamp over that digest shows that exactly these events existed at the stated time. A history
that was written anew no longer begins with them, and the stamp covers nothing of it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from probantia._time_stamp import latest_moment
from probantia.cycle_folder import read_whole_file
from probantia.event_json import history_sha256
from probantia.events import Event


@dataclass(frozen=True, slots=True)
class StampedHistory:
    """The beginning of a history that an authority has seen.

    Attributes
    ----------
    events : int
        How many events it has.
    history_sha256 : str
        The digest of these events, which the authority has stamped.
    last_act : str
        The act of the last of them.
    last_recorded_utc : str
        When the recorder says that it was recorded.
    no_later_than : str
        When all of them stood there at the latest, by the clock of the authority.
    """

    events: int
    history_sha256: str
    last_act: str
    last_recorded_utc: str
    no_later_than: str

    @property
    def clocks_agree(self) -> bool:
        """Say whether the recorder names no time after the moment at which the event was seen."""
        last, seen = self.last_recorded_utc, self.no_later_than
        return datetime.fromisoformat(last) <= datetime.fromisoformat(seen)


def stamped_history(events: Sequence[Event], stamp: Path, roots: Path) -> StampedHistory | None:
    """Return the longest beginning of a history that a time stamp covers.

    A stamp or a file of certificates that cannot be read raises ``CycleFolderError``.

    Parameters
    ----------
    events : Sequence[Event]
        The history as it lies there now.
    stamp : Path
        The answer of the authority, a time-stamp response in DER.
    roots : Path
        The certificates that are trusted, in PEM.

    Returns
    -------
    StampedHistory | None
        The covered events, or nothing when the stamp is about something else, is broken or does not
        lead to one of the certificates.
    """
    data = read_whole_file(stamp, "the stamp")
    read_whole_file(roots, "the file of the certificates")
    for count in range(len(events), 0, -1):
        sha256 = history_sha256(events[:count])
        # A response holds the stamped digest as it is, so no other beginning needs a check.
        if bytes.fromhex(sha256) in data:
            latest = latest_moment(stamp, sha256, roots)
            if latest is None:
                return None
            last, seen = events[count - 1], latest.strftime("%Y-%m-%dT%H:%M:%SZ")
            return StampedHistory(count, sha256, last.act, last.recorded_utc, seen)
    return None
