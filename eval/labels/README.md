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
The report can now combine saved judged and grounded scores with `--judgments`.
Without a bundle it still counts pending judgments explicitly. Model execution,
human labels and actual calibration remain pending; no command invokes a judge.

## Saved bundle contract

Store a JSON bundle under `results/<arm>/judgments/bundle.json` so it cannot be
mistaken for a top-level harness run record. Never modify those run records.

- `version: 1`, boolean `synthetic`, `config`, and `judge_version`.
- `config` contains the independently pinned `model`, full `prompt`, full `rubric`
  and `settings`. It is read from this bundle, never from the agent's settings.
  [judge_config.yaml](../judge_config.yaml) is an unusable draft until a model is
  chosen and the team reviews the rubric; changing it requires fresh validation.
- `calibration` contains `records`, `labels`, and held-out `verdicts` arrays consumed
  by `eval.judge.validate`. Records must state whether they are free. Calibration
  run IDs and output hashes must be disjoint from the measured outputs.
- Top-level `verdicts` covers every run whose task requires judgment, exactly once.
  Each verdict has `run_id`, `output_sha256`, `judge_version`, boolean `passed`,
  `cost_usd`, `tokens_total`, `latency_s` and `unpriced_calls: 0`. Record inference
  usage honestly. The real run and real calibration provenance cannot be mixed
  with a synthetic bundle.

```sh
.venv/bin/python -m eval judge-validate results/ARM --judgments results/ARM/judgments/bundle.json
.venv/bin/python -m eval report results/ARM --judgments results/ARM/judgments/bundle.json
```

The importer recalculates validation and output/version hashes each time. It
rejects incomplete/stale verdicts, calibration leakage and an ineffective judge.
The report preserves original grounded flags and computes the AND score separately.
TPR/TNR, validation counts, bundle hash and post-run evaluation inference cost are
reported alongside the combined score. Declared human provenance still requires
actual human labeling; unit-test fixtures are never published as human evidence.
Both compared arms must reuse the identical calibration records, split labels and
held-out verdicts, tracked by `calibration_sha256`. This prevents an arm's measured
output from entering the other arm's calibration under an unchanged judge version.

Split and measurement deduplication also uses a content fingerprint over task,
reply content and tool names/inputs/outputs. New call IDs or timings cannot turn a
repeated answer into independent calibration evidence. Exact saved-output hashes
remain required separately for stale-verdict detection.
