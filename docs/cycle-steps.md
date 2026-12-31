<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — the steps of a discovery cycle
-->

# The steps of a discovery cycle

A discovery cycle leads from a hypothesis to a published result in sixteen steps. This page says what happens in each step, who may do it, what has to stand on record before it and how it can fail. The package decides by the same table: `probantia.steps` holds these rows as data, and a test compares the two row by row.

A step has one or more **acts**, because in some steps one party asks and another one answers. Every act that was taken is one **event**. What an event leaves behind **stands on record** until another event ends it.

## Who can stand behind an act

| Authority | Who acts |
|---|---|
| `machine` | A program that decides without judgement. |
| `agent` | A person or program that works inside the frozen protocol and leaves evidence. |
| `named_peer` | A named party that gives its own written answer: the domain, a reviewer of another vendor, a facility. |
| `owner` | The owner, with a word for one act and one digest. |

The owner's word is asked for each act separately. It is never inferred, never given for two acts together and never carried over from an earlier one.

## The sixteen steps

A window is the time that a step may wait. A freeze can declare another window for the steps that say so, and it has to declare the one of the execution. A wait without a window has no end of its own.

| Step | What happens | Window | Complete when these stand | Failure states |
|---|---|---|---|---|
| 1 | Propose a hypothesis | none | `hypothesis` | — |
| 2 | Draft the frame | none | `frame` | — |
| 3 | Review the frame | 48 h | `domain_clearance`, `second_vendor_clearance` | `frame_review_overdue` |
| 4 | Freeze the protocol and fix the roles | none | `freeze` | — |
| 5 | Register the forecasts | 24 h, can be declared | `forecasts` | `registration_late` |
| 6 | Request the execution from the domain and receive its answer | 48 h, can be declared | `acceptance` | `request_declined`, `request_deferred`, `domain_disposition_overdue` |
| 7 | Request compute, when the cycle's own compute is used | none, can be declared | `compute_word` | — |
| 8 | Execute | must be declared | `run` | `run_failed`, `run_incomplete` |
| 9 | Open the outcomes for the first time | 72 h, can be declared | `opening` | `opening_overdue`, `opening_missing`, `opened_before_registration` |
| 10 | Receive the verdict of the domain | 72 h, can be declared | `verdict` | `verdict_overdue` |
| 11 | Check the custody and replay the run | 48 h, can be declared | `comparison` | `replay_not_reproduced`, `custody_not_confirmed`, `comparison_not_confirmed` |
| 12 | Admit or refuse | 0 h | `admission` | `admission_not_confirmed` |
| 13 | Withdraw or restore the record | none | — | `foreign_authority_ignored`, `restore_without_current_rights` |
| 14 | Render the report | 24 h, can be declared | `admissible_report` | `claim_overreach_refused`, `use_not_covered_by_rights`, `voided_by_upstream_retraction`, `report_overdue`, `report_not_confirmed` |
| 15 | Propose an update of a model | 168 h, can be declared | `model_decision` | `decision_overdue` |
| 16 | Publish anything outward | none, can be declared | `publication` | — |

## Who may take which act

One row is one way to take an act. Everything in the last column has to stand on record.

