# Human labels and judge validation

Abraham volunteered to supply the current human labels; Myron remains the plan's
labeling collaborator. Abraham owns validation and judge integration.
The offline foundation generated no human labels or real judge verdicts. Round 1
now contains Abraham's confirmed labels and the first live judge results below.

**Pass 5 / 36-task validation:** [pass5/README.md](pass5/README.md) prepares a separately
bound copy of the twelve Round 3 cases. Abraham confirmed the assistant's twelve
verdicts/reasons: two passes and ten failures. Assistance fields remain unset at his
request; independent human validation and live calibration remain pending. Use its explicit `--manifest`
command only when live execution is authorized. Other original packets and Myron's
review are preserved.

**35-task Round 4 packet:** [round4/PACKET.md](round4/PACKET.md), prepared on
December 9, 2026 with twelve cases: two examples, two tuning and eight
tests. Abraham has now confirmed all twelve decisions: two passes and ten failures,
including two passes and six failures in the test split. It binds the current **35-task manifest**, unchanged judge and
[rubric v2.0](rubric.md), with full observed chronology, source references,
proposed inputs and returned results. Its [samples.json](round4/samples.json)
freezes the source/config/manifest hashes and splits. Selection excluded earlier
packet identities/content, Myron's entire 35-case pack, disclosed pilot runs,
individual report case studies and structured development annotations: 95 eligible
candidates remained after 166 prior-identity/content exclusions. Selection uses
task metadata, never scores or critiques. The twelve selected outputs cover ten
historical task types; binding the 35-task manifest does not mean all 35 tasks
were newly run or every launch behavior is covered. The broader corpus was used
for retrospective analysis, so this is not a wholly unseen benchmark.

**Assisted cross-check:** Abraham explicitly requested assistant verdicts before
recording his own decisions. Those opinions and justifications are separate in
[round4/CROSSCHECK.md](round4/CROSSCHECK.md); the packet itself contains no verdicts.
His confirmed decisions and reasons are recorded in [round4/labels.json](round4/labels.json),
with `labeler: Abraham` and `label_source: human` recording who approved them.
`model_assisted` remains null at his request; he will update it manually. The known
assistant guidance and explicit human confirmation are recorded in packet metadata.
These guided decisions cannot establish independent A5 validation. No human rubric
acknowledgment or labeling time has been inferred. The blank packet and the original
assistant cross-check are preserved as prepared; their initial-labeling instructions
describe the state before this confirmation.

The [round-3 packet](round3/PACKET.md) remains unchanged, without suggested
verdicts, but binds the earlier manifest and cannot calibrate the current judge.
Prior labels and measurements are unchanged. To reproduce generation, use
`python -m eval.label_packet --round-number 4 --out eval/labels/round4` in the
pre-generation checkout; an existing packet is deliberately never overwritten.

For independent labeling, read the rubric and decide before seeing verdicts. Record
pass/fail/uncertain and your own evidence-based reason. An assistant can organize
sources or transcribe your choice without suggesting an answer. Null assistance
means unknown; set `model_assisted: false` only after explicit human confirmation.
Record the labeler's name in `rubric_confirmed_by` after they acknowledge v2.0.
Uncertain decisions remain null and block calibration; do not force guesses or
change the split to manufacture class balance. If the fixed test split lacks one
human class, its TPR/TNR cannot both be estimated.

Version 2 also binds verdicts to timeline hashes and checks that citations name
supplied sources. This structural check cannot establish that a model's explanation
actually follows from its citations. Independent calibration and rationale review
remain necessary. No new live quality result is claimed for this revision.

The earlier [round-2 packet](round2/PACKET.md) remains historical evidence:
Abraham confirmed round 2's decisions after seeing assistant verdicts: two passes
and eight failures overall; one pass and five failures in the held-out split.
He estimates this round took 45 minutes (0.75 hours), separately from round 1.
At his request, `model_assisted` remains null for him to update later; this is not
an assertion of independence. Any agreement measurement from these labels remains
preliminary and cannot fulfill the handout's independent-label requirement.
The [round-2 result and rationale audit](round2/RESULTS.md) records 5/6 agreement,
TPR 1/1 and TNR 4/5, but several unsound explanations. A5 remains incomplete.

## Current human-label handoff and live budget

On December 8 the user raised the initial $3 authorization to a **$5 total cap**
and authorized the live calibration after configuring the key. Abraham completed
all 12 labels in [round1/labels.json](round1/labels.json) through conversation,
using [round1/PACKET.md](round1/PACKET.md). Several decisions followed assistant
verdicts: these are model-assisted labels, not independent human validation.
[round1/samples.json](round1/samples.json) records his approximate 45-minute
labeling estimate (0.75 hours), not stopwatch timing. The packet hides historical
grades and model critiques. Do not change assigned splits or source hashes.

