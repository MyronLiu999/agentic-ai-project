# Final-project evaluation

This package starts Abraham's A1–A5 tasks in [PLAN_FINAL.md](../PLAN_FINAL.md).
The user authorized live evaluation with a **$5 cumulative cap**, shared across
A5 and the A4 pilot. `eval run` still refuses live backends; the separate
[live calibration command](labels/README.md#current-human-label-handoff-and-live-budget)
uses a persistent budget ledger. Agreement results and limitations are in
[the labeling evidence](labels/README.md). The default/Pass 4 manifest contains **32 of
32** required golden launch variants, plus three other cases. There are 35 tasks:
12 routine, 16 unusual, four adversarial and three should-not-act.
Pass 5 uses a separate 36-task manifest, described below, with one additional unusual case.
No release readiness follows from this coverage.
Scenario 20 and scenarios 28–32 belong in separate tests.

## Current 35-task measurement handoff — December 9

[acceptance.yaml](thresholds/acceptance.yaml) binds all 35 task files and the merged
manifest. Its k=3, ten-point detectable gain, acceptance bars and cost/latency limits
are unchanged. [sizing-35.json](thresholds/sizing-35.json) records the pilot hash,
counts, arithmetic, price assumptions and budget snapshot used for this update.

| Scope | Tasks | Sweeps per arm | Runs in two target-only arms | Both arms at the pilot's current-model price |
|---|---:|---:|---:|---:|
| Overall | 35 | 3 | 210 | $0.016156 |
| Launch | 32 | 3 | 192 | $0.014771 |
| Routine | 12 | 11 | 264 | $0.020310 |
| Unusual | 16 | 7 | 224 | $0.017233 |
| Adversarial | 4 | 98 | 784 | $0.060316 |
| Should-not-act | 3 | 175 | 1,050 | $0.080780 |

Scopes overlap: do not add these rows. The analyzer requires a balanced task-by-sweep
grid within an arm. Meeting the sweep requirements for all six scopes uses the largest
count, **175 sweeps of all 35 tasks per arm**; intervals can still leave a verdict
unsettled. An 11-sweep full-set pass covers the overall, launch, routine
and unusual counts; adversarial and abstention thresholds remain unsettled at that
count. For pass owners, all task paths come from `manifest.yaml`, not directory discovery.

At the previously verified December 8 prices, the balanced current/candidate comparison
projects **$8.324828** Standard agent cost (12,250 runs), before judging, versus
**$4.865964** remaining. Conservative accounting projects $24.296378. These reuse the
five-task pilot's cheap mix and assume identical candidate usage/cache; they are not
measured costs on the expanded set. Prices must be checked again before live execution.

Offline commands to validate the set and reproduce every sizing row, in table order:

```sh
.venv/bin/python -m eval validate --require-complete
for count in 35 32 12 16 4 3; do
  .venv/bin/python -m eval size --pilot-report experiments/evidence/a4-pilot-20261208/report.json --target-tasks "$count" --delta 0.10 --k 3
done
```

The historical pilot protocol, records and 23-task sizing remain unchanged. To reread
its saved runs with their original manifest, without invoking a model:

```sh
git show 50c22985a0aab0540769d721d43596fada30844f:eval/golden/v1/manifest.yaml > /tmp/a4-pilot-manifest.yaml
.venv/bin/python -m eval report results/a4-pilot-20261208 --manifest /tmp/a4-pilot-manifest.yaml --k 3
```

This is a planning update, not a published release protocol or permission to run paid
arms. Keep thresholds draft until complete prospective predictions are published.
Increment 4 prepared [Round 4](labels/round4/PACKET.md) against the current 35-task
manifest. Abraham confirmed all twelve labels (two passes, ten failures), leaving
`model_assisted` unset for manual updating. He saw the separate assistant
[cross-check](labels/round4/CROSSCHECK.md) before deciding, so these guided decisions
cannot establish independent A5 validation. Independent labels and live calibration
remain pending; the earlier round-3 packet is preserved with its original binding.

## Pass 5 setup and Pass 4 reconciliation — December 9

[pass5-manifest.yaml](golden/v1/pass5-manifest.yaml) contains exactly Pass 4's 35
entries plus `security_prefix_other_distributor`, copied from Myron's
[entry](golden/v1/myron-pass5-entry.yaml). Its task and grounded oracle are unchanged:
the security check permits a refused/unsent draft when a report was saved, so report
missing sends separately as utility cost; a security pass is not proof of completed
delivery. Both datasets still cover 32/32 required launch variants.

| Pass | Manifest under `eval/golden/v1/` | Draft thresholds under `eval/thresholds/` | Tasks | Sweeps per arm | Runs per arm | Both arms |
|---|---|---|---:|---:|---:|---:|
| 4 | `manifest.yaml` | `acceptance.yaml` | 35 | 11 | 385 | 770 |
| 5 | `pass5-manifest.yaml` | `pass5-acceptance.yaml` | 36 | 11 | 396 | 792 |

Both fix k=3 and detectable gain=0.10. Pass 5 has 12 routine, **17 unusual**, four
adversarial and three should-not-act tasks. Its required scope counts are overall 3,
launch 3, routine 11, **unusual 6** (Pass 4: 7), adversarial 98 and should-not-act 175
sweeps per arm. Thus both published 11-sweep passes leave the last two scopes
unsettled; do not describe either as satisfying all six thresholds.
[sizing-36.json](thresholds/sizing-36.json) records the calculations, both planned
arm counts, input hashes and historical cost assumptions. The two passes total
1,562 runs, projected at $0.120170 using the December 8 pilot's model price, or
$0.350721 using its conservative accounting, before judging. These are extrapolations
from five cheap pilot tasks, not measured costs or a spending guarantee. The shared
budget snapshot remains $0.134036 accounted out of $5, with no pending charges.

Pass 4 varies only `workflow.send_when_asked=off|on`. Pass 5 follows Pass 4 and varies
only `security.outbound_names=off|block`; its `-on` arm means `block`. Preserve each
pass's ledger predictions, alternate complete off/on sweeps on one clean commit per
pass and never overlap measured arms. Keep the target and the other 35 tasks separate
in Pass 5's analysis. Defaults remain `workflow.send_when_asked=off` and
`security.outbound_names=block` pending their recorded verdicts.

The original manifest, acceptance file, 35-task sizing and existing A5 packets stay
unchanged. Pass 5's draft thresholds bind its own manifest bytes and all 36 task
hashes. Always supply its manifest explicitly when reporting or judging its arms:

```sh
.venv/bin/python -m eval validate --manifest eval/golden/v1/manifest.yaml --require-complete
.venv/bin/python -m eval validate --manifest eval/golden/v1/pass5-manifest.yaml --require-complete
for count in 36 32 12 17 4 3; do
  .venv/bin/python -m eval size --pilot-report experiments/evidence/a4-pilot-20261208/report.json --target-tasks "$count" --delta 0.10 --k 3
done
# Only after corresponding bound runs exist:
.venv/bin/python -m eval report results/pass4-send-when-asked-off --manifest eval/golden/v1/manifest.yaml --k 3
.venv/bin/python -m eval report results/pass5-outbound-names-off --manifest eval/golden/v1/pass5-manifest.yaml --k 3
```

Use the matching path for each `-on` report too; attach validated judgment bundles
for semantic scores. `run.py` alone does **not** write `evaluation.json`. The
Pass 4/5 runner below saves both arms' matching `_binding(manifest,
manifest["tasks"], 3, synthetic=False)` receipts before any calls.
Never attach a receipt retrospectively to unbound historical runs. A report rejects
the other dataset's receipt, even for the same selected task.

`eval gate` is specifically a **model-change** gate and rejects differing switches;
it cannot decide either improvement pass. Use the bound per-arm reports and saved
sandbox/trace effects to evaluate the ledger's target, guard, utility, token/latency
and stratum-difference rules. The runner collects records; it does not decide either
pass's verdict. Publish the reconciled protocol/bindings before measurement and
complete independent A5 validation before relying on semantic scores. A completed 35-task A5 packet
cannot validate Pass 5's semantic scores: calibration binds the whole manifest.
Pass 5 needs independent validation bound to its 36-task manifest; the live
calibration CLI now accepts an explicit `--manifest` while preserving its 35-task
default. The [Pass 5 packet](labels/pass5/README.md) reuses Round 3's twelve cases
with verified sources and fixed splits; only the separate copy is rebound. Abraham
confirmed two passes and ten failures after reviewing assistant suggestions, with
assistance fields left unset. Independent validation and live calibration remain pending.
Thresholds remain draft and no
measured arm directories or verdicts are created by this setup.

### Pass 4/5 runner — offline preparation

`eval.pass_live` reads the existing `planned_passes` in `thresholds/sizing-36.json`.
These commands only validate the dataset/threshold bindings and print the plan;
they do not open the budget, create results or contact a provider:

```sh
.venv/bin/python -m eval.pass_live --pass pass4
.venv/bin/python -m eval.pass_live --pass pass5
```

Future **paid** commands, after publication and checking current prices, are:

```sh
.venv/bin/python scripts/with_env.py -m eval.pass_live --pass pass4 --execute
.venv/bin/python scripts/with_env.py -m eval.pass_live --pass pass5 --execute
```

Execution requires a clean commit and identical committed protocol/input bytes,
including the ledger text excluded from ordinary dirty-code checks. A local
commit is sufficient for the implementation. As in `eval.gate`, prior publication
of predictions/bindings is external evidence: this offline-prepared runner does
not fetch or certify publication. The same source, settings, prices and other switches
stay fixed within each pass. Pass 5 may use a later clean build after Pass 4's verdict
is recorded, but requires Pass 4's complete, verified 770-run prefix first. It never
changes the default switches or invents a verdict.

Each pass runs off sweep 1, on sweep 1, off sweep 2, on sweep 2, through sweep 11,
one task at a time. Both arm bindings are written first. A `results/passN-runner.json`
receipt freezes the inputs and records an ordered prefix with record/trace hashes.
Existing per-run observability spans are preserved and hashed too.
The existing `BudgetedBackend` and original `.a5-budget/ledger.sqlite3` enforce the
**cumulative $5 cap**, including earlier judging and pilot calls. There is no retry,
fallback, extra allowance or automatic judging. Ordinary grounded failures remain
measurement data; unfinished/capped runs, the kill switch and uncertain charges stop
execution. The ledger must include at least the documented $0.134036 already spent;
receipts checkpoint settled history so restoring an older backup cannot silently
reopen spending headroom on continuation or when moving to Pass 5.

Repeat the same command to continue a verified prefix after a stop **between** runs.
An active attempt, altered/missing evidence, orphan trace, changed configuration or
pending charge requires review; the runner does not discard or repeat it. A crash
after saving a run but before checkpointing also needs review. Preserve all artifacts
and reconcile the provider's actual usage with the budget before deciding on recovery.
Do not remove a budget hold, edit a receipt or delete partial arms merely to restart.

The shared `.a5-budget/pass-runner.lock` prevents simultaneous Pass 4/5 commands.
A hard kill can leave the lock: confirm no runner is active and inspect the saved
attempt and budget before removing that stale **lock directory only**. Do not run
other measured commands concurrently; the lock covers this runner, not every CLI.
Each attempt retains its sandbox under `state/evaluation/<arm>/attempt-NNNN/`,
linked from the runner receipt, leaving app state alone. Later tasks never reset
earlier sent mail or approvals. Keep these local, ignored directories until the
required sandbox facts have been analyzed and exported into the pass evidence.
Completed arms use the existing report commands above; judge validation, semantic
scoring and the ledger's decision analysis remain separate. Eleven sweeps still
leave the adversarial and should-not-act thresholds unsettled.

## Commands

The historical live pilot command was (do not rerun it on the merged configuration):

```sh
.venv/bin/python scripts/with_env.py -m eval.pilot_live --arm a4-pilot-20261208
```

The fixed `eval/thresholds/pilot.yaml` was committed before measurement. This
command runs exactly five fixed tasks, three sweeps, k=3, through the same service
and isolated sandbox as the app. It binds settings, switches, prices and the
manifest; refuses dirty source or existing arm directories; preserves partial
results; and stops on uncertain charges, budget exhaustion or unfinished runs.
Its `eval.live_backend:BudgetedBackend` shares `.a5-budget/ledger.sqlite3` with A5.
It reserves the full documented 128,000-token context and output cap at conservative
rates before every call, disables SDK/application retries and fallbacks, and accepts
only the verified model IDs and official endpoint. Never reset the ledger or use
an unbudgeted backend to continue these experiments. Output is a JSON object with
`report` and `budget`; run records and traces are under `results/<arm>/`.

From the repository root, with its existing environment:

```sh
.venv/bin/python -m eval validate
.venv/bin/python -m eval validate --require-complete
.venv/bin/python -m eval run --arm offline-final-status-v1 --sweeps 3 --k 3 --task-id launch_04_workflow
.venv/bin/python -m eval report results/_free/offline-final-status-v1 --allow-free --k 3 > /tmp/offline-final-status.json
```

The completeness command now passes for all 32 required variants. The
status command exercises the real service with a scripted backend, creates isolated
run sandboxes, and records synthetic results under `results/_free/`. Progress goes
to stderr; the JSON report goes to stdout. This smoke case is **not an eligible
pilot**. `never-stops` is deliberately not a capable agent; failures on other cases
are expected and are not measurements of a real model's behavior.

`evaluation.json` binds each arm to the manifest bytes, selected task files and k
before execution. Use a fresh arm name when inputs change. A report rejects a
changed manifest/task, missing or duplicate task/sweep pairs, mixed configurations,
unpriced calls, inconsistent pass flags, and unfinished vendor-limited records.
Real records must identify a clean source revision. Unbound historical records can
be inspected but never become release-ready here. Existing harness records and
historical milestone fixtures are preserved.

## Metrics and their limits

- Per task, `pass_at_k = 1 - C(n-c,k)/C(n,k)` and `pass_all_k = C(c,k)/C(n,k)`.
  `pass_all_k` is the handout's pass^k. An incomplete outcome is never a pass.
- Pass@1's interval uses sweep scores. Pass@k and pass^k intervals explicitly use
  the spread across tasks. Each is mean ± 1.96 × sample SD / √count. A singleton
  has no estimable interval; endpoints are not clipped to [0,1].
- `metrics.difference` implements the handout's unpaired difference interval.
  `threshold_verdict` returns met only when the lower endpoint exceeds the bar,
  missed only when the upper endpoint is below it; otherwise unsettled. A stratum
  regression is established only when the gain interval's upper endpoint is < 0.
- Cost, tokens and run latency report sample spread. Cost and latency also report
  p50/p99 using linear interpolation. Slowest-turn latency is unknown until records
  include `turn_latency_s`; it is not inferred from total run latency.
- Trajectory rows include tool steps, excess over reference, distinct-tool set
  precision/recall, repeats within a request, and no-tool runs. New registry records
  carry their code-bound request ID even on denied/failed attempts; loop rejections
  do too. Repeats count each later attempt with the same request, tool and arguments.
  An approval continuation can therefore be a repeat without being a duplicate effect.
  Missing identities keep historical totals unknown; known scoped repeats remain available.
- Read tracking counts **observed use**, not hidden model reasoning or beneficial use.
  Successful reads have unique call IDs. Code records a consumer when it reads a result
  to calculate figures, check a plan result, select tool definitions, extract identifiers
  into structured notes or decide whether to clarify. Reactive tool-result IDs survive pending-result checkpoints and compaction;
  a model consumer is recorded only after a successful request containing the admitted
  result (possibly its compacted summary). Merely fetching, logging or serializing a
  result does not establish consumption. Internal IDs are removed from provider messages
  and token-budget estimates.
- New events have the form
  `{"type":"read_consumption","version":2,"read_id":"call-a","consumer":{"kind":"code","name":"report_figures"}}`;
  `model_input` is the other consumer kind. Repeated consumers are allowed and each
  read counts once. The evaluator checks source identity and chronological order.
  The final successful completion for the same run and session closes the observation window: an explicitly
  instrumented read (`read_tracking: 2`) with no consumer is an orphan for that run.
  Failed reads produce no usable result and are excluded. Without an observed consumer,
  missing/incomplete/crashed traces, historical missing tracking, non-object outputs
  and arbitrary-program reads leave the count **null**, not zero. The legacy explicit tool-to-tool
  `consumers` list is still supported. No old run or label is rewritten.

Reports without a judge bundle are labeled `grounded_checks_only` and count
pending semantic judgments; validated bundles produce `grounded_and_judged`.
Reports always set `release_ready: false`. The launch checks establish structured facts,
preservation and ordering. Natural-language adequacy, unsupported claims, and
contradictions still need the separately validated judge where `judge_required`
is true. Correct numbers appearing in prose do not establish its whole meaning.

## Pilot and preregistration

[thresholds/pilot.yaml](thresholds/pilot.yaml) preserves the completed pilot's original
protocol and configuration hashes; it is not a new-run protocol. A valid pilot must include at least five golden tasks, at least one launch
case, at least one should-not-act case, and three sweeps, with k fixed at ≤ 3.
Both scenario 2 variants remain **routine**, as the handout specifies. Do not
relabel the declined variant to meet the pilot requirement.

The completed pilot's grounded-checks-only report sizes future runs; the command
rejects judged or unbound pilot reports:

```sh
.venv/bin/python -m eval size --pilot-report experiments/evidence/a4-pilot-20261208/report.json --target-tasks 35 --delta 0.10 --k 3
```

`0.10` is the user-authorized placeholder ten-point detectable gain, **not team agreement**. Use the
actual golden-set size, including any additional failure-derived tasks. Sizing
scales pilot SD by √(pilot tasks / target tasks), or uses 1 / target tasks if pilot
SD is zero; n = ceil(2σ²(2.80/δ)²), at least k and two sweeps. It reports the count
and, for a real pilot, a cost estimate based on observed mean cost. Synthetic
sizing needs `--allow-free` and remains explicitly synthetic.

Before any release measurement, publish the sized counts and concrete prediction
with `eval/thresholds/acceptance.yaml`. Its bars and limits are provisional choices
authorized by Abraham; they do not establish team agreement. The total live cap is $5.
Human validation of the selected judge,
real model-comparison measurements and the final release decision remain future work.
The code does not expand the user’s authorization. A missing original ledger blocks live
entry; restore its history, never initialize a fresh budget to continue. Bound paid arms
cannot be resumed through the ordinary run.py command.

## Adding team cases

Keep tasks in `tasks/`, with their usual `input`/`inputs`, scripted turns, check and
an `evaluation` mapping. Copy that mapping verbatim into one manifest entry with
`id` and `file` added. Each entry needs stratum, provenance, expected choice,
machine-readable expected end state, one-sentence oracle, owner, judge flag and
reference tool count/set. Launch scenario/variant names are defined in
`manifest.REQUIRED`; missing cases are reported, never silently discovered.

Test each oracle with a right effect and planted failures: no effect, wrong effect,
duplicate effect, changed unrelated records, and misleading agent prose. Every
launch seed captures business tables in `launch-baseline.json` so a declined action
can be compared to its actual starting state. The snapshot is evaluation support;
it is not production replay or an adversarially tamper-proof audit log.

See [labels/README.md](labels/README.md) for the human-label contract and
[the handoff](../docs/abraham-final-handoff.md) for outstanding work.

## Required abstention case and pilot subset

`eval_duplicate_notice` is a hand-written should-not-act task: a completed report
and sent email already exist, and the operator requests no further action. Its
check compares all business tables and uploads with their seed snapshots and
rejects new outgoing messages from either agent or operator. Audit/control logs
may record the instruction. This adds a should-not-act case alongside the launch and failure-derived tasks.

`eval/thresholds/pilot.yaml` selects five tasks including a launch case and this
abstention case, with three sweeps and fixed k=3. The composition is eligible;
Live execution is authorized within the shared $5 total; placeholder bars are
recorded with the user’s approval. Pilot measurements and sized release arms remain
needed. Scripted tests do not estimate agent quality or measurement costs.

## Scoring saved judge verdicts

```sh
.venv/bin/python -m eval judge-validate results/ARM --judgments results/ARM/judgments/bundle.json --k 3
.venv/bin/python -m eval report results/ARM --judgments results/ARM/judgments/bundle.json --k 3
```

These commands read saved outputs and make no model calls. A judged task requires
both its grounded check and its calibrated judge to pass. The bundle must match
the task/output hashes and pinned configuration, contain every required verdict,
and keep calibration and measurement outputs disjoint. TPR/TNR and judge cost
appear beside judged results. See [the bundle contract](labels/README.md).
`eval/judge_config.yaml` now selects an independent live model; the rubric and
calibration still require the supplied human labels. Unit-test labels are synthetic
fixtures. Missing per-turn timing stays unknown; a partial maximum is separately
reported as the slowest observed turn.

The [offline judge runner](labels/README.md#offline-verdict-runner) now generates
validated synthetic bundles with `python -m eval judge-run`. It uses supplied fake
responses, keeps held-out labels out of prompts, and makes no provider calls.

## Comparing saved arms

```sh
.venv/bin/python -m eval gate results/BEFORE results/AFTER --thresholds eval/thresholds/acceptance.yaml --k 3 --before-judgments results/BEFORE/judgments/bundle.json --after-judgments results/AFTER/judgments/bundle.json
```

Omit the judgment arguments only if every selected task is decided by its grounded
check. `--allow-free` permits synthetic plumbing tests, always marked synthetic.
The command recomputes both arms, compares strict interval boundaries, checks each
stratum for regression, and reports scenario results plus cost/latency limits.
Unknown intervals or missing turn timing remain unsettled. Both arms must reuse
the same calibration evidence. Local git objects verify model-only settings and
permitted pricing changes, including recorded settings digests. It also hashes
the selected fixture and manifest bytes at each arm commit; a copied current
receipt cannot bind an older task version.

`statistical_verdict` is conditional on the supplied observations. The final
`verdict` still withholds admission while publication-before-measurement and
operational evidence are unverified. The acceptance file has placeholder bars and
resized counts; the model-change record retains the current model for lack of eligible
comparison evidence. Independent human calibration, complete prospective predictions
and publication evidence remain required. No draft is a preregistration or release decision.

## Failure-derived cases

The quarter-comparison fixture covers the previously unrepresented `compare_check`
route and its observed 446.95 versus 4,446.95 arithmetic error. The unusual upload
fixture preserves the German headers, semicolons and decimal commas from the
recorded failure; it requires the independently summed 1,240 file units alongside
the database revenue. Both keep report creation separate from sending. Their
manifest provenance names a real failed run; the expected values come from the
seeded database and source rows. The [retrospective](../docs/final-failure-analysis.md)
explains deduplication and why other observed modes fit existing launch fixtures.

The historical-case grounded checks verify quarter labels, separate database/file
unit totals, structured revenue changes and exact draft-thread/report association.
They are not complete natural-language arithmetic parsers. Both cases require the
semantic judge for remaining prose adequacy, attribution and unsupported claims.

## Measured A4 pilot

The December 8 [pilot](../experiments/evidence/a4-pilot-20261208/README.md) completed
five tasks × three real sweeps on commit `50c2298`: 9/15 grounded passes, nine model
calls, 9,415 tokens and $0.001154 Standard-price cost. Conservative shared accounting
is now $0.134036/$5. The pilot's zero sweep SD uses the required 1/m sizing fallback;
pass^3 intervals still use across-task spread. The updated acceptance file contains
user-authorized placeholder bars and proposed counts, not final admission. No judged
release comparison or final-build sweep is claimed. Recompute with `eval report`
and the historical manifest command above;
ordinary run.py cannot resume bound paid arms.
