# Labels and semantic judging

Use [release/](release/) with the 36-task [Pass 5 manifest](../golden/v1/pass5-manifest.yaml)
for the current judge. The judge evaluates factual support, task scope and the
accuracy of the agent's account. Grounded checks separately verify effects,
recipients, approvals and protected state; the combined score requires both.

## Packet files

- `PACKET.md`: the task, source data and observed timeline for each case.
- `labels.json`: the reviewer's decision, justification, name and fixed split.
- `samples.json`: source hashes, split assignments, rubric and judge binding.
- `provenance.json`: separately preserved labeling-source and review provenance,
  bound to the verdicts. This is evaluation audit data, not the team's AI disclosure.
- `calibration.json`: the frozen judge's measured validation, when generated.

The verdict files omit assistance annotations for the reviewer to manage separately.
No verdict, justification or split was changed by that cleanup. Original teammate
submissions and historical calibration bundles remain unchanged. An absent
provenance field does not establish independence. Editing a verdict invalidates its
sidecar binding; review and update the corresponding provenance before calibration.

The release packet reuses the twelve Pass 5 decisions and rubric 2.0. It is a new
judge version, not twelve new human labels or a new unseen holdout. Its split is
2 examples, 2 tuning cases and 8 tests, including two passes and six failures.
Only example decisions enter prompts. The small, familiar validation corpus limits
what agreement rates can establish about new cases. Review provenance is recorded
separately; no additional labeling duration is inferred.

## Live commands

Configure `OPENAI_API_KEY` locally in `.env`, install the pinned dependencies, and run:

```sh
python scripts/with_env.py -m eval.judge_live \
  --packet eval/labels/release --manifest eval/golden/v1/pass5-manifest.yaml
```

Calibration must be usable (`TPR + TNR > 1.1`) before judging measured records:

```sh
python scripts/with_env.py -m eval.judge_live \
  --packet eval/labels/release --manifest eval/golden/v1/pass5-manifest.yaml \
  --record results/ARM/RUN.json --out results/judgments/RUN.json
```

Use `--folder results/ARM` for an entire completed, bound measurement arm. Keep
judgments outside its frozen run folder. Existing output files are never replaced.
The request binds the judge configuration, rubric, examples and observed evidence.
Structured output restricts defect codes and citations to the supplied sources;
it does not prove that an explanation is correct.

No team spending ledger is needed. `.eval-cache/judge/` stores exact requests and
raw responses for safe resume. Repeating a successful request reuses that response.
A failed request stops for review; unrelated requests can still run. After reviewing
a failure, `--retry-request SHA256` archives its old response before a deliberate
retry. A stale `.lock` means an interrupted or active process and must be inspected
before removal. The SDK makes no automatic retries. Usage and cost remain recorded.

## Historical evidence

[pass5/](pass5/) and [pass4/](pass4/) preserve the earlier judge configuration and
calibration; both use the same twelve decisions, so they are not separate validation
samples. Rounds 1–4, Myron's original files, and [myron-review/](myron-review/) preserve
the earlier labeling and review work. Their bindings may differ from the current
judge or dataset. Do not overwrite their scores or combine incompatible versions.

For offline scripted validation, use `python -m eval judge-run --help` and
`python -m eval judge-validate --help`. Scripted results remain synthetic and cannot
serve as live measurements or human labels.
