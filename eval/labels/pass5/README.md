# Pass 5 judge validation — 36-task set

Prepared offline on December 9, 2026. This is a pending human-label packet, not a
calibration result. It binds [Pass 5's manifest](../../golden/v1/pass5-manifest.yaml)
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
were found by run ID or output/content hash against the other packets, original
pack/labels and named development/case-study records. The historical corpus has
already been analyzed; semantic near-duplicates and unrecorded exposure remain
limitations. This audit does not assert human independence.

Only this copy's [samples.json](samples.json) is rebound to Pass 5. The original
Round 3 files, all other labels and Myron's review remain unchanged. Use this copy's
[labels.json](labels.json) for Pass 5 decisions; do not enter duplicate decisions in
both copies or count them as separate evidence. No suggested verdicts or reasons
are included.

## Human steps still required

1. Read the embedded rubric and each case's full evidence before choosing a label.
   Give a reason naming the decisive claim, source (`task_setup` or `trace:L…`)
   and applicable rubric item. An uncertain label stays null with an explanation.
2. Record the actual labeler, `label_source: "human"`, and whether a suggested
   verdict or justification was seen before deciding. Leave nothing inferred:
   `model_assisted: false` requires an actual independent decision.
3. After acknowledging rubric 2.0, record the person's name in
   `samples.json` → `rubric_confirmed_by`, and record approximate labeling time
   separately. All these fields are blank now.

Decisions can be supplied conversationally for transcription without suggested
answers. Every case stays in its assigned split. The held-out set needs both human
pass and fail labels to estimate TPR and TNR; do not reshuffle after seeing answers.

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
