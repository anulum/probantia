<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — proposal tutorial
-->

# Propose a change of a model

This page takes ten minutes. It takes the receipt of admitted evidence, drafts a change of a model that rests on it, sees one claim refused, stores the proposal and records the answer of the owner. The checks run every example on this page and compare its output.

## Have a receipt

A gate of Probantia Admission has admitted the comparison of a simulator with its data. Its receipt says how far a claim may go: it may speak about the simulator, and it may call the evidence a comparison during development.

```pycon
>>> import json
>>> import tempfile
>>> from pathlib import Path
>>> from probantia_admission.payload import AdmissionReceipt, Ceiling
>>> from probantia_admission.record import ArtifactIdentity, Node, record_sha256, store_record
>>> folder = tempfile.TemporaryDirectory()
>>> place = Path(folder.name)
>>> gate = ArtifactIdentity("example-gate", "1.0.0", "a" * 40, "role-gate")
>>> receipt = Node(gate, AdmissionReceipt(
...     submission_sha256="1" * 64,
...     decided_utc="2026-12-28T09:00:00Z",
...     admission_status="admitted",
...     pending_reason=None,
...     ground=None,
...     affected_sha256s=None,
...     ceiling=Ceiling("simulator", "development_comparison"),
...     verified_digests=(),
...     attested_digests=(),
...     outward_verifiable=False,
...     trust_policy_sha256="2" * 64,
... ))
>>> _ = store_record(receipt, place / "receipt.json")

```

## Write a draft

The draft expects one effect. It says what was estimated, which coordinate was held at which value and which one stayed unknown.

```pycon
>>> identity = {
...     "producer_distribution": "example-seeker",
...     "producer_version": "1.0.0",
...     "producer_commit_sha": "b" * 40,
...     "author_role_id": "role-seeker",
...     "schema_id": "probantia_admission.record_identity.v1",
... }
>>> effect = {
...     "quantity": "damping rate",
...     "statement": "It rises by 3 to 5 percent.",
...     "claimed_reference": "simulator",
...     "claimed_strength": "prospective_confirmed",
...     "receipt_sha256s": [record_sha256(receipt)],
...     "estimand": {
...         "target": "shear coefficient",
...         "unit": "1/s",
...         "nuisance_coordinates": ["density"],
...         "fixed_coordinates": [{"name": "field", "value": "2 T"}],
...     },
... }
>>> draft = {
...     "schema_id": "probantia.model_update.v1",
...     "record": "draft",
...     "artifact_identity": identity,
...     "anchor_reference": None,
...     "model": "edge transport",
...     "model_version": "2.1",
...     "validity_window_change": "None.",
...     "effects": [effect],
... }

```

A small function runs the command as a shell would and returns the exit code and the report.

```pycon
>>> import io
>>> from probantia.command import main
>>> def run(*arguments):
...     stream = io.StringIO()
...     code = main(["proposal", *map(str, arguments)], output=stream)
...     return code, json.loads(stream.getvalue())

```

## See a claim refused

The draft calls the evidence confirmed. The receipt allows a comparison during development only, so the command refuses and names the quantity.

```pycon
>>> _ = (place / "draft.json").write_text(json.dumps(draft))
>>> code, report = run("check", place / "draft.json", place / "receipt.json")
>>> code, report["status"], [(one["code"], one["quantity"]) for one in report["faults"]]
(5, 'refused', [('strength_exceeded', 'damping rate')])

```

Lower the claim to what the receipt allows, and it is carried. The report shows the text that the proposal will have.

```pycon
>>> effect["claimed_strength"] = "development_comparison"
>>> _ = (place / "draft.json").write_text(json.dumps(draft))
>>> code, report = run("check", place / "draft.json", place / "receipt.json")
>>> code, report["status"]
(0, 'carried')
>>> print("\n".join(report["expected_effect"].splitlines()[:3]))
"damping rate": "It rises by 3 to 5 percent."
  estimated: "shear coefficient" in "1/s"; fixed: "field" at "2 T"; unknown: "density"
  claimed: development_comparison, simulator

```

## Store the proposal

The proposal and its edge to the receipt become two files, each named by the SHA-256 of its record. The same command finds them when it runs again.

```pycon
>>> records = place / "records"
>>> records.mkdir()
>>> code, report = run("write", place / "draft.json", records, place / "receipt.json")
>>> code, report["status"], len(list(records.iterdir()))
(0, 'stored', 2)
>>> proposal = report["node"]["sha256"]
>>> code, report = run("write", place / "draft.json", records, place / "receipt.json")
>>> code, report["node"]["written"]
(0, False)

```

## Record the answer

The owner of the model answers. The role that proposed cannot do it.

```pycon
>>> answer = {
...     "schema_id": "probantia.model_update.v1",
...     "record": "answer",
...     "artifact_identity": identity,
...     "anchor_reference": None,
...     "proposal_sha256": proposal,
...     "decision": "rejected",
...     "owner_role_id": "role-seeker",
... }
>>> asked = records / f"{proposal}.json"
>>> _ = (place / "answer.json").write_text(json.dumps(answer))
>>> code, report = run("answer", place / "answer.json", records, asked)
>>> code, report["code"]
(5, 'own_proposal')

```

The owner rejects the proposal, and nobody can accept it afterwards. The earlier decision is handed over with the proposal.

```pycon
>>> answer |= {"owner_role_id": "role-owner"}
>>> answer["artifact_identity"] = identity | {"author_role_id": "role-owner"}
>>> _ = (place / "answer.json").write_text(json.dumps(answer))
>>> code, report = run("answer", place / "answer.json", records, asked)
>>> code, report["status"]
(0, 'stored')
>>> decided = records / f"{report['node']['sha256']}.json"
>>> _ = (place / "answer.json").write_text(json.dumps(answer | {"decision": "accepted"}))
>>> code, report = run("answer", place / "answer.json", records, asked, decided)
>>> code, report["code"]
(5, 'answered_already')
>>> folder.cleanup()

```

The [proposal reference](../api/proposal.md) lists every refusal and says what the command cannot decide.
