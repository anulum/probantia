<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2027 Miroslav Šotek. All rights reserved.
© Code 2020–2027 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — tutorial
-->

# Close a cycle

This page takes about twenty minutes. A small study goes from the hypothesis to the decision about its report. Whatever needs a person is written by hand: the study, the two reviews, the words of the owner and the verdict of the domain. The rest is taken by the launcher and by seven small programs, and one of them calls the gates of Probantia Admission. The people are invented; the files, the run, the replay and the receipt are real. The checks run every example on this page and compare its output.

## The question

A ball falls from a tower. The formula says when it lands, and a program that goes forward in steps of a millisecond should agree. That is a claim about the program and not about a ball, and the receipt will say so.

```pycon
>>> import hashlib
>>> import io
>>> import json
>>> import math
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
>>> tools, protocol, desk = here / "tools", here / "protocol", here / "desk"
>>> for folder in (tools, protocol, desk):
...     folder.mkdir()

```

The simulation keeps to whole micrometres, so it gives the same bytes wherever it runs.

```pycon
>>> simulation = tools / "fall"
>>> _ = simulation.write_text(f'''#!{sys.executable}
... with open("times.csv", "w") as table:
...     print("height_m,time_ms", file=table)
...     for height in (5, 20, 45):
...         left, speed, time = height * 10**6, 0, 0
...         while left > 0:
...             speed += 9807
...             left -= speed // 1000
...             time += 1
...         print(height, time, sep=",", file=table)
... ''')
>>> simulation.chmod(0o755)
>>> frame = {
...     "claim": "The simulated times differ from the formula by at most three milliseconds.",
...     "heights_m": [5, 20, 45],
...     "tolerance_ms": 3,
... }
>>> _ = (protocol / "frame.json").write_text(json.dumps(frame))

```

## The programs

Besides the start and the end of the run, seven acts of this cycle belong to a program or an agent. Each function takes one of them. It reads the cycle, writes its files into the folder that it was given, and names them. The package has [such programs for any study](../api/cycle-programs.md); here they are written by hand, to show what they do.

```pycon
>>> source = '''
... import hashlib
... import json
... import subprocess
... from pathlib import Path
... from types import SimpleNamespace
...
... from probantia_admission.receipts import admit
... from probantia_admission.record import ArtifactIdentity, project_record, store_record
...
...
... def answer(folder, outcome, kind, content, terms=None):
...     (folder / kind).write_text(json.dumps(content, indent=1))
...     return SimpleNamespace(outcome=outcome, records=[(kind, kind)], terms=terms)
...
...
... def cited(cycle, history, act, kind):
...     events = [one for one in json.loads(history) if one["act"] == act]
...     [sha256] = [one["sha256"] for one in events[-1]["records"] if one["kind"] == kind]
...     return cycle / "records" / sha256
...
...
... def produced(cycle):
...     [table] = (cycle / "runs").glob("*/output/files/times.csv")
...     return table.read_bytes()
...
...
... def digest(data):
...     return hashlib.sha256(data).hexdigest()
...
...
... def open_outcomes(act, history, *, cycle, folder):
...     return answer(folder, "opened", "opening_record", {"times.csv": digest(produced(cycle))})
...
...
... def check_custody(act, history, *, cycle, folder):
...     opened = json.loads(cited(cycle, history, "open_outcomes", "opening_record").read_text())
...     image = cited(cycle, history, "finish_run", "final_image_witness").read_text()
...     same = opened["times.csv"] == digest(produced(cycle)) and opened["times.csv"] in image
...     return answer(folder, "recorded", "custody_check", {"output_as_in_the_witness": same})
...
...
... def replay_run(act, history, *, cycle, folder):
...     before = cited(cycle, history, "start_run", "pre_execution_witness").read_text()
...     subprocess.run(json.loads(before)["plan"]["command"], cwd=folder, check=True)
...     return SimpleNamespace(
...         outcome="recorded", records=[("replay_output", "times.csv")], terms=None
...     )
...
...
... def compare_replay(act, history, *, cycle, folder):
...     same = cited(cycle, history, "replay_run", "replay_output").read_bytes() == produced(cycle)
...     outcome = "reproduced" if same else "not_reproduced"
...     return answer(folder, outcome, "replay_record", {"same_bytes": same})
... '''

```

The next one asks the ten gates whether the verdict of the domain may be used as evidence. It lays the files side by side, states how the study was run, and keeps the receipt. The study has no custody envelope, its only clock is that of the recorder, and the submission says both.

