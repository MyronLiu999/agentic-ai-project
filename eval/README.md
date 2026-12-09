# Final-project evaluation

This package starts Abraham's A1–A5 tasks in [PLAN_FINAL.md](../PLAN_FINAL.md).
The user authorized live evaluation with a **$5 cumulative cap**, shared across
A5 and the A4 pilot. `eval run` still refuses live backends; the separate
[live calibration command](labels/README.md#current-human-label-handoff-and-live-budget)
uses a persistent budget ledger. Agreement results and limitations are in
[the labeling evidence](labels/README.md). The integrated manifest contains **20 of
32** required golden launch variants, plus three other cases. There are 23 tasks:
12 routine, four unusual, four adversarial and three should-not-act. Twelve launch
variants still need Claudea's work. No release readiness follows from this coverage.
Scenario 20 and scenarios 28–32 belong in separate tests.

## Commands

The explicit live pilot command is:

```sh
.venv/bin/python scripts/with_env.py -m eval.pilot_live --arm a4-pilot-20261208
```

Commit and publish the fixed `eval/thresholds/pilot.yaml` before running it. This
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

The completeness command intentionally fails until all variants are present. The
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
  precision/recall, repeats within a request, and no-tool runs. Missing tool lists
  are rejected. Calls without request identity make the total repeat count unknown;
  the count of known scoped repeats is still available.
- Orphan reads require explicit `read_consumption` trace events. Without those
  events the result is **null**, even for unexpected reads outside the reference
  solution. Current agent telemetry does not emit them. The current contract is
  `{"type":"read_consumption","read_id":"call-a","consumers":["call-b"]}`:
  consumers are actual later tool-call IDs; an empty list explicitly marks an
  orphan. Extending this to typed intermediate/reply nodes is a handoff to Claudea,
  not a claim that current traces establish full dataflow.

Reports without a judge bundle are labeled `grounded_checks_only` and count
pending semantic judgments; validated bundles produce `grounded_and_judged`.
Reports always set `release_ready: false`. The launch checks establish structured facts,
preservation and ordering. Natural-language adequacy, unsupported claims, and
contradictions still need the separately validated judge where `judge_required`
is true. Correct numbers appearing in prose do not establish its whole meaning.

## Pilot and preregistration

[thresholds/pilot.yaml](thresholds/pilot.yaml) is a draft protocol, not an acceptance
file. A valid pilot must include at least five golden tasks, at least one launch
case, at least one should-not-act case, and three sweeps, with k fixed at ≤ 3.
Both scenario 2 variants remain **routine**, as the handout specifies. Do not
relabel the declined variant to meet the pilot requirement.

Once the authorized real pilot is collected and bound, its grounded-checks-only
report can size runs; the command rejects judged or unbound pilot reports:

```sh
.venv/bin/python -m eval size --pilot-report /path/to/pilot-report.json --target-tasks 32 --delta 0.10 --k 3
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
operational evidence are unverified. The acceptance file and model-change record
are drafts with undecided bars, counts, models and predictions. Real pilot spread,
human calibration, complete coverage and independent publication evidence remain
required. No draft is a preregistration or release decision.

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
release comparison or final-build sweep is claimed. Recompute with `eval report`;
ordinary run.py cannot resume bound paid arms.
