# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — an authority for time stamps that the tests run themselves
"""A root, an authority that it certifies and the stamps that this authority gives, all made by openssl."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

ENVIRONMENT = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
SETTINGS = """[tsa]
default_tsa = one
[one]
serial = serial
crypto_device = builtin
signer_digest = sha256
default_policy = 1.2.3.4.1
digests = sha256
ess_cert_id_chain = no
ess_cert_id_alg = sha256
"""


class Authority:
    """One authority in a folder of its own."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir()
        (folder / "serial").write_text("01\n")
        (folder / "use").write_text("extendedKeyUsage=critical,timeStamping\n")
        key = ("-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes")
        root = ("-keyout", "root.key", "-out", "root.pem", "-subj", "/CN=Root", "-days", "30")
        self._openssl("req", "-x509", *key, *root)
        self._openssl("req", *key, "-keyout", "key", "-out", "asked", "-subj", "/CN=Stamps")
        signed = ("-CA", "root.pem", "-CAkey", "root.key", "-CAcreateserial", "-extfile", "use")
        self._openssl("x509", "-req", "-in", "asked", *signed, "-days", "30", "-out", "signer.pem")

    def _openssl(self, *words: str) -> None:
        subprocess.run(
            ["openssl", *words],
            cwd=self.folder,
            env={**ENVIRONMENT, "HOME": os.fspath(self.folder)},
            capture_output=True,
            check=True,
            timeout=300,
        )

    @property
    def roots(self) -> bytes:
        """The certificates that lead to a stamp of this authority."""
        return (self.folder / "root.pem").read_bytes()

    def stamp(self, digest: str, *settings: str, algorithm: str = "sha256") -> bytes:
        """Return the answer of the authority to a question about a digest."""
        (self.folder / "settings").write_text(SETTINGS + "".join(f"{one}\n" for one in settings))
        question = ("-digest", digest, f"-{algorithm}", "-cert", "-out", "question")
        self._openssl("ts", "-query", *question)
        signed = ("-signer", "signer.pem", "-inkey", "key", "-out", "answer")
        self._openssl("ts", "-reply", "-config", "settings", "-queryfile", "question", *signed)
        return (self.folder / "answer").read_bytes()