```pycon
>>> source += '''
...
... USE = {
...     "derivative_scope": "none",
...     "permitted_use": "evaluation",
...     "audience": "internal",
...     "purpose": "check of a simulation",
... }
... GATE = ArtifactIdentity("fall-study", "1.0", "0" * 40, "role-gate")
...
...
... def decide_admission(act, history, *, cycle, folder):
...     events = json.loads(history)
...     freeze = next(one for one in events if one["act"] == "freeze_protocol")
...     files = {
...         "verdict": cited(cycle, history, "give_verdict", "domain_verdict"),
...         "word": cited(cycle, history, "freeze_protocol", "freeze_record"),
...         "witness": cited(cycle, history, "finish_run", "final_image_witness"),
...         "scorer": cycle / "records" / freeze["terms"]["software_sha256s"][0],
...     }
...     for name, path in files.items():
...         (folder / name).write_bytes(path.read_bytes())
...     sha256 = {name: digest(path.read_bytes()) for name, path in files.items()}
...
...     def record(kind, name, payload):
...         identity = {
...             "schema_id": "probantia_admission.record_identity.v1",
...             "producer_distribution": "fall-study",
...             "producer_version": "1.0",
...             "producer_commit_sha": "0" * 40,
...             "author_role_id": "role-domain",
...         }
...         said = {"artifact_identity": identity, "node_kind": kind, "payload": payload}
...         store_record(project_record(json.dumps(said).encode()).record, folder / name)
...         return name
...
...     def listed(name, role):
...         return {
...             "name": name,
...             "role": role,
...             "sha256": sha256[name],
...             "file": name,
...             "attestation": None,
...             "attempt_id": "fall-1" if role == "evidence" else None,
...             "carries_target_data": False,
...             "signed_statement": "none",
...         }
...
...     found = json.loads((folder / "verdict").read_text())
...     heights = len(found["differences_ms"])
...     grant = {"artifact_sha256": sha256["verdict"], "approving_reference": sha256["word"], **USE}
...     evaluation = {
...         "scorer_sha256": sha256["scorer"],
...         "metric": "greatest difference in milliseconds",
...         "result_sha256": sha256["verdict"],
...         "evaluator_role_id": "role-domain",
...     }
...     submission = {
...         "schema_id": "probantia_admission.submission.v1",
...         "attempt_id": "fall-1",
...         "artifacts": [
...             listed("verdict", "evidence"),
...             listed("witness", "counts"),
...             listed("word", "approval"),
...             listed("scorer", "scorer"),
...         ],
...         "subject": record("evaluation_ref", "evaluation.json", evaluation),
...         "grants": [record("rights_grant", "grant.json", grant)],
...         "dispositions": [],
...         "repairs": None,
...         "envelope": {"state": "no_envelope", "sha256": None, "older_anchor": None},
...         "requested_use": USE,
...         "cohort": {
...             "record_sha256": sha256["witness"],
...             "enrolled": heights,
...             "observed": heights,
...             "missing_acquisition": 0,
...             "candidate_abstained": 0,
...             "excluded_by_protocol": 0,
...             "scored_zero": 0,
...             "paired": heights,
...             "without_reason": 0,
...         },
...         "submitted_as": "original",
...         "scorer_sha256": sha256["scorer"],
...         "frozen_scorer_sha256": sha256["scorer"],
...         "replay": None,
...         "procedure": {
...             "reference": "simulator",
...             "openings": {
...                 "sealed_until_after_registration": heights,
...                 "opened_before_registration": 0,
...                 "missing": 0,
...             },
...             "anchor_tier": "author_clock",
...             "chronology_order": "resolved",
...             "evaluator": "distinct_vendor",
...             "custodian": "distinct_seat_same_vendor",
...         },
...     }
...     (folder / "submission.json").write_text(json.dumps(submission))
...     (folder / "receipts").mkdir()
...     at = events[-1]["recorded_utc"]
...     stored = admit(
...         folder / "submission.json", at, folder / "word", folder / "receipts", GATE
...     )
...     [receipt] = (folder / "receipts").glob("*.receipt.json")
...     payload = json.loads(receipt.read_text())["payload"]
...     if payload["admission_status"] != "admitted":
...         return answer(folder, "refused", "admission_receipt", payload)
...     owner = {"role": "domain_owner", "party": freeze["terms"]["domain_owner"]}
...     terms = {"ceiling": payload["ceiling"], "rights_authority": owner}
...     return SimpleNamespace(
...         outcome="admitted",
...         records=[("admission_receipt", str(receipt.relative_to(folder)))],
...         terms=terms,
...     )
... '''

```

The last two write the report and hold it against the receipt.