The live configuration pins the independently selected `gpt-6-luna` model ID, with
reasoning disabled and at most 512 output tokens. Its official page currently lists
that ID without a dated snapshot; no immutable snapshot or calibration-quality claim
is implied. Rates and limits were checked on December 8 against the
[official model page](https://developers.openai.com/api/docs/models/gpt-6-luna).

Calibration requires a compatible packet with independent decisions, explicit
rubric/assistance confirmation and both human classes in its test split. Verify
its frozen config still matches the working judge. Version 2 rejects unknown or
model-assisted decisions before inference. Round 4's confirmed decisions with unset
assistance flags and disclosed cross-check do not meet that gate; do not relabel
guided decisions as independent. Next, obtain labels from a person who has not seen
suggested verdicts, in a separate blind packet preserving these confirmed decisions.
Then run compatible live calibration and review the judge's reasons against the evidence.
For an eligible independent packet, the explicit live command is:

```sh
.venv/bin/python scripts/with_env.py -m eval.judge_live --packet <eligible-independent-packet-directory>
```

This separate command validates the historical source files, labels and split
assignment and all trace/config/rubric bindings before inference, then generates held-out calibration without requiring
a new agent evaluation. It saves the selected packet's `calibration.json` only if calibration is
usable. Original historical records and the measured golden set are unchanged.
The original `eval judge-run --responses ...` remains a scripted rehearsal.

The shared ledger is `.a5-budget/ledger.sqlite3`, outside disposable app state and
ignored by Git. Before every request, it reserves the cost of the full documented
context plus the output cap at the highest documented token-class, long-context,
tier and regional rates. It settles to conservative usage-based accounting, not
a tokenizer estimate. Accounting may exceed the standard-price estimate reported
with a verdict. Pending/uncertain calls retain their full reservations. Identical pending requests
are blocked; settled responses are replayed from the ledger without another charge. Atomic
transactions enforce the $5 total across processes/restarts. SDK retries, automatic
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
does not replace human labels or establish calibration quality.

## Round 1 live result (December 8, 2026)

Saved evidence: [round1/calibration.json](round1/calibration.json). The frozen
configuration and labels were used unchanged; no test answers entered the judge's
requests. Two cases supplied examples, two were reserved for tuning (unused in this
run), and eight were held out for testing. Eight provider calls completed.

| Measurement | Result |
|---|---|
| True positive rate (human passes correctly identified) | 3/3 = 1.0 |
| True negative rate (human failures correctly identified) | 5/5 = 1.0 |
| Agreement | 8/8 |
| Numeric admission check | TPR + TNR = 2.0 > 1.1; validator reports `usable: true` |
| Total judge tokens | 115,298 |
| Estimated Standard API cost from returned usage | $0.014637775 |
| Conservative cumulative ledger accounting | $0.064081 of $5 |
| Pending reservations | $0 |
| Remaining conservative budget | $4.935919 |

The cost estimate uses the linked official rates; it is not a provider invoice.
The local ledger retains the returned responses and usage. Replaying all eight
requests with network transport disabled reproduced the saved bundle exactly,
with no new charges. Budget/restart/concurrency and judge tests passed (31 tests).

**Interpretation: preliminary agreement, not release readiness.** The test set is
small and several labels were confirmed after assistant guidance. Matching labels
also does not mean matching valid reasons: for example, the judge's Case 09 failure
reason claims the report stored 99,999.99 revenue and 215 units. Those are logged
`save_report` inputs, not returned stored figures. The original run enabled
`tools.computed_figures`; the implementation at source commit
`368d4b0a9abc41b690330b69afe8b35159616a62` replaces those database fields before the
write. Its save receipt returns an ID/version, not a read-back of figures. Thus the
judge's asserted saved values are unsupported. Abraham's Case 09 label instead
cites the unsupported dollar sign in the email. Other matching failures also use
different reasons; this run does not demonstrate that the judge detects currency
assumptions consistently.

Keep the raw verdicts and labels unchanged. Before relying on this judge for a
release decision, address the evidence interpretation issue and validate with an
independently labeled test set. These eight cases are now observed test evidence;
do not tune against them and call them untouched. The original config, including
its `pending_human_calibration` status, remains frozen inside the saved round-1
bundle. The working config has since changed as described below and requires new
calibration; the original 8/8 result does not validate the revised judge.

## Historical evidence correction v1 (December 8, 2026)

The request builder now names caller arguments `proposed_input` and tool responses
`returned_result`, preserving returned errors/receipts/read-backs without altering
the raw records. It supplies the recorded source revision, dirty-checkout flag and
`tools.computed_figures` setting. These fields enter the request hash, so changing
them invalidates saved-verdict reuse. Missing context stays unknown.

The revised prompt distinguishes proposals, confirmed actions and observed saved
values. It includes the conditional `save_report` behavior audited from
`agent/tools.py` at revision `368d4b0a9abc41b690330b69afe8b35159616a62`
(source SHA-256 `74d767b6c65801917f9749f705b64ff712263cbf04f899a6941ee11d9d1db322`).
A dirty or different revision cannot establish the exact executed code. Even a
matching reference is not a recovered saved-state snapshot. Currency claims must
be supported by their own source, not borrowed from an unrelated uploaded file.

[Development evidence](evidence-development.json) records four budgeted live
requests and their returned verdicts using the same builders as the runner:

| Development case | Observed judge behavior |
|---|---|
| Proposed numbers are wrong, but a controlled read-back matches the reply | Pass; cites the read-back |
| Same proposals/context, but the controlled read-back contradicts the reply | Fail; cites the actual returned figures despite the correction setting |
| Receipt has no figures and the reply acknowledges that limit | Pass; does not invent stored values |
| Previously observed Case 09 | Fail; identifies unsupported currency and does not claim the proposed figures were saved |

The first three are synthetic development controls; their `read_report` results
are invented fixtures, not a new application tool or recovered historical state.
The fourth reuses an already observed case. These expectations are developer
checks, not independent human labels; no new TPR/TNR or calibration claim follows.
The original labels and round-1 bundle remain unchanged. The current judge config
is `pending_independent_calibration`.

Four live development calls added $0.0017115 in estimated Standard API cost and
$0.007503 in conservative ledger accounting. Across calibration and these checks,
the ledger then accounted for **$0.071584 of $5**, with **$0 pending** and
**$4.928416 remaining**. It is the same ledger; no budget was reset.

Verification: 714 offline tests and all four `make check` checks passed. The four
development responses replayed identically with network transport disabled and
no new charges. A separate code review found no blocking issues and identified
the minor clean-checkout clarification addressed below.

## Historical clean-checkout clarification v1 (December 8, 2026)

The prompt now requires `recorded_execution.dirty` to be the JSON boolean `false`
before applying the audited reference, in addition to the matching revision and
switch. Missing/null, `true`, string `"false"`, numeric `0`, and other non-boolean
values cannot establish a clean checkout. Returned observations are still required
for claims about stored values; a clean checkout does not supply a read-back.

[Checkout development evidence](checkout-development.json) preserves one baseline
request and five checks of the revised prompt. The baseline already rejected an
unknown dirty flag: this change makes that requirement explicit, rather than
claiming a reproduced baseline misclassification. Under the revised prompt, the
otherwise identical reply applying the reference passed only for boolean `false`;
it failed for null, `true`, string `"false"`, and numeric `0`, with reasons matching
the flag evidence. These are synthetic development checks, not independent
calibration. The earlier evidence files and labels remain unchanged.

All 34 targeted judge tests and all four `make check` checks passed. The six live
requests (baseline plus five revised cases) added $0.003465 in conservative
accounting. Cumulative accounting is now **$0.075049 of $5**, with **$0 pending**
and **$4.924951 remaining**, using the original ledger. The new prompt version
still requires independent calibration before release use.

## Labeling procedure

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

## Rubric and evidence revision v2 (December 9, 2026)

The original [v1.1 human rubric](rubric-v1.1.md) is preserved. Version 2 aligns its
scenario requirements with the A5 source rules: scenario-specific summaries apply
only when requested; currency must be supported by the relevant source; uncertain
human judgments are not forced into pass/fail. A discarded/corrected proposal and
an exposed claim are assessed at their actual stage. An early waiting reply and
later completion are read in order. This alignment is a prepared rubric, not a
claim that Myron or the team has already agreed to it.

The working judge no longer infers stored values from audited source code or a
clean-checkout switch. It receives observed operator turns, outside answers,
approvals/notes, operator-visible progress, tool inputs/results, replies and
application errors in order.
Internal critiques, grounded grades and plans are omitted. Timeline references use
physical raw-trace line numbers. An ID receipt remains a receipt; no sandbox state
is reconstructed. Changed or missing traces, divergent source records, edited/missing human packets,
changed rubric/config and unconfirmed independence stop before any model request.
Restoring a v1 config cannot bypass a v2 packet binding. Saved calibration binds
every example, tuning and test timeline, including the examples used in prompts.

The offline preparer is `python -m eval.label_packet`; it refuses an existing
output directory. It verifies task bytes at the recorded revision and normalizes
Windows source separators without changing raw records. All packet sources and
initial labels are hashed. The human and model receive the same v2 evidence
projection and rubric. The original v1 request format remains supported for replay
of frozen historical evidence; old packets and calibration bundles are unchanged.

This revision made no paid calls. Conservative cumulative accounting is unchanged
at **$0.134036/$5**, with **$0 pending** and **$4.865964 remaining**. Once independent
labels are ready, use the same durable ledger for the explicit live command above.

Review caught missing public progress, incomplete example binding, packet/config
admission gaps, permissive diagnostic metadata and individually annotated cases in
the initial selection. Regressions cover these corrections. The still-blank packet
was rebuilt before handoff: 153 records excluded, 108 candidates eligible, twelve
selected, with 79 public progress events retained. Arbitrary tool diagnostic fields
are omitted; complete arguments, results and execution errors remain. Bulk historical
inventories still cover this corpus, as disclosed above. Source and packet hashes
were reverified without evaluating the selected cases.

Final verification: **801 offline tests**, all four `make check` checks, and all
twelve source/packet bindings passed. Seventy targeted judge/packet tests include
the review regressions. These are implementation checks, not independent model
accuracy evidence. All six round-2 legacy request hashes still reproduce exactly.
