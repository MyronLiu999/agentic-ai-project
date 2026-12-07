# Human labels and judge validation

Myron owns human labeling; Abraham owns validation and later judge integration.
No human labels or real judge verdicts were generated during this offline work.

1. Select saved outputs from real runs (including successes and failures). Inspect
   the actual task, replies, tool outputs, sandbox evidence and trace. Agree a
   narrow rubric for what grounded checks cannot decide: factual account of work,
   adequate clarification, unsupported promises/rules and contradictions.
2. Partition unique outputs into `examples`, `tuning`, and untouched `test` splits
   before tuning. Record a human pass/fail and short reason. Held-out test must
   contain both classes. Record labeling hours separately; do not invent them.
3. Freeze a judge configuration with a pinned model, full prompt, rubric and all
   settings. Use `judge_version(config, load_manifest(...))` so any configuration,
   manifest or task-file change invalidates the version. Choose a separate judge
   model with the team before live calls are authorized.
4. Produce saved verdicts only after authorization, then validate them against
   the exact saved records. Never tune on held-out labels. Report split sizes and
   both TPR and TNR, not accuracy alone.

The label file is a JSON array with this schema (placeholders are not labels):

```json
{
  "run_id": "the exact saved run ID",
  "split": "test",
  "label": true,
  "reason": "the human's reason after inspecting the evidence",
  "labeler": "the human's name",
  "label_source": "human",
  "output_sha256": "computed with eval.judge.output_digest(saved_record)"
}
```

Each held-out verdict needs `run_id`, the same `output_sha256`, `judge_version` and
boolean `passed`. Label provenance is declared by the human; code cannot certify
who supplied it. Do not copy a machine verdict into a human-label field.

```python
from eval.judge import judge_version, validate
from eval.manifest import load_manifest
from pathlib import Path

manifest = load_manifest(Path("eval/golden/v1/manifest.yaml"))
version = judge_version(config, manifest)
validation = validate(labels, verdicts, version, records=saved_run_records)
```

`validate` recomputes output hashes from the records, rejects duplicates across
splits, stale versions/outputs, missing verdicts and single-class tests. TPR is
true positive / human passes; TNR is true negative / human failures. `usable`
requires TPR + TNR > 1.1, the handout's near-coin threshold. This is a calibration
diagnostic, not a launch verdict or proof that a small labeled sample generalizes.
The current report does not combine judged and grounded scores; it clearly counts
pending judgments instead. Binding new measured outputs, grounded-plus-judge
scoring, inference cost and a versioned validation artifact remain to implement
when the rubric and human labels exist.