```pycon
>>> source += '''
...
... def assemble_report(act, history, *, cycle, folder):
...     admitted = [one for one in json.loads(history) if one["act"] == "decide_admission"][-1]
...     receipt = admitted["records"][0]["sha256"]
...     found = json.loads(cited(cycle, history, "give_verdict", "domain_verdict").read_text())
...     ceiling = admitted["terms"]["ceiling"]
...     said = {"receipt": receipt, "ceiling": ceiling, **found}
...     return answer(folder, "recorded", "report", said, {"ceiling": ceiling})
...
...
... def decide_report(act, history, *, cycle, folder):
...     report = json.loads(cited(cycle, history, "assemble_report", "report").read_text())
...     receipt = json.loads((cycle / "records" / report["receipt"]).read_text())["payload"]
...     same = report["ceiling"] == receipt["ceiling"]
...     outcome = "admissible" if same else "strength_overreach"
...     return answer(folder, outcome, "report_decision", {"ceiling_of_the_receipt": same})
... '''

```

## Install them

In practice the programs come in an archive, and the installer lays the files and notes the digest of the archive. Here both are written by hand, so that nothing has to be built. The package also brings the harness that starts the simulation.

```pycon
>>> source += '''
...
... def start(frame, frame_sha256, command, *, folder, seconds, output_bytes, environment, release):
...     ended = subprocess.run(command, cwd=folder, env=environment, capture_output=True)
...     return SimpleNamespace(
...         ending="exited", code=ended.returncode, stdout=ended.stdout, stderr=ended.stderr
...     )
... '''
>>> import base64
>>> acts = [
...     "open_outcomes", "check_custody", "replay_run", "compare_replay",
...     "decide_admission", "assemble_report", "decide_report",
... ]
>>> release = hashlib.sha256(source.encode()).hexdigest()
>>> origin = {"url": "file:///fall_study.whl", "archive_info": {"hashes": {"sha256": release}}}
>>> offered = "".join(f"{act.replace('_', '-')} = fall_study:{act}\n" for act in acts)
>>> files = {
...     "fall_study.py": source,
...     "fall_study-1.0.dist-info/METADATA": "Metadata-Version: 2.4\nName: fall-study\nVersion: 1.0\n",
...     "fall_study-1.0.dist-info/direct_url.json": json.dumps(origin),
...     "fall_study-1.0.dist-info/entry_points.txt":
...         f"[probantia.acts]\n{offered}[probantia.harnesses]\nfall = fall_study:start\n",
... }
>>> site = here / "site"
>>> (site / "fall_study-1.0.dist-info").mkdir(parents=True)
>>> listed = ""
>>> for name, text in files.items():
...     _ = (site / name).write_text(text)
...     short = base64.urlsafe_b64encode(hashlib.sha256(text.encode()).digest()).rstrip(b"=")
...     listed += f"{name},sha256={short.decode()},{len(text.encode())}\n"
>>> _ = (site / "fall_study-1.0.dist-info/RECORD").write_text(listed)
>>> paths_before = os.environ.get("PYTHONPATH")
>>> sys.path.insert(0, str(site))
>>> os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, sys.path))

```

## From the question to the word of the owner

Everything up to the start of the run is a decision or a promise, so somebody hands it over. `say` writes the event beside the files that it names and records it.

```pycon
>>> cycle("open", here / "cycle", "fall-1")
(0, {'cycle': 'fall-1', 'status': 'opened'})
>>> people = {
...     "author": ("ada", "vendor-a"), "domain_owner": ("mechanics-desk", "vendor-b"),
...     "second_vendor_reviewer": ("second-reader", "vendor-c"), "owner": ("owner", None),
...     "manager": ("lead", "vendor-a"), "agent": ("helper", "vendor-a"),
...     "executor": ("runner", "vendor-a"), "custodian": ("keeper", "vendor-b"),
...     "evaluator": ("mechanics-desk", "vendor-b"),
... }
>>> party = {role: {"name": name, "vendor": vendor} for role, (name, vendor) in people.items()}
>>> def say(act, outcome, role, authority, framed=True, word=None, terms=None, **records):
...     for kind, content in records.items():
...         _ = (desk / kind).write_text(content)
...     event = {
...         "schema_id": "probantia.stage_transition.v1",
...         "act": act,
...         "outcome": outcome,
...         "actor": {"party": party[role], "role": role, "authority": authority},
...         "frame_sha256": {"$file": "frame"} if framed else None,
...         "records": [{"kind": kind, "sha256": {"$file": kind}} for kind in records],
...         "repairs": [],
...         "word": word,
...         "terms": terms,
...     }
...     _ = (desk / "event.json").write_text(json.dumps(event))
...     code, report = cycle("record", here / "cycle", desk / "event.json")
...     return report["status"] if code == 0 else report
>>> say("propose_hypothesis", "recorded", "agent", "agent", False, hypothesis=frame["claim"])
'recorded'
>>> frozen = (protocol / "frame.json").read_text()
>>> say("draft_frame", "recorded", "author", "agent", frame=frozen)
'recorded'
>>> say("domain_review", "clear", "domain_owner", "named_peer", frame_verdict="The formula fits.")
'recorded'
>>> say(
...     "second_vendor_review", "clear", "second_vendor_reviewer", "named_peer",
...     frame_verdict="Three milliseconds are more than the step.",
... )
'recorded'

```

