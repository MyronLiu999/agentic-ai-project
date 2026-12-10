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
