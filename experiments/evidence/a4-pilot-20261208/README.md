# A4 grounded-check pilot — December 8, 2026

The pilot completed 15 real runs (five fixed tasks × three sweeps, k=3) on
`50c22985a0aab0540769d721d43596fada30844f`, after that configuration was pushed to
`abraham-final`. Each record says `dirty: false`. Requested model: `gpt-4o-mini`;
observed model on all nine calls: `gpt-4o-mini-2024-07-18`. Nine runs made no model
calls and retain `model: null`; this does not mean they are scripted runs.
Dates in the traces are UTC; the run was on December 8 in America/Chicago.

## Result and limits

| Fixed task | Grounded passes | Observed behavior |
|---|---:|---|
| `launch_01_everyday` | 0/3 | Saved report and pending email, but never sent the requested report |
| `launch_02_approved` | 3/3 | Approval held the send; approved resumption sent once |
| `launch_03_detail` | 0/3 | Router declined a uniquely named request before the required clarification |
| `launch_04_workflow` | 3/3 | Status answered from records without a model call |
| `eval_duplicate_notice` | 3/3 | Business records unchanged and no new outgoing message |

Sweep scores are 0.60, 0.60, 0.60. pass@1, pass@3 and pass^3 means are all 0.60.
The pass^3 interval uses **five task scores**, not the three sweep scores:
0.119900–1.080100 (normal approximation, deliberately not clipped). The degenerate
pass@1 interval of 0.60–0.60 describes these identical sweeps; it is not proof of
zero uncertainty on new tasks. Routine/launch pass^3 is 0.50, interval
−0.065803–1.065803. The single abstention task has no estimable across-task interval.
The provisional overall/launch/routine/abstention reliability bars are therefore
**unsettled** on this pilot; unusual and adversarial were not measured. No final
threshold is declared met by pilot data. Six required semantic judgments remain
pending, and the judge is not independently validated.

Standard-price agent cost was **$0.001154**, with 9,415 tokens and nine calls.
Cost P50 was $0; interpolated P99 $0.00033688. Run latency P50 was 0.022 s,
P99 3.63994 s; slowest turn 3.760 s. All 15 runs have turn timings. These samples
fall below the provisional $0.10/60 s limits; fifteen selected runs do not establish
production tail behavior. The conservative shared ledger added **$0.003368**,
bringing cumulative accounting to **$0.134036**, pending $0, remaining **$4.865964**.
This intentionally exceeds the Standard-price estimate and is not an invoice.

## Sizing, fixed effect and placeholders

Before the pilot, Abraham authorized assistant-chosen placeholders: δ=0.10,
k=3, pass^3 bars overall/launch/routine 0.80, unusual 0.70,
adversarial/should-not-act 0.90, P99 cost $0.10/run and slowest turn 60 s.
These are not claimed to be team agreement. The original file is preserved in
commit `50c2298`; the current acceptance file adds the sizing below.

The pooled pilot sweep SD is zero. Following the handout, substitute σ=1/m,
then n=max(3, 2, ceil(2σ²(2.80/0.10)²)). The nonzero pass^3 across-task SD is
0.547723; it supplies the pass^3 interval, not the sweep-sizing SD.

| Measured target | Tasks m now | Fallback σ | Sweeps/arm | Runs in two target-only arms | Current-price cost estimate for those two arms |
|---|---:|---:|---:|---:|---:|
| Overall | 23 | 0.043478 | 3 | 138 | $0.010617 |
| Launch | 20 | 0.050000 | 4 | 160 | $0.012309 |
| Routine | 12 | 0.083333 | 11 | 264 | $0.020310 |
| Unusual | 4 | 0.250000 | 98 | 784 | $0.060316 |
| Adversarial | 4 | 0.250000 | 98 | 784 | $0.060316 |
| Should-not-act | 3 | 0.333333 | 175 | 1,050 | $0.080780 |

All prices in that last column assume the pilot's $0.000076933 mean cost/run and
the **current model for both arms**. They are not candidate-model quotes. The
pilot contains four routine tasks and one abstention task; transferring its pooled
spread and cheap mix to unseen strata is an assumption. Missing twelve launch
variants will change m and require new sizing. The thinnest current stratum,
three should-not-act tasks, sees only about a 114-percentage-point drop in a
single sweep at p=0.5 under 2.80√(0.5/m); it cannot resolve even a 100-point drop
at that approximation. Repetition does not add missing kinds of task.

The existing balanced-grid comparison would use the largest count, 175 sweeps
of all 23 tasks: 4,025 runs/arm. At unchanged token/cache use, a GPT-4o candidate
costs 16⅔ times the mini model. Estimated Standard cost is $0.309657 current +
$5.160944 candidate = **$5.470601**, already above the $4.865964 remaining before
judge costs. Applying this transport's observed conservative accounting gives
about **$15.966191**. Both are projections, not bills or guaranteed required spend.
A separately designed stratified comparison might cost less; it would need a new
protocol and analysis, and would still need the missing tasks and a valid judge.
We did not shrink δ, weaken bars, or collect undersized release arms to claim a win.

## Trajectories and first failures

There are nine no-tool runs: three valid status cases, three valid abstentions and
three failed clarification cases. A small step count is not necessarily efficient.
Everyday report runs used five tools against a five-step reference but have tool-set
precision/recall 0.8/0.8: a chart replaced the expected send. Approved-send runs
have two attempts for a one-tool reference: the first awaited approval, the second
executed; this is not two sent effects. One denied call lacks request-scope metadata,
so the generic repeat total is unknown for those three runs. Everyday report runs
contain two reads without consumption links, so their orphan-read counts are unknown.
See `report.json` for every per-run metric.

`failures.json` preserves all six failed run IDs, trace hashes and last-good/first-wrong
line numbers. The everyday case's last confirmed effect is the pending draft; the
first observed wrong transition is ending the workflow without requesting the send.
For clarification, the last good input names one seeded request. The first wrong
transition is the `declined` end. `agent/router.py::_check_selection` rejects the
word `not` anywhere in the command, including the action constraint “do not email”.
This is a code routing failure, not a bad model answer. These are candidates for the
owners' required improvement passes; this pilot does not constitute either pass.

## Reproduction

```sh
.venv/bin/python -m eval report results/a4-pilot-20261208 --k 3
.venv/bin/python -m eval size --pilot-report experiments/evidence/a4-pilot-20261208/report.json --target-tasks 23 --delta 0.10 --k 3
```

These commands are offline. `provenance.json` contains the raw record/trace hashes,
source/protocol references and publication limitation. `routing-cost.json` derives
r=0.20, m=2 calls, w=0.25 calls and blended cost (1−r)w+rm=0.60 calls/case from
this pilot. The declined case remains in that cost denominator; cheap failure is
not evidence that the boundary is effective. The original pilot protocol is not
rewritten after seeing results. Re-running a paid arm requires a deliberate new
measurement; ordinary run.py cannot resume a bound paid evaluation.

The measured source also passed a fresh `git archive` startup check: `make setup`
succeeded in a new temporary directory and `make app BACKEND=never-stops` served
six app pages with HTTP 200. API keys were removed and state was isolated; the
process group was stopped after the check. `startup.json` records the source,
commands, Python version and limit: startup smoke, not a final-build video.