The owner freezes the frame. The freeze names the software that scores, the parties, and the program for each of the four acts that a program decides. Here it is one release for all four. For three of them it cites a challenge in which this release noticed planted defects; the digest of that score is invented. For the admission it cites none.

```pycon
>>> score = '''
... import csv
... import json
... import sys
...
... forecast = json.load(open(sys.argv[1]))
... rows = list(csv.DictReader(open(sys.argv[2])))
... print(json.dumps({"differences_ms": [
...     abs(int(row["time_ms"]) - forecast[row["height_m"]]) for row in rows
... ]}))
... '''
>>> _ = (desk / "score.py").write_text(score)
>>> shown = {
...     "score_sha256": hashlib.sha256(b"the score of the challenge").hexdigest(),
...     "subject_sha256": release,
...     "outcome": "held",
...     "separate_runner": True,
... }
>>> vouched = {"check_custody": shown, "compare_replay": shown, "decide_report": shown}
>>> freeze = {
...     "software_sha256s": [{"$file": "score.py"}],
...     **{role: party[role] for role in (
...         "author", "domain_owner", "executor", "custodian", "evaluator"
...     )},
...     "windows": [{"step": 8, "hours": 1}],
...     "programs": [
...         {"act": act, "distribution_sha256": release, "challenge": vouched.get(act)}
...         for act in ("check_custody", "compare_replay", "decide_admission", "decide_report")
...     ],
... }
>>> def word(act, text):
...     _ = (desk / "word").write_text(text)
...     return {
...         "act": act, "subject_sha256": {"$file": "frame"}, "record_sha256": {"$file": "word"}
...     }
>>> say(
...     "freeze_protocol", "given", "owner", "owner", terms=freeze,
...     word=word("freeze_protocol", "I freeze this frame."),
...     freeze_record="Frozen as reviewed. The verdict may be used for this evaluation.",
... )
'recorded'

```

Then come the forecast, the request to the domain and the grant of the computer.

```pycon
>>> forecast = {str(m): round(1000 * math.sqrt(2 * m / 9.807)) for m in frame["heights_m"]}
>>> say(
...     "register_forecasts", "recorded", "author", "agent",
...     forecast=json.dumps(forecast), registration_anchor="Registered before the run.",
... )
'recorded'
>>> say(
...     "request_execution", "recorded", "agent", "agent", terms={"place": "own_compute"},
...     execution_request="Please let us run the simulation once.",
... )
'recorded'
>>> say(
...     "decide_request", "accepted", "domain_owner", "named_peer",
...     domain_decision="Accepted, once.",
... )
'recorded'
>>> say("request_compute", "recorded", "manager", "agent", compute_request="One second.")
'recorded'
>>> say(
...     "grant_compute", "given", "owner", "owner",
...     word=word("grant_compute", "One second is granted."),
... )
'recorded'

```

## Let the cycle go on by itself

The order says how the simulation is started, and the roster who acts from here on.

```pycon
>>> _ = (here / "order.json").write_text(json.dumps({
...     "schema_id": "probantia.run_order.v1",
...     "attempt_id": "fall-1",
...     "command": [str(simulation)],
...     "environment": [{"name": "PATH", "value": "/usr/bin:/bin"}],
...     "bounds": {"seconds": 600, "output_bytes": 4096},
...     "expected_files": ["times.csv"],
...     "need": {"processors": 1, "memory_bytes": 16777216, "free_bytes": 0, "root_filesystem": True},
...     "harness": "fall",
...     "host": "host-a",
...     "reads": [
...         {"name": "protocol", "path": str(protocol)}, {"name": "tools", "path": str(tools)}
...     ],
...     "frame": {"folder": "protocol", "path": "frame.json"},
...     "release": None,
... }))
>>> gate = {"name": "gate-keeper", "vendor": None}
>>> acting = {
...     "open_outcomes": party["custodian"], "check_custody": party["custodian"],
...     "replay_run": party["agent"], "assemble_report": party["agent"],
... }
>>> _ = (here / "roster.json").write_text(json.dumps({
...     "schema_id": "probantia.cycle_roster.v1",
...     "programs": [
...         {
...             "act": act, "program": act.replace("_", "-"),
...             "party": acting.get(act, gate), "seconds": 600,
...         }
...         for act in acts
...     ],
...     "run": {"order": str(here / "order.json"), "executor": party["executor"]},
...     "messenger": None,
... }))
>>> def go_on():
...     code, report = cycle("advance", here / "cycle", here / "roster.json")
...     for one in report["taken"]:
...         print(one["sequence"], one["act"], one["outcome"], one["effect"])
...     waits = [(one["act"], one["authority"]) for one in report["waits_for"]]
...     return code, report["stopped"], waits
>>> go_on()
11 start_run recorded taken
12 finish_run complete taken
13 open_outcomes opened taken
(0, None, [('give_verdict', 'named_peer')])

```

