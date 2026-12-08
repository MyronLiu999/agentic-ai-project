# Launch evidence — draft assessment

As of December 8, 2026, **launch is not demonstrated**. This is a draft coverage
audit of available evidence, not a final measured launch decision. No model change
or operational rollout is authorized by this document.

| Requirement | Available evidence | Gap / condition for a final decision | Owner from plan |
|---|---|---|---|
| Grounded golden set | 14 tasks; 11 required launch variants, two failure-derived cases and one hand-written abstention case | 21 launch variants and integration of remaining team cases | All |
| Strata/use cases | Routine: 12; unusual: 1; should-not-act: 1; adversarial: 0 | Adversarial cases and remaining team use-case coverage | Abraham / case owners |
| Evaluation computations | Tested combinatorial scoring, intervals, sizing, saved-judge scoring and local gate | Real measurements on frozen inputs | Abraham |
| Acceptance thresholds | Draft file explicitly leaves bars, spread, counts and limits null | Real pilot and team decisions, published before measurements | Abraham |
| Semantic judge | Draft rubric and output/version-bound importer | Myron's human labels; pinned judge; valid held-out calibration and actual saved verdicts | Myron / Abraham |
| Model comparison | Offline recomputation/gate commands; draft release record | Candidate selection, verified pricing and two sized arms | Abraham |
| Security | Historical controls/tests remain available | Final 28–32 register tests, extra finding, closed paths and risk-register audit | Myron |
| Operations | Existing bounds, checkpoints and run records | Release IDs, cap/alerts, independent rollback/kill drill and confirmed readiness table | Claudea |
| Improvements/final runs | Historical records inventoried | Two new measured passes, relevant earlier-pass reruns and final build sweeps | Pass owners / Abraham |
| Submission | Team plan and evidence links | Final report, complete uncut scenario video, chapter index, clean-checkout proof, actual deadlines | All / Claudea |

No threshold is claimed met here. Null values are missing decisions, not favorable
thresholds. Scripted results are plumbing tests and do not estimate model accuracy,
real spread, paid cost, or production latency. One abstention case cannot establish
general restraint; the empty adversarial stratum establishes no performance evidence.

For context only, the handout's approximate one-sweep detectable drop at p=0.5 is
2.80 × √(0.5/m): about 57 percentage points for 12 routine tasks and greater than
100 points for each one-task unusual/abstention stratum. More repetitions do not replace missing kinds
of task. Human annotation hours remain unknown.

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