| Act | Step | Role | Authority | Needs |
|---|---|---|---|---|
| `propose_hypothesis` | 1 | `agent` | `agent` | — |
| `draft_frame` | 2 | `author` | `agent` | `hypothesis` |
| `domain_review` | 3 | `domain_owner` | `named_peer` | `frame` |
| `second_vendor_review` | 3 | `second_vendor_reviewer` | `named_peer` | `frame` |
| `freeze_protocol` | 4 | `owner` | `owner` | `domain_clearance`, `second_vendor_clearance` |
| `register_forecasts` | 5 | `author` | `agent` | `freeze` |
| `request_execution` | 6 | `agent` | `agent` | `freeze` |
| `decide_request` | 6 | `domain_owner` | `named_peer` | `request` |
| `request_compute` | 7 | `manager` | `agent` | `acceptance`, `own_compute` |
| `grant_compute` | 7 | `owner` | `owner` | `compute_request` |
| `approve_physical_part` | 8 | `owner` | `owner` | `acceptance`, `physical_facility` |
| `start_run` | 8 | `executor` | `agent` | `freeze`, `acceptance`, `own_compute`, `compute_word` |
| `start_run` | 8 | `domain_owner` | `named_peer` | `freeze`, `acceptance`, `domain_system` |
| `start_run` | 8 | `facility_owner` | `named_peer` | `freeze`, `acceptance`, `physical_facility`, `physical_word` |
| `finish_run` | 8 | `executor` | `agent` | `run_start`, `own_compute` |
| `finish_run` | 8 | `domain_owner` | `named_peer` | `run_start`, `domain_system` |
| `finish_run` | 8 | `facility_owner` | `named_peer` | `run_start`, `physical_facility` |
| `open_outcomes` | 9 | `custodian` | `agent` | `run` |
| `give_verdict` | 10 | `domain_owner` | `named_peer` | `opening` |
| `check_custody` | 11 | `custodian` | `agent` | `verdict` |
| `confirm_custody` | 11 | `confirmer` | `named_peer` | `unconfirmed_custody_check` |
| `replay_run` | 11 | `replayer` | `agent` | `custody_check` |
| `compare_replay` | 11 | `comparator` | `machine` | `replay` |
| `confirm_comparison` | 11 | `confirmer` | `named_peer` | `unconfirmed_comparison` |
| `decide_admission` | 12 | `admission_engine` | `machine` | `comparison` |
| `confirm_admission` | 12 | `second_vendor_reviewer` | `named_peer` | `unconfirmed_admission` |
| `withdraw_record` | 13 | `domain_owner` | `named_peer` | `rights_authority` |
| `withdraw_record` | 13 | `producer` | `named_peer` | `rights_authority` |
| `withdraw_record` | 13 | `custodian` | `named_peer` | `rights_authority` |
| `withdraw_record` | 13 | `owner` | `owner` | `rights_authority` |
| `restore_record` | 13 | `domain_owner` | `named_peer` | `withdrawal` |
| `restore_record` | 13 | `producer` | `named_peer` | `withdrawal` |
| `restore_record` | 13 | `custodian` | `named_peer` | `withdrawal` |
| `restore_record` | 13 | `owner` | `owner` | `withdrawal` |
| `keep_record` | 13 | `domain_owner` | `named_peer` | `doubt` |
| `keep_record` | 13 | `producer` | `named_peer` | `doubt` |
| `keep_record` | 13 | `custodian` | `named_peer` | `doubt` |
| `keep_record` | 13 | `owner` | `owner` | `doubt` |
| `assemble_report` | 14 | `agent` | `agent` | `admission` |
| `decide_report` | 14 | `report_gate` | `machine` | `report` |
| `confirm_report` | 14 | `second_vendor_reviewer` | `named_peer` | `unconfirmed_report` |
| `propose_model_update` | 15 | `agent` | `agent` | `admissible_report` |
| `decide_model_update` | 15 | `domain_owner` | `named_peer` | `model_update_proposal` |
| `decide_release` | 16 | `domain_owner` | `named_peer` | `admissible_report` |
| `publish` | 16 | `owner` | `owner` | `release` |
| `raise_blocker` | — | `cycle_runner` | `machine` | — |
| `hand_on_blocker` | — | `cycle_runner` | `machine` | — |
| `report_failed_challenge` | — | `cycle_runner` | `machine` | `freeze` |

The first event of an author, a domain owner or the owner fixes who holds that role. The freeze repeats the author and the domain owner, and it names the executor, the custodian and the evaluator. They change only through another freeze.

## When an act is possible

The frame of an event is `none` before there is one, `new` when the event brings it, `drafted` for the newest version, `frozen` for the frozen one, and `awaited` for the one of the act that a blocker is about.

