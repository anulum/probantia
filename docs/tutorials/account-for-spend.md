<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — spend tutorial
-->

# Account for what the attempts used

This page takes a quarter of an hour. It reads the use of two attempts from real sources, puts them into a ledger, checks the ledger with the command and shows what the check finds. The checks run every example on this page and compare its output.

## Count from a file

Another program has written one line for each answer of an agent. The first attempt had two answers, and the second attempt failed after one. The third line belongs to the second attempt and lacks its count.

```pycon
>>> import json
>>> import tempfile
>>> from pathlib import Path
>>> folder = tempfile.TemporaryDirectory()
>>> usage = Path(folder.name, "usage.jsonl")
>>> lines = [
...     {"at": "2026-12-27T09:01:00Z", "run": "run-1", "use": {"out": 900}, "text": "First answer."},
...     {"at": "2026-12-27T09:02:00Z", "run": "run-1", "use": {"out": 350}, "text": "Second answer."},
...     {"at": "2026-12-27T09:03:00Z", "run": "run-2", "use": {}, "text": "Broken off."},
... ]
>>> with usage.open("w", encoding="utf-8") as stream:
...     for line in lines:
...         print(json.dumps(line), file=stream)

```

The collector is told where the members are. It returns the sum of the first attempt, and none of the text.

```pycon
>>> from probantia.spend_entry import Interval
>>> from probantia.spend_sources import Scope, SourceShape, sum_usage_counts
>>> shape = SourceShape(time=("at",), time_form="iso_text", attempt=("run",))
>>> hour = Interval("2026-12-27T09:00:00Z", "2026-12-27T10:00:00Z")
>>> def tokens(run):
...     scope = Scope(run, hour, "agent-records")
...     return sum_usage_counts(usage, shape, scope, {"output_tokens": ("use", "out")})
>>> [(item.component, str(item.quantity), item.unit) for item in tokens("run-1").measured]
[('output_tokens', '1250', 'token')]

```

The record of the second attempt has no count, so there is a gap and no zero.

```pycon
>>> tokens("run-2").measured
()
>>> [(item.component, item.reason) for item in tokens("run-2").missing]
[('output_tokens', 'not_recorded')]

```

## Measure a child process

The meter waits for a child process and returns what the kernel counted. It says as well what it cannot measure.

```pycon
>>> import subprocess
>>> import sys
>>> from probantia.spend_meter import finish_child, host_moment
>>> started = host_moment()
>>> process = subprocess.Popen([sys.executable, "-c", "sum(range(10**6))"])
>>> child = finish_child(process, started, "host-a")
>>> child.exit_code
0
>>> [item.unit for item in child.reading.measured if item.component == "processor_time"]
['second']
>>> [item.component for item in child.reading.missing if item.reason == "no_meter"]
['accelerator_time', 'energy']

```

The rest of this page needs numbers that are the same on every machine. It therefore goes on with tokens and money.

## Write the entries

Each attempt gets one entry, the failed one as well. An invoice states 1.20 euros for the first attempt, and the invoice for the second one has not come yet.

```pycon
>>> from decimal import Decimal
>>> from probantia.spend_entry import Entry, Measurement, Missing
>>> request = "5f" * 32
>>> def cost(quantity):
...     return Measurement("cost", "invoice", Decimal(quantity), "EUR", "invoice_line", hour)
>>> first = Entry("run-1", "completed", request, (*tokens("run-1").measured, cost("1.20")), ())
>>> open_cost = Missing("cost", "invoice", "no_record")
>>> second = Entry("run-2", "failed", request, (), (*tokens("run-2").missing, open_cost))

```

## Put them into a ledger

The ledger names both attempts, the components with their units, and a budget of two euros.

```pycon
>>> from probantia.spend_ledger import Attempt, Component, Ledger, Limit
>>> from probantia.spend_record import ledger_bytes
>>> ledger = Ledger(
...     request_sha256=request,
...     components=(
...         Component("cost", "money", "EUR"),
...         Component("output_tokens", "count", "token"),
...     ),
...     roster=(Attempt("run-1", "completed"), Attempt("run-2", "failed")),
...     entries=(first, second),
...     budget=(Limit("cost", Decimal(2), "EUR"),),
... )
>>> path = Path(folder.name, "ledger.json")
>>> path.write_bytes(ledger_bytes(ledger)) > 0
True

```

## Check it

`main` takes the arguments of the command and returns its exit code. In a shell the same check is `probantia spend check ledger.json`.

```pycon
>>> import io
>>> from probantia.command import main
>>> def check():
...     stream = io.StringIO()
...     code = main(["spend", "check", str(path)], output=stream)
...     return code, json.loads(stream.getvalue())
>>> code, report = check()
>>> code, report["status"], report["findings"]
(0, 'consistent', [])
>>> report["account"]["totals"][0]
{'complete': False, 'component': 'cost', 'quantity': '1.2', 'unit': 'EUR'}
>>> report["account"]["budget"][0]["disposition"]
'undecided'
>>> [(item["attempt_id"], item["component"], item["reason"]) for item in report["missing"]]
[('run-2', 'cost', 'no_record'), ('run-2', 'output_tokens', 'not_recorded')]

```

Nothing disagrees, and still nobody can say whether the budget was kept: a part of the cost is missing, and the total says so.

## Close the gap

The second invoice comes to 0.70 euros. With it, the cost is complete and within the budget.

```pycon
>>> from dataclasses import replace
>>> second = Entry("run-2", "failed", request, (cost("0.70"),), tokens("run-2").missing)
>>> ledger = replace(ledger, entries=(first, second))
>>> path.write_bytes(ledger_bytes(ledger)) > 0
True
>>> code, report = check()
>>> report["account"]["totals"][0]
{'complete': True, 'component': 'cost', 'quantity': '1.9', 'unit': 'EUR'}
>>> report["account"]["budget"][0]["disposition"]
'within'

```

## See a difference

Somebody states an account in which the costs of the two attempts are exchanged. Its total is right, and it is refused all the same, at both places.

```pycon
>>> from probantia.spend import account
>>> from probantia.spend_ledger import Account, AttemptAmounts
>>> derived = account(ledger)
>>> one, two = derived.attempts
>>> exchanged = Account(
...     attempts=(
...         AttemptAmounts(one.attempt, (two.amounts[0], one.amounts[1])),
...         AttemptAmounts(two.attempt, (one.amounts[0], two.amounts[1])),
...     ),
...     totals=derived.totals,
...     budget=derived.budget,
... )
>>> path.write_bytes(ledger_bytes(replace(ledger, statement=exchanged))) > 0
True
>>> code, report = check()
>>> code, report["status"]
(5, 'different')
>>> for finding in report["findings"]:
...     print(finding["attempt_id"], finding["component"], finding["code"])
run-1 cost stated_quantity_differs
run-2 cost stated_quantity_differs
>>> folder.cleanup()

```

The [spend reference](../api/spend.md) lists every finding and every reason, and the [collectors reference](../api/spend-collectors.md) says what each collector leaves out.
