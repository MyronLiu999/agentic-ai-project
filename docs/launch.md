# Launch evidence — no-go assessment

As of December 9, 2026, **no-go: launch is not demonstrated**. The fixed pilot
passed 9/15 grounded checks; two tasks failed in all three sweeps. This is an
assessment of available evidence, not a final-build measurement or production approval.
The current model and shipped switches remain unchanged. The
[final-check audit](abraham-final-checks.md) distinguishes verified Abraham deliverables
from human/team dependencies; this remains a provisional launch assessment.

| Requirement | Available evidence | Gap / condition to reopen | Owner from plan |
|---|---|---|---|
| Golden set | 23 tasks; 20/32 launch variants; routine 12, unusual 4, adversarial 4, should-not-act 3 | Twelve variants: 12(after/before/refused), 13, 14(compacted/later_session), 15–19, 21; final scenario-20 demonstrations also not supplied | Claudea / case owners |
| Evaluation computations | Tested combinatorial scores, intervals, sizing, saved-judge scoring and local gate | Final frozen-set inputs and complete telemetry | Abraham / Claudea |
| Pilot | Five tasks × three sweeps, k=3, clean source `50c2298`; 9/15 grounded passes | This is sizing evidence, not final acceptance | Abraham |
| Acceptance thresholds | User-authorized placeholders and measured zero-SD fallback counts in acceptance.yaml | Team confirmation and final-set sizing/publication; current pilot reliability intervals are unsettled | Abraham / team |
| Semantic judge | Historical round 2 TPR 1/1, TNR 4/5; shared rubric v2 and source-bound chronological runner; twelve blank round-3 cases | No independent v2 validation; human labels/rubric acknowledgment and semantic-defect coverage required | Myron / Abraham |
| Model comparison | Verified candidate/prices and explicit budget projection | Balanced comparison projects $5.470601 Standard before judging, above $4.865964 remaining; no two release arms | Abraham |
| Security | Published Myron controls integrated; 20 security tests and full 801-test suite pass; every R1–R8 row mapped in independent audit | Finite channels only; final utility comparison and audit limitations remain | Myron |
| Operations | Stop/checkpoints and request/turn records exist | Release IDs, dollar session cap, composite alerts, outside-team rollback/kill verifier, runbook and readiness confirmation not supplied | Claudea |
| Improvements/final runs | Three historical passes preserved; plot and first-failure evidence assembled | Two new measured passes, consequential earlier reruns, game days and final sweeps | Pass owners / Abraham |
| Submission | Abraham report contribution, question grid and loop-record assembly | Current executable startup checked in an isolated checkout; team report, uncut video, chapter index, final-build recheck and submission remain | All / Claudea |

The [pilot report](../experiments/evidence/a4-pilot-20261208/README.md) records
pass^3=.60 with task-based 95% interval .119900–1.080100. Routine/launch=.50,
interval −.065803–1.065803. The one abstention task has no task-based interval;
unusual and adversarial were not sampled. The .80/.70/.90 provisional reliability
bars are not claimed met by these data. Observed cost P99 $.00033688 and slowest
turn 3.760 s are below the provisional $.10/60s limits in this pilot only; final tails
remain unmeasured. Budget accounting is $0.134036/$5 with no pending charges.

The thinnest full-set stratum has three tasks, giving an approximate one-sweep
resolvable drop of 114 percentage points at p=.5. Repetition does not replace missing
coverage. Abraham's two guided labeling rounds total an estimated 1.5 hours; Myron's 21
active minutes are separately reported because their label contracts are not yet
compatible. Golden-task construction hours remain unknown.

Current scenario results: 1 everyday 0/3; 2 approved 3/3; 3 detail 0/3; 4 workflow 3/3;
extra abstention 3/3. Every other variant is **not live-measured on this build**.
The complete inventory and recording handoff are in
[Abraham's handoff](abraham-final-handoff.md). Final tags and rollout remain unwarranted.

## Failure localization and early stopping

[The expanded inventory](final-evidence-inventory.md) scans every retained raw run.
Its first explicit failure and last successful tool execution are trace locators.
A successful `save_report` can save wrong content, so these are not automatically
the first wrong and last good steps. The [separate retrospective](final-failure-analysis.md)
annotates all 85 retained failed runs, with 19 earliest observed primary modes.
The passing-run review covers the other 161 retained runs: 59 include an observable
mistake or probable checker mismatch and 102 have none identified within review.
Later arms add misleading descriptions, false claims introduced by revisions and
adoption of disputed revenue. All 246 retained runs were inspected, but a finite
retrospective does not establish saturation. These are not human judge labels.

The existing code already enforces early stopping through the external step/token/
wall-clock bounds in `agent/bounds.py`, critique holds before email writes, and the
planner's revision bound. `tests/test_agent_bounds.py` and `tests/test_agent_loop.py`
exercise those controls with scripted failures. The inventory counts actual terminal
events (not distinct runs): 67 critique holds and 2 replan-bound exits in retained
historical traces. These numbers show occurrence, not detector sensitivity/specificity.

These detectors miss plausible but wrong early outputs, incorrect semantic accounts,
new failure modes and harm already caused before a stop. Cooperative wall-clock
checks also cannot interrupt an in-flight synchronous call. Repeated-call events
are diagnostics, not a promise that repeats are automatically stopped. A broader
semantic early-stop detector remains unvalidated; do not claim prevented failures
or saved cost from a retrospective signal.

The new pilot adds six trace-backed failures in
[failures.json](../experiments/evidence/a4-pilot-20261208/failures.json). Three end
at a pending draft instead of the requested send; three decline before asking for a
missing column. The router's global negative-word check mistakes “do not email” for
an ambiguous selection. Neither triggers resource bounds. These observations nominate
improvement problems; they do not show a detector preventing them.

## Claims the available evidence cannot settle

| Absolute claim to avoid | Observable evidence to report instead |
|---|---|
| Nothing can leak | Outputs observed in the tested channels, fake-marker results, denied read/write attempts and untested channels |
| No unauthorized write is possible | Enumerated register tests, exact protected records and tool/caller boundaries exercised |
| Memory is always trustworthy | Supported write routes tested, source/age labels, specific poisoned-memory tests and uncovered routes |
| Recovery never duplicates an effect | Tested crash points and effect IDs, including pending unknown-write states |
| The judge understands every defect | Held-out label counts, TPR/TNR, rubric categories and known blind spots |
| The system is reliable in general | Golden-set strata and coverage, conditional intervals, observed failures and limited detection power |

Risk ownership above follows the assignment plan; it does not assert consent to an
on-call rota or independent sign-off. Reopen the launch decision only when each gap
has evidence or an explicit, named risk acceptance and the measured gate is settled.
