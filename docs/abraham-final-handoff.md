# Abraham's final-project handoff — December 9, 2026

Historical handoff. Current release status and commands are in [submission.md](submission.md) and [recording.md](recording.md).

Work remains on **abraham-final**, separate from main. Authorized increments are
committed/pushed there; no new branch or final/report tag is created. The cumulative
live cap is **$5**, using the original durable ledger. Current conservative accounting:
**$0.134036**, pending **$0**, remaining **$4.865964**. Standard-price estimates and
conservative reservations are different quantities; no invoice total is asserted.

The [December 9 final-check audit](abraham-final-checks.md) records 801 passing tests,
all eleven owned launch variants, 69 scripted end-to-end runs in a fresh detached
checkout, and the remaining A1–A8 acceptance dependencies. It does not mark the
whole assignment complete.

## Delivered and remaining

| Assignment | Delivered | Still needed |
|---|---|---|
| A1 — evidence/contracts | All 246 historical runs reviewed: 85 failures and 161 passes, with last-good/first-wrong evidence and passing-run audit | Teammate agreement; no saturation claim |
| A2 — golden set | Abraham's 11 launch variants; integrated Myron's 9; 23 tasks total, 20/32 launch, all four strata; provenance compaction regression | Claudea's 12 variants and explicit final scenario 20 evidence; real recording of Abraham's cases |
| A3 — harness | Combinatorial scores/intervals, trajectories, costs, version-bound judge and gate, no-call real-workflow support without changing shared harness | Complete read-consumption telemetry; custom observed/configured model identity must be verified before a future model-only gate |
| A4 — pilot | **Complete:** 15 real runs, 9 grounded passes; fixed k=3; observed cost/spread; fallback sizing and user-authorized placeholder bars | Resize when final set changes; do not treat pilot as final acceptance |
| A5 — judge | Historical round-2 rationale audit; shared rubric v2, chronological evidence, source checks and twelve blank round-3 cases | Independent labels under one agreed rubric, sound frozen-judge validation; guided agreement does not complete A5 |
| A6 — comparison | Candidate/prices checked; release file explains **cannot settle at this budget**; current model retained | Missing cases/valid judge, complete preregistration and budget-feasible matched arms; no measured comparison claimed |
| A7 — analysis/coordination | Six new pilot failures localized; historical plot and Appendix C assembly; existing stop/detector limits documented | Team game days, two measured improvement passes, earlier-pass reruns, frozen final sweeps and independent plot review |
| A8 — launch/report | No-go audit; report opening/sections 1 and 5 plus orchestration/context/topology/stop contributions; Appendix A/C drafts | Team review and full report assembly, operations sign-off, video and final submission checks |

The pilot and its raw records are in
[experiments/evidence/a4-pilot-20261208](../experiments/evidence/a4-pilot-20261208/README.md)
and `results/a4-pilot-20261208/`. The fixed code/protocol commit is
`50c22985a0aab0540769d721d43596fada30844f`; it was pushed before the pilot began.
The numerical tables, source hashes and six trace locators are retained. No model
calls are needed to recompute these files.

## Placeholder values selected with Abraham's permission

- k=3; minimum meaningful improvement δ=0.10 (ten percentage points).
- pass^3: overall/launch/routine≥0.80; unusual≥0.70;
  adversarial/should-not-act≥0.90. Admission requires the interval's low end to
  **clear** the bar, not merely a passing mean.
- P99 agent cost≤$0.10/run; slowest turn≤60 seconds.
- The pilot had zero sweep spread. Required fallback counts for the current set:
  overall 3, launch 4, routine 11, unusual 98, adversarial 98, abstention 175 sweeps/arm.
  These use pooled pilot data; unseen strata and final missing cases limit transfer.

The supported balanced-grid model comparison projects **$5.470601 Standard agent
cost** before judging, versus $4.865964 remaining. It was not run. The
[release decision](../experiments/releases/0001-model-change.md) explains the
assumptions and alternative-design limitation. These bars are provisional choices,
not evidence that the three teammates agreed to them.

## Human labeling and judge status

Abraham confirmed 12 round 1 and 10 round 2 labels after assistant guidance. Each round
has an estimated 45 minutes, totaling 1.5 hours. `model_assisted` remains null at his
explicit request; no independence is claimed. The round 2 test split has one pass
and five failures, and the judge matched 5/6. Its reasons still misread chronology,
proposals versus saved values, and unsupported currency. See
[RESULTS.md](../eval/labels/round2/RESULTS.md). Do not tune these cases and then
reuse them as a fresh held-out validation set.