| [Act](#who-may-take-which-act) | Not while these stand | Frame | Waited for | Overdue as | Window goes on | Own window | Owner's word names | Kept apart from | Provisional as |
|---|---|---|---|---|---|---|---|---|---|
| `propose_hypothesis` | `hypothesis` | `none` | yes | — | no | — | — | — | — |
| `draft_frame` | `opening` | `new` | until `frame` | — | no | — | — | — | — |
| `domain_review` | `domain_review`, `opening` | `drafted` | yes | `frame_review_overdue` | no | — | — | `author`, `second_vendor_reviewer` | — |
| `second_vendor_review` | `second_vendor_review`, `opening` | `drafted` | yes | `frame_review_overdue` | no | — | — | `author`, `domain_owner`; another vendor than `author` | — |
| `freeze_protocol` | `run_start`, `opening` | `drafted` | until `freeze` | — | no | — | the frame | — | — |
| `register_forecasts` | `forecasts`, `opening` | `frozen` | yes | `registration_late` | no | — | — | — | — |
| `request_execution` | `request` | `frozen` | yes | — | no | — | — | — | — |
| `decide_request` | `acceptance` | `frozen` | yes | `domain_disposition_overdue` | no | — | — | — | — |
| `request_compute` | `compute_request` | `frozen` | yes | — | no | — | — | — | — |
| `grant_compute` | `compute_word` | `frozen` | yes | — | no | — | the frame | — | — |
| `approve_physical_part` | `physical_word` | `frozen` | yes | — | no | — | the frame | — | — |
| `start_run` | `run_start`, `run` | `frozen` | yes | — | yes | — | — | — | — |
| `finish_run` | — | `frozen` | yes | — | no | — | — | — | — |
| `open_outcomes` | `opening` | `frozen` | yes | `opening_overdue` | no | — | — | — | — |
| `give_verdict` | `verdict` | `frozen` | yes | `verdict_overdue` | no | — | — | — | — |
| `check_custody` | `custody_check`, `unconfirmed_custody_check` | `frozen` | yes | — | yes | — | — | — | `unconfirmed_custody_check` |
| `confirm_custody` | — | `frozen` | yes | — | no | 48 h | — | `author`, `executor`, `custodian` | — |
| `replay_run` | `replay` | `frozen` | yes | — | yes | — | — | `author`, `domain_owner`, `executor`, `custodian`, `evaluator` | — |
| `compare_replay` | `comparison`, `unconfirmed_comparison` | `frozen` | yes | — | no | — | — | — | `unconfirmed_comparison` |
| `confirm_comparison` | — | `frozen` | yes | — | no | 48 h | — | `author`, `executor`, `replayer`, `comparator` | — |
| `decide_admission` | `admission`, `withdrawal`, `unconfirmed_custody_check`, `unconfirmed_comparison`, `unconfirmed_admission` | `frozen` | yes | — | no | — | — | — | `unconfirmed_admission` |
| `confirm_admission` | `unconfirmed_custody_check`, `unconfirmed_comparison` | `frozen` | yes | — | no | 48 h | — | `author`, `domain_owner`, `admission_engine`; another vendor than `author` | — |
| `withdraw_record` | `withdrawal` | `frozen` | no | — | no | — | the receipt | — | — |
| `restore_record` | — | `frozen` | no | — | no | — | the receipt | — | — |
| `keep_record` | — | `frozen` | yes | — | no | 48 h | the receipt | — | — |
| `assemble_report` | `report` | `frozen` | yes | `report_overdue` | yes | — | — | — | — |
| `decide_report` | `admissible_report`, `unconfirmed_report` | `frozen` | yes | `report_overdue` | no | — | — | — | `unconfirmed_report` |
| `confirm_report` | — | `frozen` | yes | — | no | 48 h | — | `author`, `domain_owner`, `report_gate`; another vendor than `author` | — |
| `propose_model_update` | `model_update_proposal`, `release` | `frozen` | no | — | no | — | — | — | — |
| `decide_model_update` | — | `frozen` | yes | `decision_overdue` | no | — | — | — | — |
| `decide_release` | `model_update_proposal`, `release` | `frozen` | no | — | no | — | — | — | — |
| `publish` | — | `frozen` | yes | — | no | — | the report | — | — |
| `raise_blocker` | — | `awaited` | no | — | no | — | — | — | — |
| `hand_on_blocker` | — | `awaited` | no | — | no | — | — | — | — |
| `report_failed_challenge` | — | `frozen` | no | — | no | — | — | — | — |

"Window goes on" means that the next act of the same step shares the window instead of getting its own. An act with an own window has that one, whatever its step has, and a freeze cannot declare another. "Provisional as" says what stands in place of the result of an act that a program decides, [until it is confirmed](#when-a-program-decides). The cycle waits for nobody after a refusal for good, although the act that repairs it stays possible. After a deferral it waits for the next request.

## How an act can end

An event cites exactly the kinds of records in the fourth column, one of each. Forecasts and spend entries can be several.

| [Act](#who-may-take-which-act) | Outcome | Also needs | Cites | Leaves | Ends | Counts as | Failure state | Repaired by | States |
|---|---|---|---|---|---|---|---|---|---|
| `propose_hypothesis` | `recorded` | — | `hypothesis` | `hypothesis` | — | taken | — | — | — |
| `draft_frame` | `recorded` | — | `frame` | `frame` | `domain_review`, `domain_clearance`, `second_vendor_review`, `second_vendor_clearance` | taken | — | — | — |
| `domain_review` | `clear` | — | `frame_verdict` | `domain_review`, `domain_clearance` | — | taken | — | — | — |
| `domain_review` | `changes_requested` | — | `frame_verdict` | `domain_review` | — | refused | — | `draft_frame` | — |
| `second_vendor_review` | `clear` | — | `frame_verdict` | `second_vendor_review`, `second_vendor_clearance` | — | taken | — | — | — |
| `second_vendor_review` | `changes_requested` | — | `frame_verdict` | `second_vendor_review` | — | refused | — | `draft_frame` | — |
| `freeze_protocol` | `given` | — | `freeze_record` | `freeze` | `forecasts`, `request`, `own_compute`, `domain_system`, `physical_facility`, `acceptance`, `compute_request`, `compute_word`, `physical_word`, `run` | taken | — | — | freeze |
| `freeze_protocol` | `refused` | — | — | — | — | refused | — | `freeze_protocol`, `draft_frame` | — |
| `register_forecasts` | `recorded` | — | `forecast`, `registration_anchor` | `forecasts` | — | taken | — | — | — |
| `request_execution` | `recorded` | — | `execution_request` | `request` | — | taken | — | — | execution |
| `decide_request` | `accepted` | — | `domain_decision` | `acceptance` | — | taken | — | — | — |
| `decide_request` | `declined` | — | `domain_decision` | — | `request`, `own_compute`, `domain_system`, `physical_facility` | failed | `request_declined` | `request_execution` | — |
| `decide_request` | `deferred` | — | `domain_decision` | — | `request`, `own_compute`, `domain_system`, `physical_facility` | failed, put off | `request_deferred` | `request_execution` | — |
| `request_compute` | `recorded` | — | `compute_request` | `compute_request` | — | taken | — | — | — |
| `grant_compute` | `given` | — | — | `compute_word` | — | taken | — | — | — |
| `grant_compute` | `refused` | — | — | — | `compute_request` | refused | — | `request_compute` | — |
| `approve_physical_part` | `given` | — | — | `physical_word` | — | taken | — | — | — |
| `approve_physical_part` | `refused` | — | — | — | — | refused | — | `approve_physical_part` | — |
| `start_run` | `recorded` | — | `pre_execution_witness` | `run_start` | — | taken | — | — | — |
| `finish_run` | `complete` | — | `final_image_witness`, `run_manifest`, `spend_entry` | `run` | `run_start` | taken | — | — | — |
| `finish_run` | `failed` | — | `run_manifest`, `spend_entry` | — | `run_start`, `request`, `own_compute`, `domain_system`, `physical_facility`, `acceptance`, `compute_request`, `compute_word`, `physical_word` | failed | `run_failed` | `request_execution` | — |
| `finish_run` | `incomplete` | — | `final_image_witness`, `run_manifest`, `spend_entry` | — | `run_start`, `request`, `own_compute`, `domain_system`, `physical_facility`, `acceptance`, `compute_request`, `compute_word`, `physical_word` | failed | `run_incomplete` | `request_execution` | — |
| `open_outcomes` | `opened` | — | `opening_record` | `opening` | — | taken | `opened_before_registration` without `forecasts` | — | — |
| `open_outcomes` | `missing` | — | `statement_of_absence` | `opening` | — | failed | `opening_missing` | — | — |
| `give_verdict` | `recorded` | — | `domain_verdict` | `verdict` | — | taken | — | — | — |
| `check_custody` | `recorded` | — | `custody_check` | `custody_check` | `comparison`, `reproduction`, `unconfirmed_comparison` | taken | — | — | — |
| `confirm_custody` | `confirmed` | — | `confirmation` | what `check_custody` decided | `unconfirmed_custody_check` | taken | — | — | — |
| `confirm_custody` | `refused` | — | `confirmation` | — | `unconfirmed_custody_check`, `replay`, `comparison`, `reproduction`, `unconfirmed_comparison`, `unconfirmed_admission` | failed | `custody_not_confirmed` | `check_custody` | — |
| `replay_run` | `recorded` | — | `replay_output` | `replay` | — | taken | — | — | — |
| `compare_replay` | `reproduced` | — | `replay_record` | `comparison`, `reproduction` | — | taken | — | — | — |
| `compare_replay` | `not_reproduced` | — | `replay_record` | `comparison` | — | failed | `replay_not_reproduced` | — | — |
| `confirm_comparison` | `confirmed` | — | `confirmation` | what `compare_replay` decided | `unconfirmed_comparison` | taken | — | — | — |
| `confirm_comparison` | `refused` | — | `confirmation` | — | `unconfirmed_comparison`, `unconfirmed_admission` | failed | `comparison_not_confirmed` | `compare_replay` | — |
| `decide_admission` | `admitted` | `reproduction` | `admission_receipt` | `admission`, `rights_authority` | — | taken | — | — | admission |
| `decide_admission` | `refused` | — | `admission_receipt` | — | `custody_check`, `replay` | refused | — | `decide_admission`, `check_custody` | — |
| `confirm_admission` | `confirmed` | — | `confirmation` | what `decide_admission` decided | `unconfirmed_admission` | taken | — | — | — |
| `confirm_admission` | `refused` | — | `confirmation` | — | `unconfirmed_admission` | failed | `admission_not_confirmed` | `decide_admission` | — |
| `withdraw_record` | `recorded` | — | `disposition` | `withdrawal` | `admission`, `doubt`, `report`, `admissible_report`, `unconfirmed_report`, `model_update_proposal`, `model_decision`, `release`, `publication` | taken | — | — | — |
| `restore_record` | `restored` | — | `disposition`, `usage_rights` | — | `withdrawal` | taken | — | — | — |
| `restore_record` | `rights_missing` | — | `disposition` | — | — | failed | `restore_without_current_rights` | `restore_record` | — |
| `keep_record` | `recorded` | — | `disposition` | — | `doubt` | taken | — | — | — |
| `assemble_report` | `recorded` | — | `report` | `report` | — | taken | — | — | report |
| `decide_report` | `admissible` | — | `report_decision` | `admissible_report` | — | taken | — | — | — |
| `decide_report` | `reference_overreach` | — | `report_decision` | — | `report` | failed | `claim_overreach_refused` | `assemble_report` | — |
| `decide_report` | `strength_overreach` | — | `report_decision` | — | `report` | failed | `claim_overreach_refused` | `assemble_report` | — |
| `decide_report` | `use_not_covered_by_rights` | — | `report_decision` | — | `report` | failed | `use_not_covered_by_rights` | `assemble_report` | — |
| `decide_report` | `voided_by_upstream_retraction` | — | `report_decision` | — | `report` | failed | `voided_by_upstream_retraction` | `assemble_report` | — |
| `confirm_report` | `confirmed` | — | `confirmation` | what `decide_report` decided | `unconfirmed_report` | taken | — | — | — |
| `confirm_report` | `refused` | — | `confirmation` | — | `unconfirmed_report` | failed | `report_not_confirmed` | `decide_report` | — |
| `propose_model_update` | `recorded` | — | `model_update_proposal` | `model_update_proposal` | `model_decision` | taken | — | — | — |
| `decide_model_update` | `accepted` | — | `model_decision` | `model_decision` | `model_update_proposal` | taken | — | — | — |
| `decide_model_update` | `rejected` | — | `model_decision` | `model_decision` | `model_update_proposal` | refused | — | — | — |
| `decide_release` | `released` | — | `release_decision` | `release` | — | taken | — | — | — |
| `decide_release` | `withheld` | — | `release_decision` | — | — | refused | — | `decide_release` | — |
| `publish` | `given` | — | `release_record` | `publication` | `release` | taken | — | — | — |
| `publish` | `refused` | — | — | — | `release` | refused | — | `decide_release` | — |
| `raise_blocker` | `recorded` | — | `blocker_record`, `delivery_receipt` | — | — | told | — | — | blocker |
| `hand_on_blocker` | `recorded` | — | `delivery_receipt` | — | — | told | — | — | blocker |
| `hand_on_blocker` | `deadlock` | — | `deadlock_record`, `delivery_receipt` | — | — | told | — | — | blocker |
| `report_failed_challenge` | `recorded` | — | `challenge_score` | — | — | told | — | — | challenge |

An act that repairs a refusal has to name every open refusal that it repairs. A refusal or failure that nobody repaired stays open.

## When a program decides

Four acts are decided by a program: the check of the custody, the comparison of the replay, the admission and the report gate. Everything after them rests on the answer, and a program that lets everything pass would walk through the whole cycle without a failure state. So what such a program decides counts at once only when it has shown that it notices defects.

**What vouches for a program.** The freeze names the program of each of the four acts by the digest of its distribution, and the score of a planted challenge where there is one. The score vouches for the program when all of this holds:

- the challenge `held`; one that `failed` or stayed `undecided` counts as none;
- it tested exactly this distribution;
- neither the planter nor the realiser of the defects ran the program.

[`probantia cycle answer`](api/planted-cycles.md) gives a program the cycles of such a challenge.

**Without that the answer is provisional.** In place of the result stands an `unconfirmed` fact, and a named peer reads the answer: `confirm_custody`, `confirm_comparison`, `confirm_admission` or `confirm_report`. Confirmed, it comes into force with everything that it states. Refused, it is gone, and the act is taken again. A refusal by the program itself needs no confirmation, because nothing rests on it.

**When a program misses planted defects during a cycle,** the cycle runner records `report_failed_challenge`. From then on nothing vouches for this program in this cycle. As long as nothing is admitted, what it decided becomes provisional again; what a peer had confirmed stays. After the admission no program takes anything back: a `doubt` stands on record, and the party that holds the rights either withdraws the record or keeps it with `keep_record`. When a withdrawn record is restored, what the program had decided is provisional too, and is confirmed before the next admission.

No event makes a program trusted. Only a freeze names one, and the freeze is the owner's word.

An event does not show which program took the act; the freeze says which one has to. Whoever keeps the history vouches for the rest.

## When a window passes

Silence is never a state. When the window of an awaited act has passed, the cycle runner raises a blocker: a message with a receipt, and a record. It goes to these stops, in this order and one at a time:

| Stop | When |
|---|---|
| `awaited_party` | First, for every act that is not the owner's. |
| `group_manager` | After the awaited party. |
| `recorder` | After the group manager. |
| `owner` | At once for an act of the owner. For an act of a named peer only after the recorder, with a record of a deadlock between groups. Never for an agent or a program. |

A blocker is open until its act is taken or no longer awaited. An act that comes after its window is still accepted, and the failure state stays on record.

## The eleven rules

1. An execution starts only with the freeze, the acceptance of the domain and, on the cycle's own compute, the owner's word for it, all on the same frame.
2. Outcomes are opened after the forecasts are registered. An earlier opening is recorded as `opened_before_registration`.
3. Only the admission states the ceiling of a claim. A report repeats it.
4. Every refusal, failure state, declined request and withdrawal is an event and is counted.
5. One word of the owner holds for one act and one digest.
6. A restored record goes back to the admission with current usage rights. Its ceiling is computed anew, and no report, decision or release comes back by itself.
7. No agent runs a domain's own system or has a part in a physical run.
8. The evaluator and the custodian change only by a new freeze.
9. What a program decided stands only when the freeze vouches for this program or when a named peer confirmed this very answer.
10. A challenge that failed, that decided nothing, that tested another program, or that the planter or the realiser ran, changes nothing.
11. No event of a running cycle makes a confirmation unnecessary that was necessary before.

## Why an event is refused

An event that breaks a rule is not part of the cycle. The answer names every reason that applies, in this order:

| Reason | What is wrong |
|---|---|
| `other_cycle` | The event names another cycle than the first one. |
| `out_of_order` | Its number is not its place in the history. |
| `time_runs_back` | It was recorded before the event that precedes it. |
| `wrong_role` | No row of the table lets this role take the act. |
| `wrong_authority` | The role acts with another authority than the one in the table. |
| `role_substituted` | Another party holds the role already. |
| `not_independent` | The party has a role from which this act is kept apart, or its vendor is not known to be another one. |
| `agent_outside_digital_run` | An agent runs a domain's system or takes part in a physical run. |
| `other_frame` | The event is about another version of the frame. |
| `record_missing` | Something that the act needs does not stand on record. |
| `already_recorded` | Something stands on record that rules the act out. |
| `wrong_records` | The cited kinds of records are not those of the outcome. |
| `record_used_before` | A cited record was cited before. |
| `owner_word_missing` | The act needs the owner's word. |
| `owner_word_for_another_act` | The word is for another act or another digest, or the act needs none. |
| `owner_word_used_before` | The word was used before. |
| `ceiling_above_bound` | The admission exceeds a development comparison although the author kept the outcomes, or although they were opened before the registration or not at all. |
| `ceiling_not_from_admission` | The report carries another ceiling than the admission. |
| `wrong_repair_link` | The event does not name exactly the open refusals that it repairs. |
| `window_still_open` | The window of the act that the blocker names has not passed, or nobody waits for the act. |
| `blocker_off_route` | The message does not go to the next stop of the route. |
| `program_not_relied_on` | Nothing vouches for the program that failed the challenge, so nothing can be taken from it. |

## What a cycle can no longer claim

| Bound | Reached when |
|---|---|
| `chronology_capped` | The window of the registration passed without the forecasts. A new freeze does not lift it. |
| `retrospective_only` | The outcomes were opened before the registration, or no opening took place. |
| `development_comparison_at_most` | The author is also the custodian. |

The second and the third bound are enforced: an admission of more than a development comparison is refused. The first is stated for the admission, which computes the ceiling and is another package's work.

## Where the rules leave a choice

The rules do not settle every case. Here the stricter reading holds:

- The steps after the freeze that do not need each other run side by side: a request can be made before the forecasts are registered.
- An opening before the registration is recorded and not refused, because the record has to carry the failure. Afterwards forecasts can no longer be registered.
- Only a complete run can be opened. A failed or incomplete run ends the request, its acceptance and the words that belong to it, so that the next run needs new ones.
- The domain gives its verdict before the replay, as the order of the steps says.
- A new version of the frame ends both reviews. A new freeze ends the forecasts and everything that was requested or run under the old one. Neither is possible after the first opening.
- The domain owner, the reviewer of the other vendor and the author are three parties. An unknown vendor does not count as another vendor.
- The replayer holds none of the five frozen roles.
- A freeze names a custodian in every case. When it is the author, the third bound holds.
- A new freeze declares its windows anew. What the freeze before it declared no longer holds.
- Whoever has acted as an agent in a cycle cannot act in a physical run of that cycle as the facility owner.
- A withdrawal by a party without the right to it is recorded and ignored. A role that can never hold that right is refused.
- A release waits for an open proposal of a model update, and a new proposal waits for the publication.
- A failed challenge of a program that nothing vouched for is refused, because it changes nothing.
- An answer that only puts off a model update is not in the table. The proposal then stays undecided, and its window goes on.
- The rules give no time between two stops of a blocker, so none is checked.

## What this does not do

The table says who has to act and in which order. The function that applies it starts nothing, writes to no registry, sends no message, checks no signature and opens no cited record: a digest is an opaque value, and whoever keeps the history vouches for it. The [launcher](api/run.md) starts a program when the events allow it, and writes none of them.

The [loop](api/unattended-steps.md) takes the steps of this table that need no person, and has a messenger tell whoever let a window pass. The package has [programs](api/cycle-programs.md) for the acts after a run. When the loop is finished, it will also send the request to the domain.
