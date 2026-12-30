# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — documents and records of a proposed model change
"""Synthetic receipts, dispositions, drafts and answers for the tests of the proposals."""

from __future__ import annotations

from typing import Any, Literal

from probantia_admission.payload import (
    AdmissionReceipt,
    Ceiling,
    Decision,
    Disposition,
    DispositionKind,
    ModelAnswer,
)
from probantia_admission.record import ArtifactIdentity, Node, record_sha256

from probantia.events import ClaimReference, Strength
from run_documents import digest

PROPOSER, OWNER, GATE = "role-seeker", "role-owner", "role-gate"


def identity(role: str) -> ArtifactIdentity:
    """Return a producer in a role."""
    return ArtifactIdentity("example-producer", "1.0.0", "a" * 40, role)


def receipt(
    name: str,
    strength: Strength = "development_comparison",
    reference: ClaimReference = "simulator",
) -> Node:
    """Return the receipt of admitted evidence."""
    return Node(
        identity(GATE),
        AdmissionReceipt(
            submission_sha256=digest(name),
            decided_utc="2026-12-28T09:00:00Z",
            admission_status="admitted",
            pending_reason=None,
            ground=None,
            affected_sha256s=None,
            ceiling=Ceiling(reference, strength),
            verified_digests=(),
            attested_digests=(),
            outward_verifiable=False,
            trust_policy_sha256=digest("policy"),
        ),
    )


def pending(name: str) -> Node:
    """Return the receipt of evidence that nobody has admitted yet."""
    return Node(
        identity(GATE),
        AdmissionReceipt(
            submission_sha256=digest(name),
            decided_utc="2026-12-28T09:00:00Z",
            admission_status="pending",
            pending_reason="awaiting_review",
            ground=None,
            affected_sha256s=None,
            ceiling=None,
            verified_digests=(),
            attested_digests=(),
            outward_verifiable=False,
            trust_policy_sha256=digest("policy"),
        ),
    )


def disposition(
    target: str, kind: DispositionKind, at: str = "2026-12-28T10:00:00Z", role: str = GATE
) -> Node:
    """Return a disposition of a record."""
    replacement = digest("replacement") if kind == "superseded" else None
    return Node(
        identity(role),
        Disposition(target, kind, "a_reason", at, digest(f"{kind} {at}"), replacement),
    )


def decision(proposal_sha256: str, said: ModelAnswer) -> Node:
    """Return an earlier decision about a proposal."""
    return Node(identity(OWNER), Decision(proposal_sha256, said, OWNER))


DAMPING, TRANSPORT = receipt("damping"), receipt("transport", "prospective_confirmed")

_IDENTITY: dict[str, Any] = {
    "producer_distribution": "example-producer",
    "producer_version": "1.0.0",
    "producer_commit_sha": "a" * 40,
    "author_role_id": PROPOSER,
    "schema_id": "probantia_admission.record_identity.v1",
}
DRAFT: dict[str, Any] = {
    "schema_id": "probantia.model_update.v1",
    "record": "draft",
    "artifact_identity": _IDENTITY,
    "anchor_reference": {"tier": "author_clock", "reference_sha256": digest("anchor")},
    "model": "edge transport",
    "model_version": "2.1",
    "validity_window_change": "The range of the field would grow from 2 T to 3 T.",
    "effects": [
        {
            "quantity": "damping rate",
            "statement": "It rises by 3 to 5 percent.",
            "claimed_reference": "simulator",
            "claimed_strength": "development_comparison",
            "receipt_sha256s": [record_sha256(DAMPING), record_sha256(TRANSPORT)],
            "estimand": {
                "target": "shear coefficient",
                "unit": "1/s",
                "nuisance_coordinates": ["wall reflection", "density"],
                "fixed_coordinates": [
                    {"name": "field", "value": "2 T"},
                    {"name": "charge", "value": "1"},
                ],
            },
        },
        {
            "quantity": "confinement time",
            "statement": "It stays within its error.",
            "claimed_reference": "simulator",
            "claimed_strength": "feasibility",
            "receipt_sha256s": [record_sha256(TRANSPORT)],
            "estimand": {
                "target": "confinement time",
                "unit": "ms",
                "nuisance_coordinates": [],
                "fixed_coordinates": [],
            },
        },
    ],
}
ANSWER: dict[str, Any] = {
    "schema_id": "probantia.model_update.v1",
    "record": "answer",
    "artifact_identity": {**_IDENTITY, "author_role_id": OWNER},
    "anchor_reference": None,
    "proposal_sha256": digest("proposal"),
    "decision": "accepted",
    "owner_role_id": OWNER,
}

type Kind = Literal["draft", "answer"]
DOCUMENTS: dict[Kind, dict[str, Any]] = {"draft": DRAFT, "answer": ANSWER}
