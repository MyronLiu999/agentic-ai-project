# Final-project evaluation

Use the 36-task [Pass 5 manifest](golden/v1/pass5-manifest.yaml) for new final
measurements. It includes all 32 launch variants plus four additional cases, in
four strata: routine 12, unusual 17, adversarial 4 and should-not-act 3. The default
[Pass 4 manifest](golden/v1/manifest.yaml) remains frozen at 35 tasks for reproducing
that experiment. Scenario 20 and security scenarios 28–32 use their dedicated tests.

No team shared budget ledger is required. Live commands use the official configured
provider, record actual served models and usage, and disable automatic retries.
The application retains its per-session spend/token caps. The experiment
[LEDGER.md](../experiments/LEDGER.md) remains the record of predictions and results.

## Validate and inspect offline

```sh
python -m eval validate --manifest eval/golden/v1/pass5-manifest.yaml --require-complete
python -m scripts.record_scenario --list
python -m eval.pass_live --pass pass4
python -m eval.pass_live --pass pass5
```

These commands make no provider calls. `eval run` is also restricted to explicitly
free scripted backends; synthetic outputs cannot be relabeled as live evidence.
The [recording guide](../docs/recording.md) covers per-take sandboxes and code demos.

## Existing measurements

Pass 4 collected 770 attempts; Pass 5 collected 792. All raw records, traces and spans
remain under their original `results/pass4-*` and `results/pass5-*` arms. Completed
collector receipts bind exact source, configuration, dataset and file hashes. Reading
committed evidence does not require ignored local sandbox folders; resuming an active
collection does require its original sandbox. Existing runs are never silently retried.

Derived reports and decision measures are in
[pass4-final](../experiments/evidence/pass4-final/) and
[pass5-final](../experiments/evidence/pass5-final/). Their historical judge versions
remain frozen. Eighteen provider-timeout attempts have incomplete cost/usage; the
reports expose observed subtotals and leave full totals unknown. The original judge
also has [24 flagged explanations](../experiments/evidence/final-judge-rationale-review.json).
Do not silently replace those historical scores with a newer judge.

Pass 4 retains `workflow.send_when_asked=off`; Pass 5 retains
`security.outbound_names=block`. The first decision is limited by an unestablished
token condition; the second records both reduced leakage and missing-send utility.
See [launch.md](../docs/launch.md) for the current no-go and remaining evidence.

## Current semantic judge

Use [labels/release](labels/release/), the unchanged shared rubric 2.0 and the current
`judge_config.yaml`. Strict structured output restricts defect codes and citations
to the evidence. The fixed validation has 7/8 agreement, TPR .50 and TNR 1.00. The
small familiar corpus is not a new unseen holdout. Editable verdicts and provenance
are separate; missing provenance never establishes independence.

```sh
python scripts/with_env.py -m eval.judge_live \
  --packet eval/labels/release --manifest eval/golden/v1/pass5-manifest.yaml \
  --record results/ARM/RUN.json --out results/judgments/RUN.json
```

Measured mode reuses the committed frozen calibration and checks its exact requests,
labels, rubric, source timelines and configuration. `.eval-cache/judge/` retains new
response evidence for resume. Valid completed judgments are immutable. A failed or
malformed attempt may be explicitly retried with `--retry-request SHA256`, preserving
the old response. Interrupted dispatch or failed receipt writes retain a lock for
review. No global financial lock blocks another unrelated request.

Grounded checks and semantic judgments are separate. Combined success requires both.
For every factual claim, use its own source: uploaded quantities, request-scoped query
results or an actual observed action. A proposed tool argument or an ID-only receipt
is not a read-back of stored values. Only example labels enter judge requests.

## Remaining prospective measurements

The [model comparison](../experiments/releases/0001-model-change.md),
[earlier-pass rerun](../experiments/releases/0002-computed-figures-rerun.md), and
[final sweep](../experiments/releases/0003-final-sweeps.md) have bound YAML protocols.
They must be published before their new arms run. The current-model arm requires the
pinned `gpt-4o-mini-2024-07-18` setting; candidate arms require `gpt-4o-2024-11-20`.
Keep model-only arm commits separate from all other code/configuration changes.

```sh
# Preview after selecting the matching committed model setting:
python -m eval.pass_live --protocol eval/thresholds/model-release.yaml --arm current

# Explicit paid collection, only after publication:
python scripts/with_env.py -m eval.pass_live \
  --protocol eval/thresholds/model-release.yaml --arm current --execute
```

The collector freezes inputs before starting, preserves an exact completed prefix,
and refuses changed source, orphan traces, existing unbound arms and reused sandbox
paths. `state/evaluation/pass-runner.lock` prevents concurrent collectors. An interrupted
attempt needs review; `--retain-failed-run RUN --review-reason TEXT` records the actual
failed attempt without substituting a new run or hiding its effects/unknown usage.

The unchanged provisional bars are pass^3 .80 overall/launch/routine, .70 unusual and
.90 adversarial/should-not-act, cost P99 $0.10 and maximum turn latency 60 seconds.
The user authorized these placeholders; team agreement is not asserted. With k=3,
δ=.10 and the zero-spread 1/m fallback, the largest sizing is 175 sweeps per arm:
6,300 runs on 36 tasks. Eleven sweeps in Passes 4/5 do not establish the adversarial
or abstention acceptance bars. Repetition cannot compensate for missing task types.

For n attempts and c passes on a task, pass@k = 1−C(n−c,k)/C(n,k), and
pass^k = C(c,k)/C(n,k). Intervals use the stated sweep or task sampling unit, remain
unclipped and retain uncertainty. A lower bound must clear its reliability bar;
a negative stratum difference cannot be hidden by a favorable overall mean.

```sh
python -m eval report results/ARM --manifest eval/golden/v1/pass5-manifest.yaml \
  --judgments results/judgments/ARM.json --k 3
python -m eval judge-validate results/ARM --manifest eval/golden/v1/pass5-manifest.yaml \
  --judgments results/judgments/ARM.json
```

The release gate verifies model-only source differences and requires homogeneous,
complete, bound arms using the same calibration. Publication and human operational
sign-offs remain external evidence. The current application is a demonstration
candidate with a no-go launch decision, not an accepted production release.
