# Human labels and judge validation

Abraham volunteered to supply the current human labels; Myron remains the plan's
labeling collaborator. Abraham owns validation and judge integration.
No human labels or real judge verdicts were generated during this offline work.

## Current human-label handoff and live budget

On December 8 the user authorized live A5 work with a **$3 total cap** and volunteered
to label the outputs. Start with [round1/PACKET.md](round1/PACKET.md), fill
[round1/labels.json](round1/labels.json), and record actual time in
[round1/samples.json](round1/samples.json). All labels start null; the packet hides
historical grades and model critiques. Do not change assigned splits or source hashes.

The live configuration pins the independently selected `gpt-6-luna` model ID, with
reasoning disabled and at most 512 output tokens. Its official page currently lists
that ID without a dated snapshot; no immutable snapshot or calibration-quality claim
is implied. Rates and limits were checked on December 8 against the
[official model page](https://developers.openai.com/api/docs/models/gpt-6-luna).

After the human labels are complete and the key is configured locally:

```sh
.venv/bin/python scripts/with_env.py -m eval.judge_live --packet eval/labels/round1
```

This separate command validates the historical source files, labels and split
assignment before inference, then generates held-out calibration without requiring
a new agent evaluation. It saves `round1/calibration.json` only if calibration is
usable. Original historical records and the measured golden set are unchanged.
The original `eval judge-run --responses ...` remains a scripted rehearsal.

The shared ledger is `.a5-budget/ledger.sqlite3`, outside disposable app state and
ignored by Git. Before every request, it reserves the cost of the full documented
context plus the output cap at the highest documented token-class, long-context,
tier and regional rates. It settles to conservative usage-based accounting, not
a tokenizer estimate. Accounting may exceed the standard-price estimate reported
with a verdict. Pending/uncertain calls retain their full reservations. Identical pending requests
are blocked; settled responses are replayed from the ledger without another charge. Atomic
transactions enforce the $3 total across processes/restarts. SDK retries, automatic
fallbacks and tools are disabled. Do not delete the ledger or use another accounting
path to restart the budget. Unknown outcomes must be reconciled before retrying;
raw returned responses are retained in the local ledger when usage can be priced.

The command reports held-out TPR/TNR, class counts and split counts. Ineffective
calibration is saved separately as `calibration.failed-*.json`, marked unusable,
and cannot be admitted as a scoring bundle.

Live generation does not accept arbitrary precomputed verdicts: it reconstructs
requests and uses settled provider responses in the ledger. This prevents scripted
verdicts from being relabeled as live evidence.

Budget exhaustion or bad/ineffective evidence stops the command. Spending permission
does not replace human labels or establish calibration quality. No live call has
been made as part of preparing this handoff.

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
The report combines saved judged and grounded scores with `--judgments`.
Without a bundle it still counts pending judgments explicitly. The offline runner
below exercises verdict generation with fake responses. Provider execution, human
labels and actual calibration remain pending.

## Offline verdict runner

`judge-run` generates a complete synthetic bundle from a bound scripted arm. It
does not construct a provider client or accept a live backend. Supply a separate
test judge configuration with a nonempty model name such as `scripted-judge-v1`;
the committed `judge_config.yaml` selects the live judge and still awaits human calibration.

```sh
.venv/bin/python -m eval judge-run results/_free/ARM \
  --config /path/to/test-judge.yaml \
  --calibration /path/to/synthetic-calibration.json \
  --responses /path/to/scripted-responses.json
.venv/bin/python -m eval judge-validate results/_free/ARM \
  --judgments results/_free/ARM/judgments/bundle.json --allow-free
```

The calibration input has `records` and `labels` in the contract above. For this
offline rehearsal every calibration and measurement record must have `free: true`;
test labels are synthetic fixtures, never real human evidence. The runner does
not create labels or change real records to make them eligible. All task IDs must
belong to the loaded manifest, and current task bytes must match its fingerprints.

The response file is a model name plus a mapping from run IDs to raw JSON strings:

```json
{
  "model": "scripted-judge-v1",
  "responses": {
    "example-held-out-run-id": "{\"passed\":false,\"defects\":[\"unsupported_fact\"],\"reason\":\"Synthetic test response.\"}"
  }
}
```

Provide a response for every held-out test record and every measured record that
requires judgment. Only the `examples` split's evidence, labels and reasons enter
requests. Tuning labels and held-out labels/reasons never enter requests. Task
inputs, expected end states, saved replies and tool inputs/results provide the
evidence; the runner does not reconstruct an unavailable final sandbox or infer
unseen actions. Historical check outcomes are excluded from the prompt.

The runner validates held-out responses before judging measurements. Ineffective
calibration stops it. To reuse the same calibration across arms, pass the first
bundle's `calibration` object, including its saved `verdicts`; these are validated
and reused unchanged. Their model, usage, decision fields and exact request hashes
are checked again; changed examples or prompt instructions require new verdicts.
Older imported bundles lacking request hashes need newly generated calibration
verdicts to use this runner; the existing importer still accepts its prior format.
Do not regenerate calibration independently for each arm.

Responses must be completed text from the configured model, with exactly a boolean
`passed`, unique `defects` drawn from the rubric's `FAIL code:` lines, and a nonempty
`reason`. Pass requires no defects; fail requires at least one. Malformed or
duplicate-key JSON, tools, refusals, truncation and invalid usage are rejected.
The injected Python callable returns the existing `ModelResponse` and declares
`free = True`; the file replay reports zero model tokens, cost and inference latency
because it makes no inference call. This does not estimate real judge usage.

Only after the existing bundle validator accepts the result is it saved to
`ARM/judgments/bundle.json`, using atomic publication. Existing bundles are never
overwritten, and a failed save leaves no partial destination. Verdicts carry
the output/config version, request hash, model, reason, defect codes and usage.
Neither raw run records nor the supplied calibration input are modified. Synthetic
results cannot establish calibration quality or release readiness.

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
