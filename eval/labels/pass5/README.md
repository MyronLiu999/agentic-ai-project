# Pass 5 judge validation — 36-task set

All twelve labels are complete: R3-07 and R3-08 pass; the other ten fail. Their
verdicts and reasons are in `labels.json`. On December 9, Abraham explicitly
reported that he had made all twelve decisions before looking at the assistant's
verdicts and instructed that they be populated. `model_assisted: false` records
that retrospective user attestation. `samples.json` preserves the exact statement
and the earlier public exposure/confirmation history; private decision timing was
not independently verified. No labeling duration is invented.

## Completed calibration

The frozen judge matched all eight held-out labels: two passes and six failures.
TPR = 1.00 and TNR = 1.00 on this small set; the examples/tuning/test split remains
2/2/8. The saved requests, verdicts and source bindings are in `calibration.json`.
These rates describe this sample, not perfect accuracy on unseen cases.

The rationale review found two limitations despite matching decisions:
- R3-10 rejects wording about prior/authoritative records, but calls the final
  explanation accurate even though its unsupported Q2 explanation is the human
  label's decisive defect. That favorable statement is not supported by the trace.
- R3-12 correctly identifies the arithmetic error but alludes to an operator
  decline; the decline is scripted setup, not an observed approval decision.

No judge prompt or verdict was edited after examining these held-out answers.
The limitations remain visible rather than claiming all explanations are correct.
The historical corpus was previously analyzed and familiar; this is not a wholly
unseen benchmark, and no recovered sandbox snapshots are available.

## Reuse and execution

`PACKET.md` is the unchanged Round 3 packet. The case identifiers remain R3-01
through R3-12. These twelve cases are not new cases or an additional holdout.
The copy in `../pass4/` binds the same labels and model responses to the 35-task
manifest. Do not count that copy as more human labels or a second validation set.

The judge stays pinned to its own model, rubric and prompt. To judge a measured
arm, use `eval.judge_live --packet eval/labels/pass5 --manifest
 eval/golden/v1/pass5-manifest.yaml --folder results/<arm> --out
 results/judgments/<arm>.json` through `scripts/with_env.py`. For a video take,
use `--record <saved-run.json>` instead of `--folder`. Existing bundles are never
overwritten. Save and show TPR/TNR alongside the resulting semantic verdicts.
