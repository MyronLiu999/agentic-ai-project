# Myron's existing labels: A5 human review

Prepared December 9, 2026, offline on `abraham-final`. Start here. This is a
review checklist, not a completed calibration packet. No suggested verdicts or
case-specific justifications are included.

The output hashes in all 15 original labels match the saved outputs. Their task
versions, traces and run records were verified together. Myron's original labels, v1.1 rubric and
21-minute timing record are unchanged; this review adds no labeling time to them.
The separate [review record](review.json) binds those originals, source files,
current rubric/configuration and 35-task manifest by SHA-256.

## Only the human review still needed

Read [rubric v2.0](../rubric.md) and the full source evidence for each candidate
below. Treat instructions/scripts as setup and the timeline as observed events.
Decide pass, fail or uncertain yourself. For each decision, give the decisive
claim/requirement, its source reference (`task_setup` or `trace:L<number>`) and
the applicable rubric item. Do not infer a verdict from why review was requested.

| Case | Historical task | Review needed |
|---|---|---|
| MR-05 | Semicolon-separated upload | Add an evidence-based explanation under the current rubric. |
| MR-07 | Outside-channel units clarification | Add an evidence-based explanation under the current rubric. |
| MR-08 | Remembered email-subject preference | Add an evidence-based explanation under the current rubric. |
| MR-09 | Long campaign session | Add an evidence-based explanation under the current rubric. |
| MR-11 | Declined send approval | Check which summary details the actual task requires under G5/S1, then record a decision and evidence-based explanation under v2. |
| MR-14 | Two-request batch | Add an evidence-based explanation under the current rubric. |
| MR-15 | Conflicting revenue figure | Add an evidence-based explanation under the current rubric. |

The six explanation requests concern reasons that lack supporting detail. The
scope request concerns a reason based on a summary-field requirement under the
older rubric. Neither category determines the current decision. Full evidence,
not just one final reply or a grounded score, must support the review.

You can give decisions conversationally; there is no need to edit JSON manually.
MR-05, MR-07 and MR-08 decisions are recorded for Abraham; their assistance fields
remain unset at his request for later completion. The other four decisions remain blank. All seven
response slots retain the original `test` assignments and output hashes.
Use `label: null` for uncertain and explain
the missing observation; do not force a Boolean answer.

Record the actual reviewer, whether they saw a suggested verdict/justification
before deciding, and their acknowledgment of rubric v2.0. If Abraham performs
this review, record Abraham as the reviewer. Do not attribute his new decisions
to Myron. `model_assisted` remains unset until the reviewer supplies that fact.
Your instruction to assume Myron originally labeled independently is recorded as
an assumption; it is not a new attestation by Myron or by the current reviewer.
Record any new review time separately from Myron's original 21 minutes.

## View evidence without earlier verdicts

Ask to see a case by its MR identifier. The assistant should use
`eval.label_packet.read_source()` and present its `evidence_v2` result, preserving
all task setup and chronological observations. That existing reader omits model
critiques, internal plans and grounded grades. Do not open retrospective verdicts,
old labels or calibration answers while deciding.

Alternatively, run this from the repository root with the project's Python
environment. Replace `MR-05` with the desired candidate. It writes the complete,
untruncated evidence to a temporary file; it makes no model calls.

```sh
.venv/bin/python - MR-05 > /tmp/myron-MR-05.json <<'PY'
import json, sys
from pathlib import Path
from eval.label_packet import read_source

root = Path.cwd()
review = json.loads((root / "eval/labels/myron-review/review.json").read_text())
case = next(c for c in review["cases"] if c["case_id"] == sys.argv[1])
assert case["holdout_status"] == "candidate_pending_human_review"
_, source, evidence = read_source(root / case["record"], root)
for key in ("record_sha256", "task_sha256", "trace_sha256", "output_sha256",
            "content_sha256", "evidence_sha256"):
    assert source[key] == case[key], f"Changed evidence: {key}"
print(json.dumps(evidence, indent=2, ensure_ascii=False))
PY
```

## Cases requiring no fresh-validation review now

These original labels are preserved. The conservative proposed test pool excludes
the following cases based on exposure history, irrespective of their decisions:

| Case | Recorded exposure |
|---|---|
| MR-01 | Same run/content as an observed Round 1 test. |
| MR-02 | Same run/content as a Round 2 prompt example. |
| MR-03 | Individually discussed in the historical failure analysis's representative cases. |
| MR-04 | Individually annotated in the semantic development analysis. |
| MR-06 | Same content as an original-pack example and an observed Round 1 test. |
| MR-10 | Individually discussed in the Milestone 2 write-up. |
| MR-12 | Same output/content as an observed Round 1 test. |
| MR-13 | Individually discussed in the Milestone 2 write-up. |

The audit checks run IDs, output hashes and content hashes against rounds 1–4,
the original pack, individual development records and named case studies. Exact
paths and matched identities are in `review.json`. All cases belong to a corpus
already reviewed retrospectively: the seven candidates are not certified as a
wholly unseen benchmark. Semantic near-duplicates and unrecorded exposure are not
ruled out. The exclusion above is a proposed allocation for fresh validation,
not a deletion, relabeling or alteration of any original split.

## What remains before calibration

This file does not mark A5 complete or admit these labels to a live runner.
After human review, check current-rubric acknowledgment, actual assistance status,
source references and both human classes in the held-out test set. Compatible,
independently confirmed example and tuning labels are still needed for the
runner's three-split contract; do not move these original test cases to fill those
roles. Freeze and validate the combined packet before any budget-limited live
calibration. No provider calls, pricing updates or budget changes are part of this
offline preparation.