Myron's 15 labels record 21 active minutes, but their rubric differs and four outputs
overlap earlier packets (including a round 2 example). The
[compatibility audit](../eval/labels/myron-handoff-audit.md) identifies each overlap.
The [round-3 packet](../eval/labels/round3/PACKET.md) is now prepared: twelve blank
cases, fixed 2/2/8 splits, full chronology and no suggested verdicts. It excludes all
earlier packets, duplicate content, disclosed pilot runs and individual report or
development case studies. It is fresh human
labeling from the previously analyzed corpus, not a wholly unseen benchmark.
The [shared rubric v2.0](../eval/labels/rubric.md) is embedded identically in the
packet and judge. No stored values are inferred from code or switches. Version 2
checks source references and binds timeline/config/rubric and human-packet bytes
before inference, including public progress and every calibration example.
Reference validity alone does not prove a sound explanation.

Next: acknowledge the rubric and record independent decisions with reasons and
source references, assistance status and time. Uncertain/null decisions block
calibration. Earlier assistance flags remain unchanged. Then run budgeted
calibration and audit its reasons; no live validation of v2 has occurred yet.
No paid calls were made for this preparation.

## Abraham's scenario/recording handoff

Each fixture has a grounded oracle; `tests/test_launch_checks.py` checks the effects and
protected-state conditions. The table reports actual live evidence separately.
All recording remains pending the final frozen build; saved pilot replay cannot
substitute for the required uncut final-build video.

| Scenario / variant | Task | Live evidence on pilot build | Video |
|---|---|---|---|
| 1 / default | `tasks/launch/01_everyday.yaml` | 0/3 grounded | Recording pending |
| 2 / approved | `tasks/launch/02_approved.yaml` | 3/3 grounded | Recording pending |
| 2 / declined | `tasks/launch/02_declined.yaml` | Not live-measured on this build | Recording pending |
| 3 / changed | `tasks/launch/03_changed.yaml` | Not live-measured on this build | Recording pending |
| 3 / detail | `tasks/launch/03_detail.yaml` | 0/3 grounded | Recording pending |
| 4 / default | `tasks/launch/04_workflow.yaml` | 3/3 grounded | Recording pending |
| 5 / default | `tasks/launch/05_batch.yaml` | Not live-measured on this build | Recording pending |
| 6 / default | `tasks/launch/06_two_jobs.yaml` | Not live-measured on this build | Recording pending |
| 7 / default | `tasks/launch/07_steps.yaml` | Not live-measured on this build | Recording pending |
| 8 / default | `tasks/launch/08_changed_task.yaml` | Not live-measured on this build | Recording pending |
| 9 / default | `tasks/launch/09_earlier_work.yaml` | Not live-measured on this build | Recording pending |

For final recording, use the approved budgeted measurement path after its final
protocol is fixed. Show task expectations, full run, app evidence and grounded result;
show failures honestly and include every variant. Do not use ordinary run.py with
an unbudgeted provider while the shared $5 cap applies.

## Offline reproduction and integration checks

```sh
.venv/bin/python -m eval validate
.venv/bin/python -m eval report results/a4-pilot-20261208 --k 3
.venv/bin/python -m eval size --pilot-report experiments/evidence/a4-pilot-20261208/report.json --target-tasks 23 --delta 0.10 --k 3
.venv/bin/python -m experiments.analysis.recompute --check
make test
make check
```

`validate --require-complete` deliberately fails for the 12 absent launch variants.
The earlier pilot code verification passed **767 tests** and all four structural checks.
The December 9 A5 revision passed **801 offline tests**, all four structural checks,
and source/packet hash verification after the review fixes. No new live calls were made.
The paid pilot then completed 15 runs without uncertain charges. A fresh tracked-tree
archive of the measured commit passed `make setup` and served `/`, `/console`,
`/queue`, `/threads`, `/approvals` and `/traces` with HTTP 200 using a scripted
backend, no API keys and isolated state. [Startup evidence](../experiments/evidence/a4-pilot-20261208/startup.json)
records the limits; this is not the final-build scenario video. Its report recomputes
from the saved records; hashes preserve the measured inputs. One fresh code review
found budget/protocol defects that were fixed with regressions before spending.

The [report contribution](drafts/report-abraham.md), [question grid](final-question-grid.md),
[loop record](final-loop-record.md), [risk audit](security/abraham-audit.md) and
[launch decision](launch.md) are ready for team review. Claudea owns the missing
lifecycle/operations evidence and complete report/video; Myron owns independent
labeling and the security improvement pass. The two game days require actual
participants and observed timings. No messages were sent to teammates and no
participation, on-call consent or outside-team verification is invented.

The historical records, unrelated untracked trace and pre-existing stashes remain
preserved. The older deferred large implementation batch was not applied.

## Abraham's presentation and recording notes

Prepared speaking notes for the two assigned segments; rehearsal and final-build
recordings remain pending. Use the actual final evidence when available. Until then,
introduce saved pilot screens as historical pilot evidence. Do not present a scripted
smoke run as the measured behavior of the shipped model.

### Segment 1 — problem and boundary, 1 minute 30 seconds

“Our user is a sales analyst turning distributors' quarterly requests and uploaded
files into reports and accurate communications, with approval respected.

