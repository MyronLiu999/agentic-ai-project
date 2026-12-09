# Abraham's final-project work: handoff

Work stays on `abraham-final`, separate from `main`, in focused commits. The user
authorized committing/pushing this branch and continuing between increments.
Live A5 work is authorized up to **$5 total**, with durable accounting. Abraham
confirmed 12 labels with assistant guidance and configured the local API key.
The first live calibration matched all eight test labels, but remains preliminary:
the labels are not independent and one original judge rationale misinterprets saved
state. The revised evidence handling passed four live development checks; the
revised judge still needs independent calibration.
The [round-2 labeling packet](../eval/labels/round2/PACKET.md) is ready: ten new
historical outputs, with two examples, two tuning and six test cases, now labeled.
Abraham confirmed the decisions after assistant verdicts and estimates 45 minutes
for this round. The assistance fields remain null at his request; independence is
not claimed. The test split contains one pass and five failures.
The revised judge matched 5/6 labels (TPR 1/1, TNR 4/5), but the
[rationale audit](../eval/labels/round2/RESULTS.md) identifies evidence/chronology
errors. This result does not finish A5 or authorize judged release claims.
It excludes round-1 IDs and repeated content; the task types/seeded data are familiar,
so this is fresh human labeling rather than a wholly unseen benchmark.
No real pilot, accepted bars, model-change result or operational sign-off is implied.

## Delivered and remaining

| Assignment | Implemented evidence | Still needed |
|---|---|---|
| A1 — evidence/contracts | Inventory of 246 retained runs and 27 task files; review of all 85 failures and 161 passes, with trace references and deduplicated case recommendations. | Teammate agreement on existing metadata/label/telemetry contracts; finite retrospective coverage does not establish saturation. |
| A2 — golden set | 14 tasks: 11 launch variants for scenarios 1–9, historical quarter comparison and unusual semicolon export, and a hand-written abstention case. Independent checks include protected state and planted wrong effects. | Teammates' 21 launch variants, adversarial cases and remaining use-case coverage; actual labeling hours and live scenario behavior. |
| A3 — harness | Combinatorial scores/intervals, trajectory metrics, costs, saved judged scoring, receipt binding and saved-arm comparison. Missing data stays unknown. | Claudea's full request/dataflow telemetry and actual measured inputs. |
| A4 — pilot/thresholds | Eligible five-task subset, fixed k=3, three-sweep protocol and tested sizing. A 15-run scripted rehearsal passed plumbing checks in temporary storage. | Real authorized pilot, spread/cost estimates, team-selected bars/gain/limits, sized counts and publication before measured arms. |
| A5 — judge | Offline and budgeted live runners; 12 confirmed round-1 labels; original calibration TPR=1 and TNR=1. Evidence handling fixes have development checks. A fresh ten-case [round-2 packet](../eval/labels/round2/PACKET.md) is prepared offline. | Independently label round 2 and calibrate the revised judge before relying on it; the original score does not transfer to the new prompt. |
| A6 — model comparison | Draft release file, threshold/stratum/scenario/cost/latency report and local model-only source checks. | Candidate/pricing verification, real arms, independent preregistration publication evidence and final model decision. |
| A7 — coordination | Failure table with last-good/first-wrong steps; existing early-stop controls and limits documented. | Team integration/game day, two measured improvement passes, consequential reruns, frozen build, final sweeps and measured accuracy-cost plot. |
| A8 — launch/report | Draft launch coverage audit, owners, blind spots, unmeasurable claims and conditions to reopen. | Real gate/security/operations evidence, independent readiness confirmation, final launch call and report/video. |

## Reproduce the offline checks

```sh
.venv/bin/python -m eval inventory > /tmp/final-inventory.json
.venv/bin/python -m eval validate
make test
make check
```

The CLI and saved-judge/gate commands are documented in [eval/README.md](../eval/README.md).
The golden validator deliberately fails `--require-complete`: 21 launch variants
remain. Routine tasks number 12; unusual and should-not-act have one each;
adversarial has none. No broad reliability claim follows from this coverage.

The ephemeral scripted rehearsal used five tasks and three sweeps: 15 runs,
six grounded passes, nine failures, six pending semantic judgments and zero model
cost. Its files were temporary and are not committed. It verifies runner/scorer
behavior, including catching a claimed success without effects. It does not supply
real spread, prices, latency or model accuracy for pilot sizing.

Saved judgments must match the task/output hashes and independent judge version.
Both comparison arms reuse the same calibration evidence. A calibrated verdict
cannot override a grounded failure. The live judge model ID is pinned independently to `gpt-6-luna`; its calibration
passed the numeric admission check on eight cases. The result is preliminary,
with a documented rationale error and model-assisted labels. Test fixtures remain
explicitly synthetic. The separate live command enforces the shared $5 budget;
the original run used $0.064081 in conservative accounting ($0.014637775 estimated
Standard API cost), with exact offline replay verified before the evidence fix.
The evidence-handling and clean-checkout development checks bring cumulative
accounting to $0.075049, with no pending charges. They are separate from calibration,
and round-1 evidence is unchanged. The prompt now explicitly requires boolean
`dirty: false` before applying the audited source reference.

The comparison's `statistical_verdict` applies conditionally to the supplied
numbers. Final offline admission remains withheld because remote publication
chronology and operational readiness require independent evidence.

## Evidence and handoffs

- [Historical inventory](final-evidence-inventory.md) preserves automatic signal locators.
- [Run retrospective](final-failure-analysis.md) covers all 246 retained runs and separates interpreted mistakes,
  repaired mistakes, probable checker errors and final failures. It is model-assisted
  analysis, not human calibration data. Among 161 historical passes, 59 had an observable
  mistake or probable checker mismatch and 102 had none identified within this review.
  Historical verdicts remain unchanged; there is no measured saturation claim.
- [Launch audit](launch.md) documents early-stop bounds, critique/replanning holds,
  their blind spots, and claims that finite tests cannot establish.
- **Myron:** provide independently human-labeled outputs and rubric agreement under
  [the labeling contract](../eval/labels/README.md), plus owned scenario/security evidence.
- **Claudea:** provide the assigned lifecycle cases and complete request/turn/dataflow
  telemetry, then the operational readiness evidence required by the plan.

These are proposed interfaces, not messages sent to teammates or evidence of their
agreement. Actual deadlines and final launch approval remain external inputs.
Abraham estimates labeling took 45 minutes; this is approximate. Live A5 work has
a shared $5 authorization. The previous large unfinished batch is preserved locally
in a stash; only scoped increments belong to this branch.

## Verification

After the independent review fixes, `make test` passed **711 tests** and all four
`make check` checks passed. Changed Python/YAML parsed, evidence links resolved,
and `git diff --check` passed. Local Git verification matched all 14 task hashes
and the manifest to their committed bytes and rejected a mismatched receipt.
The A5 runner and review fixes have targeted regression coverage, including
calibration request binding, strict response parsing, atomic bundle publication,
durable budget reservations and replay without duplicate provider charges.
All 492 historical record/trace hashes and 2,597 cited event references were checked
against the raw files. Historical result/trace files and the pre-existing untracked
trace were preserved.
