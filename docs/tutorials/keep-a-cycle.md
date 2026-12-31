<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — tutorial
-->

# Keep a cycle in a folder

This page takes about ten minutes. It opens a folder for a cycle, records an event that a person hands over, lets an installed program take the next step, and shows how a changed folder is found. The checks run every example on this page and compare its output.

## Open the folder

The folder keeps every event in a file of its own and never replaces one.

```pycon
>>> import io
>>> import json
>>> import os
>>> import sys
>>> import tempfile
>>> from pathlib import Path
>>> from probantia.command import main
>>> place = tempfile.TemporaryDirectory()
>>> here = Path(place.name)
>>> def cycle(*arguments):
...     output = io.StringIO()
...     code = main(["cycle", *map(str, arguments)], output=output)
...     return code, json.loads(output.getvalue())
>>> cycle("open", here / "cycle", "damping-1")
(0, {'cycle': 'damping-1', 'status': 'opened'})

```

## Record an event

An event says who did what, and cites its records by their digests. Where a digest belongs, `$file` can name a file beside the event; the recorder computes the digest and keeps the bytes. The name of the cycle, the number and the time are missing, because only the recorder states them.

```pycon
>>> _ = (here / "idea.md").write_text("The third mode is damped.\n")
>>> event = {
...     "schema_id": "probantia.stage_transition.v1",
...     "act": "propose_hypothesis",
...     "outcome": "recorded",
...     "actor": {
...         "party": {"name": "proposer", "vendor": None},
...         "role": "agent",
...         "authority": "agent",
...     },
...     "frame_sha256": None,
...     "records": [{"kind": "hypothesis", "sha256": {"$file": "idea.md"}}],
...     "repairs": [],
...     "word": None,
...     "terms": None,
... }
>>> _ = (here / "event.json").write_text(json.dumps(event))
>>> code, report = cycle("record", here / "cycle", here / "event.json")
>>> code, report["status"], report["event"]["sequence"], report["state"]["current_step"]
(0, 'recorded', 1, 2)

```

The table decides whether an event may follow. The same event a second time may not, and nothing is written:

```pycon
>>> code, report = cycle("record", here / "cycle", here / "event.json")
>>> code, report["refusal"]["reasons"]
(5, ['already_recorded', 'record_used_before'])
>>> sorted(one.name for one in (here / "cycle" / "events").iterdir())
['00000001.json']

```

## Install a program for the next step

The cycle now waits for a frame. An agent may draft it, so a program can. A package offers one in its metadata. In practice an installer lays these files; here they are written by hand, so that nothing has to be built.

```pycon
>>> site = here / "site"
>>> metadata = site / "drafts-1.0.dist-info"
>>> metadata.mkdir(parents=True)
>>> _ = (site / "drafts.py").write_text("""
... from types import SimpleNamespace
...
... def take(act, history, *, cycle, folder):
...     (folder / "frame.md").write_text("Drive the mode ten times.")
...     return SimpleNamespace(outcome="recorded", records=[("frame", "frame.md")], terms=None)
... """)
>>> _ = (metadata / "METADATA").write_text("Metadata-Version: 2.4\nName: drafts\nVersion: 1.0\n")
>>> _ = (metadata / "entry_points.txt").write_text("[probantia.acts]\nplain-draft = drafts:take\n")
>>> paths_before = os.environ.get("PYTHONPATH")
>>> sys.path.insert(0, str(site))
>>> os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, sys.path))

```

## Let the loop go on

The roster says which program takes which act, in whose name, and how long it may take. It names no order, because no run is started yet.

```pycon
>>> roster = {
...     "schema_id": "probantia.cycle_roster.v1",
...     "programs": [
...         {
...             "act": "draft_frame",
...             "program": "plain-draft",
...             "party": {"name": "drafter", "vendor": "vendor-a"},
...             "seconds": 60,
...         }
...     ],
...     "run": None,
...     "messenger": None,
... }
>>> _ = (here / "roster.json").write_text(json.dumps(roster))
>>> code, report = cycle("advance", here / "cycle", here / "roster.json")
>>> code, report["status"], [(one["act"], one["program"]) for one in report["taken"]]
(0, 'waiting', [('draft_frame', 'plain-draft')])

```

The loop has taken the one step that the roster covers. Now two named peers have to review the frame, and no roster can speak for them:

```pycon
>>> [(one["act"], one["authority"]) for one in report["waits_for"]]
[('domain_review', 'named_peer'), ('second_vendor_review', 'named_peer')]
>>> roster["programs"][0]["act"] = "domain_review"
>>> _ = (here / "roster.json").write_text(json.dumps(roster))
>>> code, report = cycle("advance", here / "cycle", here / "roster.json")
>>> code, report["code"], report["detail"]
(2, 'invalid_value', 'roster.programs[0].act is not a known word')

```

## See a changed folder

Whoever changes an event afterwards breaks its one form, its number or the order. Such a folder is no history any more, and nothing is added to it.

```pycon
>>> second = here / "cycle" / "events" / "00000002.json"
>>> _ = second.write_text(second.read_text().replace("drafter", "somebody", 1))
>>> code, report = cycle("state", here / "cycle", "2999-01-01T00:00:00Z")
>>> code, report["status"]
(0, 'legal')

```

This change kept the form, so the folder alone cannot show it. The digest of the history does: the state in each report has it, and it is another one now. Keep the last one that you have seen, away from the folder.

```pycon
>>> _ = second.write_text(json.dumps(json.loads(second.read_text()), indent=2))
>>> code, report = cycle("state", here / "cycle", "2999-01-01T00:00:00Z")
>>> code, report["code"], report["detail"]
(2, 'altered', 'events/00000002.json is not as it was written')
>>> sys.path.remove(str(site))
>>> if paths_before is None:
...     del os.environ["PYTHONPATH"]
... else:
...     os.environ["PYTHONPATH"] = paths_before
>>> place.cleanup()

```

The [cycle reference](../api/cycle.md) and the [reference of the unattended steps](../api/unattended-steps.md) list every code. [Start a run](start-a-run.md) shows the order of a run, which a roster can name as well, and [close a cycle](close-a-cycle.md) goes through a whole study.
