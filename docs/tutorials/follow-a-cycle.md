<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — cycle tutorial
-->

# Follow a cycle

This page takes about ten minutes. It follows an invented discovery cycle from its first event: what may come next, why an event is refused, how a refusal is repaired and what happens when nobody answers. The checks run every example on this page and compare its output.

The [steps of a cycle](../cycle-steps.md) are listed on a page of their own. This figure shows them at a glance:

![The sixteen steps of a discovery cycle, each with its window, its acts in the colour of the authority that may take them, and its failure states.](../assets/probantia_cycle_steps.svg)

## Begin

`cycle_state` takes the events of a cycle and the time for which you ask. Without any event the cycle waits for a hypothesis, which an agent may propose.

```pycon
>>> from probantia.cycle import cycle_state
>>> state = cycle_state([], "2026-03-02T08:00:00Z")
>>> [(act.step, act.act, act.authority) for act in state.next_acts]
[(1, 'propose_hypothesis', 'agent')]

```

In real use each event comes from the party that acted. Here `synthetic_event` makes them up: it takes the history, the act, its outcome and a time, and returns the event that would follow.

```pycon
>>> from datetime import UTC, datetime, timedelta
>>> from probantia.synthetic import synthetic_event
>>> start = datetime(2026, 3, 2, 8, tzinfo=UTC)
>>> history = []
>>> def take(hour, act, outcome):
...     event = synthetic_event(history, act, outcome, start + timedelta(hours=hour))
...     history.append(event)
>>> take(0, "propose_hypothesis", "recorded")
>>> take(1, "draft_frame", "recorded")
>>> state = cycle_state(history, "2026-03-02T10:00:00Z")
>>> state.current_step, state.completed_steps
(3, (1, 2))
>>> [(act.act, act.role, act.due) for act in state.next_acts if act.awaited]
[('domain_review', 'domain_owner', '2026-03-04T09:00:00Z'), ('second_vendor_review', 'second_vendor_reviewer', '2026-03-04T09:00:00Z')]

```

Two reviewers have to answer within 48 hours.

## See a refusal

The owner cannot freeze the protocol before the reviews. The function does not raise an exception. It returns the refusal with every reason and with what is missing.

```pycon
>>> early = synthetic_event(history, "freeze_protocol", "given", start + timedelta(hours=2))
>>> refusal = cycle_state([*history, early], "2026-03-02T10:00:00Z")
>>> refusal.sequence, refusal.reasons
(3, ('record_missing',))
>>> refusal.missing
('domain_clearance', 'second_vendor_clearance')

```

The refused event is not part of the cycle. The history still has two events.

## Repair what a reviewer refused

The domain asks for changes. That answer is an event like any other and stays on record. The state names the acts that can repair it.

```pycon
>>> take(3, "domain_review", "changes_requested")
>>> state = cycle_state(history, "2026-03-02T11:00:00Z")
>>> [(open.sequence, open.outcome, open.repaired_by) for open in state.refusals]
[(3, 'changes_requested', ('draft_frame',))]

```

A new version of the frame repairs it, and its event says so. Both reviews begin again.

```pycon
>>> take(5, "draft_frame", "recorded")
>>> history[-1].repairs
(3,)
>>> state = cycle_state(history, "2026-03-02T13:00:00Z")
>>> state.refusals, state.current_step
((), 3)
>>> state.meanings[2].outcome
'changes_requested'

```

## Let a window pass

The domain clears the new version, and the other reviewer is silent. After 48 hours the review is overdue.

```pycon
>>> take(6, "domain_review", "clear")
>>> state = cycle_state(history, "2026-03-05T08:00:00Z")
>>> state.overdue
('second_vendor_review',)
>>> [failure.state for failure in state.failures]
['frame_review_overdue']

```

Silence is never a state: somebody has to be told. The cycle runner raises a blocker, and the state says who comes next if that does not help.

```pycon
>>> take(72, "raise_blocker", "recorded")
>>> [blocker] = cycle_state(history, "2026-03-05T08:00:00Z").blockers
>>> blocker.act, blocker.reached, blocker.next_stop
('second_vendor_review', ('awaited_party',), 'group_manager')

```

The answer closes the blocker. The failure state stays on record.

```pycon
>>> take(73, "second_vendor_review", "clear")
>>> state = cycle_state(history, "2026-03-05T09:00:00Z")
>>> state.blockers, [failure.state for failure in state.failures]
((), ['frame_review_overdue'])
>>> [(act.act, act.authority) for act in state.next_acts if act.awaited]
[('freeze_protocol', 'owner')]

```

## Keep the history in a file

`write_events` gives the canonical bytes of a history, and `read_events` reads them back strictly. The digest of these bytes identifies the history.

```pycon
>>> from probantia.event_json import history_sha256, read_events, write_events
>>> data = write_events(history)
>>> read_events(data) == tuple(history)
True
>>> state.history_sha256 == history_sha256(history)
True

```

Written into a file, the same history can be asked from a shell. The command exits with 0 for a legal history, 5 for a refused event and 2 for a file without valid events:

```text
probantia cycle state events.json 2026-03-05T09:00:00Z
```

## Go through every state

The dry cycle goes through 13 invented cycles and reports whether every step, failure state, refusal and repair was reached.

```pycon
>>> from probantia.dry_cycle import dry_cycle
>>> result = dry_cycle()
>>> result.complete, result.missing, result.cycles
(True, (), 13)

```

## What the function does not know

Every digest on this page is invented, and the function did not notice. It checks who acts, with which authority, in which order and on which frame. It does not open a record, verify who wrote an event or start anything. Another part of the package [starts a run](start-a-run.md) when the events allow it. When the loop is finished, it will take the steps that need no person by itself, and other packages will check the records.

The [cycle reference](../api/cycle.md), the [event reference](../api/events.md) and the [dry cycle reference](../api/dry-cycle.md) list every value and code.
