# Release judge validation

This packet binds the twelve existing Pass 5 decisions to the structured-output
judge in `eval/judge_config.yaml`. Rubric 2.0, case evidence, labels and the 2/2/8
split are unchanged. It is not a new unseen holdout. Labeling provenance is separate
in `provenance.json`; historical judge results remain in `../pass5/calibration.json`.

The revised judge uses `gpt-6-luna`, medium reasoning, a 4,096-token output limit,
and a strict schema restricted to valid defect codes and this case's source refs.
The prompt requires the decision, defect list and explanation to agree. This
addresses malformed output, invalid citations and contradictory explanations seen
in the earlier measurements. Structured output cannot guarantee factual correctness.

Run from the repository root:

```sh
python scripts/with_env.py -m eval.judge_live \
  --packet eval/labels/release --manifest eval/golden/v1/pass5-manifest.yaml
```

The command writes `calibration.json` only after validation succeeds. Keep the raw
result, including any disagreement; do not edit test labels to match the judge.

## Measured validation, December 10

The fixed eight test decisions yielded 7/8 agreement: one of two human passes and
all six human failures, TPR 0.50 and TNR 1.00. Their sum, 1.50, meets the numerical
admission threshold. The disagreement is the remembered-subject case: the judge
interprets the final query figures alongside a save receipt as an unsupported claim
about stored report content. Neither its answer nor the human decision was changed.
The eight calls used 211,059 tokens and cost $0.029999025 at recorded Standard rates.

Measured mode reuses this committed `calibration.json` and reconstructs its request
hashes before making calls for new records. A valid completed response is immutable.
Malformed or failed attempts retain their raw response and any known usage for an
explicit retry; an interrupted call without a durable receipt retains its lock.
