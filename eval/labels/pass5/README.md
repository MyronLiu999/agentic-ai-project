# Pass 5 judge validation — 36-task set

Prepared offline on December 9, 2026. Abraham has confirmed all twelve labels:
R3-07 and R3-08 pass; the other ten fail. This is not a calibration result.
It binds [Pass 5's manifest](../../golden/v1/pass5-manifest.yaml)
and its 36 task hashes to the unchanged judge configuration and rubric v2.0.

## Reuse the existing cases

Read [PACKET.md](PACKET.md). It is byte-identical to the still-blank Round 3 packet;
the identifiers remain **R3-01 through R3-12**. These are the same twelve historical
cases, not twelve new cases or a second independent holdout. Keep the fixed splits:
two examples, two tuning cases and eight held-out tests. The 36-task evaluation set
does not mean 36 labeling cases. Its added security task uses a grounded check and
does not require a semantic judge.

[reuse-audit.json](reuse-audit.json) records the source packet hashes, verified
record/task/trace chains and the later-exposure search. No additional known matches
were found at preparation by run ID or output/content hash against the other packets, original
pack/labels and named development/case-study records. The historical corpus has
already been analyzed; semantic near-duplicates and unrecorded exposure remain
limitations. This historical preparation audit does not assert human independence;
Abraham has since reviewed the assistant's verdicts and reasons before confirming.

Only this copy's [samples.json](samples.json) is rebound to Pass 5. The original
Round 3 files, all other labels and Myron's review remain unchanged. This copy's
[labels.json](labels.json) now contains Abraham's confirmed decisions and reasons;
do not enter duplicate decisions in both copies or count them as separate evidence.
`PACKET.md` remains unchanged and contains no suggested verdicts. The conversation's
assistant suggestions and subsequent confirmation are documented in `samples.json`.

## Human steps still required

1. Fill in the actual assistance status. Every `model_assisted` field remains null
   at Abraham's request. The recorded labeler is Abraham and `label_source` is
   `human`, reflecting his confirmation; those fields do not establish independence.
   A decision made after seeing a suggested verdict/reason is assisted.
2. After acknowledging rubric 2.0, record the person's name in
   `samples.json` → `rubric_confirmed_by`, and record approximate labeling time
   separately. Neither acknowledgment nor time has been inferred.
3. Establish independent human-validation evidence before live A5 calibration.
   Agreement with the assistant's suggestions alone does not qualify. If decisions
   were made after seeing suggestions, an independent review by someone who has
   not seen those answers is still needed; changing a flag does not create independence.

Every case stays in its assigned split. The held-out set has two confirmed passes
and six failures. Both classes are present, but this does not resolve independence;
do not reshuffle cases after seeing answers.

## Later calibration command — live, not run during preparation

After complete independent labels and renewed permission for live execution:

```sh
.venv/bin/python scripts/with_env.py -m eval.judge_live --packet eval/labels/pass5 --manifest eval/golden/v1/pass5-manifest.yaml
```

The command keeps the existing cumulative $5 ledger and all source, rubric,
independence and calibration checks. Omitting `--manifest` still selects the
35-task default, which cannot admit this completed Pass 5 packet. A matching
manifest does not bypass incomplete labels or unknown assistance status.
Do not copy an old calibration result into this directory or edit a historical
receipt's judge version. A new live validation result, including held-out TPR/TNR
and review of its reasons, is still required before relying on Pass 5 semantic
scores. No `calibration.json`, paid call or spending change was made here.