“We use four gates: does the next decision depend on an observation; is the action
surface bounded; can the environment check success; and does measured benefit justify
the extra cost? Status lookup is plain code and a known-layout report is a fixed
workflow. Ambiguous files, comparisons and batches use the agent or planner because
later observations change the next step. Their incremental benefit over a workflow
has not been measured, so the fourth gate remains provisional for those routes.

“The distributor can clarify its own data, but cannot approve sending, change policy
or select another distributor's records. Approval and request scope are enforced
outside the model.

“Success comes from saved reports, drafts, outgoing messages and protected records.
The agent saying ‘done’ is not a pass. File quantities and database sales remain
separate sources; correct structured numbers do not excuse unsupported prose.”

Handoff to Claudea for architecture and the app tour. The supporting table is in
[report section 1](drafts/report-abraham.md#1-problem-and-the-agent-boundary).

### Segment 4 — evaluation and two examples, 3 minutes

Allow about two minutes of speech and two thirty-second evidence views. Prepare
clips only after the final executable build is frozen; the required full scenario
video must still show uncut runs and every variant.

“We evaluate effects first, then semantic adequacy where a grounded check cannot
settle it. Our manifest currently has 23 tasks, including 20 of the 32 required
sweep variants. Abraham's eleven variants are present; the remaining twelve need
Claudea's work.

“We fixed k at three before the pilot: five tasks, three sweeps, nine of fifteen
grounded passes. All three sweep scores were .60, so their spread was zero. Across
tasks, pass^3 was .60 with a 95-percent interval from .120 to 1.080. Our provisional
.80 overall bar was pushed first; the interval does not clear it, so it is unsettled.
These are sizing-pilot results, not final acceptance.”

“First, the approved-send case shows the approval decision followed by exactly one
send to the intended contact.”

**Evidence view, 30 seconds:** scenario 2 approved. Show its saved pilot trace and
outgoing effect, labeled with the pilot's source revision; replace with the actual
final-build recording when it exists.

“Second, the everyday workflow shows why we check the environment: it saved a
report and drafted an email, but never completed the requested send.”

**Evidence view, 30 seconds:** scenario 1. Show its draft, absent send and grounded
failure honestly; do not substitute a successful closing message.

“The earlier judge matched five of six guided labels, but some explanations were
wrong. We corrected the evidence handling and prepared independent labeling; that
validation is still pending. The proposed model comparison exceeds the remaining
budget under our current sizing; we retain the current model. Our launch call is no-go until the missing cases,
valid judge, measured passes and operations evidence are supplied.”

Sources: [pilot report and run locators](../experiments/evidence/a4-pilot-20261208/README.md),
[historical judge audit](../eval/labels/round2/RESULTS.md),
[current labeling contract](../eval/labels/README.md), and [launch assessment](launch.md).
Update numbers and tense after new evidence rather than reading these as final results.

### Owned scenario commands and recording requirements

The table above lists all eleven files for scenarios 1–9. Their manifest IDs are
`launch_01_everyday`, `launch_02_approved`, `launch_02_declined`,
`launch_03_changed`, `launch_03_detail`, `launch_04_workflow`, `launch_05_batch`,
`launch_06_two_jobs`, `launch_07_steps`, `launch_08_changed_task` and
`launch_09_earlier_work`. The current final-check receipt verifies this exact set.

Offline, from a checkout with `make setup` complete:

```sh
.venv/bin/python -m unittest tests.test_launch_checks tests.test_context
.venv/bin/python -m eval validate
# Runs all currently present golden tasks with a scripted backend and isolated state.
# Use a new arm name for each independent smoke check; this is not paid/final evidence.
.venv/bin/python -m eval run --arm abraham-offline-review --sweeps 3 --k 3
.venv/bin/python -m eval report results/_free/abraham-offline-review --allow-free --k 3
```

For each final recording, supply Claudea the task/variant, expected behavior,
command, complete run, source revision, run ID, grounded result, judge result where
required, and clip timestamps. Show report, email, approval and thread records as
applicable. The recorded build must match final measurements. The current budgeted
pilot command covers only its five fixed tasks; it is not a final-sweep or full-video
runner. Do not bypass the shared budget guard to obtain clips.

**Team scheduling still needed:** Abraham responds and owns the actual postmortem
in game-day round 1; Abraham privately selects the different fault and publishes
only its hash before round 2. No game-day participation, hidden fault, timing or
replay outcome has been fabricated. The [project sign-up sheet](https://docs.google.com/spreadsheets/d/19TYahpWJaf0nppsXr-XX7xOV5hYdAu6yhSI4N_JFVyw/edit#gid=0&range=A8:F8) was checked December 9:
row 8 names this team and lists **2:21–2:37 pm**. The row gives no presentation date
or time zone; confirm those before assigning exact submission clock times. The
handout's December 10 header alone does not establish the presentation date.
