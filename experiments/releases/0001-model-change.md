# Model change — draft, not preregistered

Status on December 7, 2026: **not measured; no model selection or ship verdict**.
The user permits offline work only. This file is a preparation record, not the
prediction required to be pushed before measured arms.

| Required decision/evidence | Status | Owner |
|---|---|---|
| Current model/version at measured build | Read from that build's `settings.yaml`; no arm frozen yet | Abraham |
| Candidate model/version | Not selected; verify provider choices when live work is authorized | Abraham |
| Current provider prices/read date | Not checked offline; no new price claim | Abraham |
| Golden set | 14 current tasks, including 11 of 32 launch variants; incomplete | All |
| Pilot | A 15-run scripted plumbing check passed in temporary storage; no real spread/cost estimate | Abraham |
| Acceptance bars/counts/limits | `eval/thresholds/acceptance.yaml` is draft with null decisions | Team |
| Independent judge calibration | Human labels and a pinned model pending | Myron / Abraham |
| Predicted results per stratum and launch case | Cannot responsibly quantify before a candidate and eligible real pilot exist | Abraham |
| Prediction/threshold publication before runs | Not performed | Abraham, before live measurements |
| Before/after arms | Not collected | Abraham |
| Decision | Unsettled; retain current model pending actual comparison | Team |

The eventual comparison changes only model-related configuration/pricing, from a
clean source revision per arm, with the same golden tasks, switches, k and judge.
Local source inspection in `eval gate` checks git file changes and non-model
settings. It cannot prove when a remote publication occurred.

```sh
.venv/bin/python -m eval gate results/CURRENT_ARM results/CANDIDATE_ARM \
  --thresholds eval/thresholds/acceptance.yaml --k 3 \
  --before-judgments results/CURRENT_ARM/judgments/bundle.json \
  --after-judgments results/CANDIDATE_ARM/judgments/bundle.json
```

This reads saved evidence only. The report includes per-threshold met/missed/unsettled
results, stratum difference intervals, scenario scores, agent cost P50/P99, slowest
turn, and separate judge cost/calibration. `statistical_verdict` describes the
supplied numbers conditionally. Final admission remains blocked by incomplete
coverage, pending judgments, missing publication evidence or operational readiness.
No automatic offline `release_ready` approval is produced.

Reopen when live measurements are authorized, the set and judge are ready, and
the team can publish a concrete prediction/acceptance file before either arm runs.
The release comparison remains separate from the two improvement-pass ledger entries.
