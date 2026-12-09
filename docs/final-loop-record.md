# Appendix C — loop-record assembly

December 8, 2026. This appendix preserves measured history and identifies the missing
final-project passes. It does not count a model comparison, pilot, retrospective or
security unit test as a new improvement pass.

## Existing measured passes

Read each linked ledger entry for its original prediction, frozen switches, source
revision, per-task results and keep condition. Counts and tokens below are recomputed
from saved records by `experiments/analysis/final_accuracy_cost.py`.

| Pass | Original problem / intended change | Runs off → on | Grounded passes off → on | Tokens, both arms | Recorded cost, both arms | Original verdict / current setting |
|---|---|---:|---:|---:|---:|---|
| [1: tool examples](../experiments/LEDGER.md#pass-1--preserve-uploaded-unit-totals-in-saved-reports) | Preserve uploaded unit totals in saved report arguments | 18 → 18 | 15 → 14 | 130,645 | $0.019182 | Drop activation; `examples.save_report=off`. Target failure did not recur in either arm, so no improvement was demonstrated |
| [2: send after draft](../experiments/LEDGER.md#pass-2--send-the-drafted-report-email-when-the-operator-asked-for-it) | Correct the misleading draft definition so requested sends reach approval | 36 → 36 | 21 → 21 | 1,337,444 | $0.175941 | Keep off; send-gate target did not meet the prediction |
| [3: computed figures](../experiments/LEDGER.md#pass-3--compute-the-reports-database-figures-in-code-not-by-the-model) | Compute structured sales totals and differences in code | 36 → 36 | 20 → 25 | 1,377,821 | $0.168208 | Keep on under its original three-sweep pilot rule |

The [recomputed figure](../experiments/evidence/final-accuracy-cost.png) shows
**grounded pass^3** with 95% across-task intervals against recorded cost/run. Its
[source values](../experiments/evidence/final-accuracy-cost.json) retain run counts,
tokens, source revisions and historical prices. The first pass uses six tasks, the
next two twelve, and the A4 pilot five. Panels deliberately separate these task sets;
the plot does not establish a causal improvement between milestones or a final-build
Pareto frontier. It does not use the old original keep rules as final acceptance bars.

![Separate historical-pass and pilot panels](../experiments/evidence/final-accuracy-cost.png)

## Required reruns and new passes

| Required work | Selection / evidence now | Next owner action |
|---|---|---|
| Consequential earlier-pass rerun: computed figures | Structured arithmetic is shipped on; historical on arm removed figure-field holds but still had wrong prose. High consequence because reports and email inherit it | Myron preregisters sized before/after arms on the final golden set; Abraham analyzes; Claudea independently recomputes |
| Earlier-pass rerun: send after draft | Currently off; new everyday pilot stops at a pending draft in all three sweeps. The workflow omission is not automatically fixed by the old tool-description switch | Myron verifies the relevant implementation path and reruns the original claim if it still determines shipped settings |
| Earlier-pass rerun: saved-report example | `examples.save_report` remains off; this pass tested its description example, not the separate parse/query examples that remain on | Myron selects and publishes the consequential comparison before measurements; no extrapolation from total pass counts alone |
| New pass 1 | Six current pilot failures offer two observed code-bound problems; router rejects an action constraint, workflow ends before requested send | Claudea selects one observed problem or a game-day operational failure, writes a prediction, implements the fix and collects sized arms |
| New pass 2 | Myron's risk register and outbound/memory controls supply security findings; measured utility cost on the final set is absent | Myron selects the required security/behavior problem, publishes prediction and obtains before/after utility plus closure evidence |
| Round 1 game day | Breaker Myron; responders Abraham/Claudea; Abraham owns postmortem | Publish only the fault hash before the live round; afterward record actual times, reveal the fault and compare both replay methods |
| Round 2 game day | Breaker Abraham; responders Myron/Claudea; Myron owns postmortem | Independently choose a different fault; same hash/time/replay requirements. No secret fault is exposed or fabricated here |
| Final sweeps | Not collected; missing cases, independent judge and operations remain | Freeze winning settings, resize, publish predictions and measure the exact build to be tagged |

The current [pilot failure locators](../experiments/evidence/a4-pilot-20261208/failures.json)
and [246-run retrospective](final-failure-analysis.md) distinguish last good steps from
first wrong ones. They support choosing a problem; they do not demonstrate a fix's benefit.
No new ledger pass is appended with empty or invented measurements.

## Offline reproduction

```sh
.venv/bin/python -m experiments.analysis.recompute --check
# In a Python environment with matplotlib installed:
python -m experiments.analysis.final_accuracy_cost
.venv/bin/python -m eval report results/a4-pilot-20261208 --k 3
```

The first command checks the earlier frozen analysis. The second reads existing
records only and renders the figure; it never runs an agent or changes a verdict.
Myron must complete the new ledger entries and Claudea must independently confirm
the final plot before this assembly becomes the final report appendix.