The simulation has run, and its table is open. Only the domain can say what it means. It scores the forecast with the frozen program, and the verdict is its own.

```pycon
>>> import subprocess
>>> [table] = (here / "cycle" / "runs").glob("*/output/files/times.csv")
>>> print(table.read_text(), end="")
height_m,time_ms
5,1010
20,2020
45,3029
>>> verdict = subprocess.run(
...     [sys.executable, desk / "score.py", desk / "forecast", table],
...     check=True, capture_output=True, text=True,
... ).stdout
>>> print(verdict, end="")
{"differences_ms": [0, 0, 0]}
>>> say("give_verdict", "recorded", "domain_owner", "named_peer", domain_verdict=verdict)
'recorded'
>>> go_on()
15 check_custody recorded taken
16 replay_run recorded taken
17 compare_replay reproduced taken
18 decide_admission admitted taken
(0, None, [('confirm_admission', 'named_peer')])

```

The first three answers counted at once, because a challenge vouches for them. For the admission none does, so a person of another vendor confirms the receipt before a report may rest on it. The receipt says how much the study can carry:

```pycon
>>> def newest(act, kind):
...     history = [json.loads(one.read_text()) for one in sorted(
...         (here / "cycle" / "events").iterdir())]
...     [event] = [one for one in history if one["act"] == act]
...     [sha256] = [one["sha256"] for one in event["records"] if one["kind"] == kind]
...     return json.loads((here / "cycle" / "records" / sha256).read_text())
>>> receipt = newest("decide_admission", "admission_receipt")["payload"]
>>> receipt["admission_status"], receipt["ceiling"]
('admitted', {'reference': 'simulator', 'strength': 'internal_development'})
>>> say(
...     "confirm_admission", "confirmed", "second_vendor_reviewer", "named_peer",
...     confirmation="The gates were asked about these files.",
... )
'recorded'
>>> go_on()
20 assemble_report recorded taken
21 decide_report admissible taken
(0, None, [])
>>> report = newest("assemble_report", "report")
>>> report["differences_ms"], report["ceiling"]["strength"]
([0, 0, 0], 'internal_development')

```

The gates admitted the study with the weakest ceiling but one, `internal_development`, for a comparison inside a project. Nobody but the recorder can say when the forecast was registered. A [time stamp](../api/cycle-programs.md#when-the-forecasts-were-registered) of an authority that the author cannot rewrite would allow a stronger claim about the same numbers.

The cycle now waits for nobody. A change of a model can be proposed and the release decided, but no window runs for either.

```pycon
>>> code, report = cycle("state", here / "cycle", "2999-01-01T00:00:00Z")
>>> code, report["state"]["completed_steps"]
(0, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14])
>>> sorted({one["act"] for one in report["state"]["next_acts"] if one["step"] > 14})
['decide_release', 'propose_model_update']
>>> sys.path.remove(str(site))
>>> if paths_before is None:
...     del os.environ["PYTHONPATH"]
... else:
...     os.environ["PYTHONPATH"] = paths_before
>>> place.cleanup()

```

## What this cycle does not show

- **The people are invented.** One person can write all these events, because nothing is signed yet. The folder shows what was recorded and not who did it.
- **The challenge is invented too.** A real one plants defects in files like these and counts what the program notices.
- **The programs are short.** `check_custody` compares one file with one witness, and `compare_replay` asks for the same bytes. A study with more needs more.
- **It proves nothing about a falling ball.** The receipt says `simulator`, and the report cannot say more.

The [folder tutorial](keep-a-cycle.md) shows the same commands one by one, the [reference of the unattended steps](../api/unattended-steps.md) every way in which the loop can stop, and [the steps](../cycle-steps.md) who may do what.
