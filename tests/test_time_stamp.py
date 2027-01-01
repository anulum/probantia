# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the check of a time stamp over registered forecasts
"""Let an authority of the tests stamp digests, and read what its stamps show and what they do not."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from probantia._time_stamp import latest_moment, stamped_digest
from time_stamps import Authority

DIGEST = hashlib.sha256(b"a forecast").hexdigest()
OTHER = hashlib.sha256(b"another forecast").hexdigest()
ACCURACY = "accuracy = secs:3, millisecs:500"


@pytest.fixture(scope="module")
def authority(tmp_path_factory: pytest.TempPathFactory) -> Authority:
    """Return one authority for all tests of this file."""
    return Authority(tmp_path_factory.mktemp("stamps") / "authority")


def latest(folder: Path, stamp: bytes, roots: bytes, digest: str = DIGEST) -> datetime | None:
    """Return what the check says about a stamp."""
    (folder / "stamp").write_bytes(stamp)
    (folder / "roots").write_bytes(roots)
    return latest_moment(folder / "stamp", digest, folder / "roots")


@pytest.mark.parametrize(
    ("settings", "error"),
    [
        ((ACCURACY,), timedelta(seconds=5)),
        (("accuracy = millisecs:500",), timedelta(seconds=2)),
        ((ACCURACY, "clock_precision_digits = 3"), timedelta(seconds=5)),
        ((), timedelta(minutes=1)),
    ],
)
def test_a_stamp_shows_the_last_moment_at_which_it_was_given(
    tmp_path: Path, authority: Authority, settings: tuple[str, ...], error: timedelta
) -> None:
    """Add the greatest error of the clock to the stated time, and a minute when none is stated."""
    before = datetime.now(UTC).replace(microsecond=0)
    stamp = authority.stamp(DIGEST, *settings)
    after = datetime.now(UTC)
    found = latest(tmp_path, stamp, authority.roots)
    assert found is not None
    assert before + error <= found <= after + error


def test_a_stamp_that_does_not_hold_shows_nothing(tmp_path: Path, authority: Authority) -> None:
    """Refuse another digest, another root, a changed answer, a refusal and what is no stamp."""
    stamp = authority.stamp(DIGEST, ACCURACY)
    stranger = Authority(tmp_path / "stranger")
    changed = bytearray(stamp)
    changed[-1] ^= 1
    refusal = authority.stamp("0" * 128, ACCURACY, algorithm="sha512")
    assert latest(tmp_path, stamp, authority.roots) is not None
    assert latest(tmp_path, stamp, stranger.roots + authority.roots) is not None
    for wrong, roots, digest in (
        (stamp, authority.roots, OTHER),
        (stamp, stranger.roots, DIGEST),
        (bytes(changed), authority.roots, DIGEST),
        (refusal, authority.roots, "0" * 128),
        (b"Registered before the run.\n", authority.roots, DIGEST),
        (stamp, b"no certificate\n", DIGEST),
    ):
        assert latest(tmp_path, wrong, roots, digest) is None


def test_settings_of_the_caller_change_nothing(tmp_path: Path, authority: Authority) -> None:
    """Check in an environment of its own, whatever language, zone and settings the caller has."""
    found = latest(tmp_path, authority.stamp(DIGEST, ACCURACY), authority.roots)
    (tmp_path / "broken").write_text("openssl_conf = absent\n[absent\n")
    caller = {
        "OPENSSL_CONF": str(tmp_path / "broken"),
        "SSL_CERT_FILE": str(tmp_path / "broken"),
        "TZ": "Asia/Tokyo",
        "LC_ALL": "de_CH.UTF-8",
        "PATH": str(tmp_path),
        "PYTHONPATH": os.pathsep.join(sys.path),
    }
    program = (
        "import sys; from pathlib import Path; from probantia._time_stamp import latest_moment; "
        "print(latest_moment(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])))"
    )
    stamp, roots = str(tmp_path / "stamp"), str(tmp_path / "roots")
    command = [sys.executable, "-B", "-c", program, stamp, DIGEST, roots]
    said = subprocess.run(command, env=caller, capture_output=True, check=True, text=True)
    assert found is not None
    assert said.stdout == f"{found}\n"


def test_a_missing_program_is_no_broken_stamp(tmp_path: Path) -> None:
    """Raise the error of the system when nothing can check the stamp."""
    with pytest.raises(FileNotFoundError):
        latest_moment(tmp_path / "stamp", DIGEST, tmp_path / "roots", openssl="/absent/openssl")


def test_several_forecasts_share_one_stamp() -> None:
    """Stamp the digest of a forecast, and of several the digest of the list of their digests."""
    assert stamped_digest([DIGEST]) == DIGEST
    together = hashlib.sha256(f"{DIGEST}\n{OTHER}\n".encode()).hexdigest()
    assert stamped_digest([DIGEST, OTHER]) == together
