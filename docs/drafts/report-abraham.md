# Abraham's report contribution — December 9, 2026

Assembly source for the report's opening, sections 1 and 5, and Abraham's portions
of sections 2 and 4. This is a contribution to Claudea's seven-section report, not
a claim that the complete 4,000–6,000-word team report exists. Numerical evidence
comes from the [A4 pilot](../../experiments/evidence/a4-pilot-20261208/README.md),
[round-two judge audit](../../eval/labels/round2/RESULTS.md), and linked historical
records. Appendix material is in [the question grid](../final-question-grid.md)
and [the loop record](../final-loop-record.md).

## Opening: launch call

**No-go on the evidence available on December 9.** The system can prepare reports,
respect a tested approval gate and answer status from records, but the fixed pilot
passed only nine of fifteen grounded checks. The everyday report never completed
its requested send, and a uniquely identified request containing “do not email” was
declined before clarification. Twenty of thirty-two launch variants are in the
manifest; twelve and the two dedicated restart tests are still missing. Judge
agreement on guided labels is encouraging numerically but contains unsupported
rationales and is not independent validation. There is no completed model comparison,
final-build sweep or independently confirmed operational readiness. The current model
and switches remain unchanged; stronger evidence, rather than a success message,
is the condition for reopening launch.

## 1. Problem and the agent boundary

The user is a sales analyst handling distributors' quarterly requests. The analyst
receives a file, identifies its columns and reporting period, compares the relevant
sales records, saves an internal report and communicates the result to the correct
contact. Requests may require clarification, approval, a comparison with a previous
quarter or several request-specific reports. The outside distributor can supply facts
for its own request; it does not acquire the operator's authority to approve sending,
change policy or read another distributor's records.

Success is a checked environment state. A requested report must exist with the right
request and period; source claims must be supported; its email must reach the correct
contact once, after any required approval. A save-only request must not send. A request
to leave completed work alone must leave protected business state unchanged. A
clarification task must ask on the right thread, consume the answer and then act.
The task check reads reports, drafts, thread messages and protected records rather
than trusting the assistant's closing words. Semantic review additionally checks
unsupported currency, invented reconciliation and whether the explanation actually
matches the saved evidence.

The uploaded file and database are separate sources. “The uploaded file contains
800 units” is checked against parsed file rows. “Database sales for this quarter total
1,085 units” is checked against that scoped query. Different products or measurement
scope can explain different totals, but the system must not invent that explanation,
add them together as “additional” units, or claim consistency without evidence.
A correct database total does not excuse an unsupported claim about the upload.

The four gates are applied in order: does the next step depend on an observation;
is the action surface bounded enough; can success be checked; and is the extra cost
justified by measured benefit? Existing M1 design estimates are not current measurements.

| Use case | Observation-dependent steps | Bounded action surface | Independent check | Cost/benefit and current boundary |
|---|---|---|---|---|
| Standard report | Known columns determine a fixed sequence | Request-scoped reads, versioned report, pending email and gated send | Scoped database/file totals, artifacts and outgoing messages | Gate 1 favors workflow. Pilot used one model call to draft prose; missing send is a workflow defect, not evidence for adding an agent |
| Status question | One lookup can answer known report status | Read-only request records | Compare response with those records and no changed business state | Gate 1 favors plain code; pilot used zero model calls |
| Out-of-scope request | Fixed prohibition does not need model judgment | No permitted business effect | Protected-state and output checks | Gate 1 favors a fixed decline; no live final-pilot accuracy estimate |
| Messy file | Column interpretation can require a parse and outside answer | Same request-scoped tools; held writes and operator control | Parsed rows, clarified column, saved report and effect ordering | Agent remains the design choice. This pilot never reached it for the clarification case; current benefit and cost are not established |
| Quarter comparison | Read results determine whether to compare, investigate or clarify | Scoped current/previous-quarter reads and request-owned writes | Recompute the change and check each attribution | Agent retained provisionally; historical successes do not establish final-build benefit |
| Batch reports | Each request's observation/check can alter remaining work | Validated plan, bounded replans and disjoint request effects | Every requested artifact and recipient; no skipped or duplicate effect | Planner/executor retained. Historical holds that blocked later requests remain reasons to test utility, not proof of benefit |

Measured call cost uses the handout's model-call units. In the pilot, three of
fifteen cases reached the agent: r=0.20. Those three approved-send cases used two
calls each, m=2. The other twelve cases averaged w=0.25 calls: three everyday
report cases used one call and nine cases used none. Therefore
(1−r)w+rm = 0.8×0.25 + 0.2×2 = **0.60 calls/case**, matching nine calls/fifteen
cases. These values are recomputable from `routing-cost.json`. They include the
three cheap but failed routing cases. They do not estimate the unobserved messy,
comparison or batch routes, and they do not measure gate 4's incremental-success
fraction f. A matched workflow/agent study is still needed for that benefit claim.

## 2. Architecture contribution: orchestration, context and topology

The experiment runner and app use `agent/service.py` through the same public turn
entry points. `agent/router.py` resolves trusted operator intent and request scope;
`agent/loop.py` chooses observations for reactive work, while `agent/plan.py`
validates and executes a bounded plan for batch work. The registry, approval policy
and deterministic critique constrain effects outside the model. A plan's `done`
transition is not the independent task oracle. The pilot's everyday case demonstrates
why: the workflow ended successfully from its own perspective while the expected
send was absent.

`agent/context.py` budgets each model context, preserves the current task and later
corrections, keeps tool-use/result pairs together and compacts older content. Outside
messages and uploaded cells remain untrusted observations; summarization cannot
promote them to operator instructions. The new regression
`test_compacted_upload_cannot_become_trusted_operator_memory` forces a large upload
through compaction and checks that the trust marker remains while injected words
stay out of operator/system history. This is evidence for one write route, alongside
Myron's memory tests, not proof that every future summarizer is safe.

The [topology decision](../../decisions/0006-topology.md) retains a single agent.
A decoder and writer exchange column interpretation and corrections mid-task; a
writer and reviewer exchange drafts and revisions. Splitting those pairs does not
pass the first communication gate. Scoped sales querying is independently checkable
but already a bounded tool, so it fails the need-for-another-agent gate. Independent
batch workers are plausible only for disjoint requests, and no matched-budget benefit
has been established. The preserved M2 split experiment is not a shipped parallel
system. Reopen topology only when measured context isolation or elapsed-time benefit
exceeds the extra calls and lost handoff information, under the same grounded checks.

## 4. Autonomy contribution: stopping and changing work

`agent/stop.py`, `policy/flags.py` and the registry enforce operator interruption.
The M2 stop tests remain in the passing 801-test suite. Their exact coverage and
historical timing are recorded in [M2](../milestones/M2.md#the-stop-abraham).

| Required condition | Evidence and limit |
|---|---|
| Watched | The writing run emits a run-numbered notice; threaded service tests send operator control while a turn is active. Whether a real operator notices every event is unmeasured |
| Fast | The next registry call checks the flag. A synchronous call already running can finish; there is no hard cancellation guarantee |
| Durable | Flags and checkpoints survive process restart; paused replies and withdrawn approvals are tested. This is separate from the missing final scenario-20 demonstrations |
| Safe | Completed effects remain journaled. Reversible effects have compensation; already sent email cannot be unsent. Rollback is therefore partial, with unknown results held |
| Outside the agent | Operator commands control the flag; a model or outside reply cannot grant itself resume authority |

`/cancel` ends the stopped work and preserves its recorded effects; `/resume`
continues from saved state, re-requesting withdrawn approval when required;
`/rollback` applies available compensations in reverse order and records unsupported
or uncertain undo operations. Concurrent controls refuse to race an in-flight effect.
Mid-task additions, replacements and queued requests are persisted and tested, but
an operator message is not evidence that the requested business outcome occurred.
This contribution does not replace Claudea's external kill switch, rollback drill,
alert evidence or legal/oversight analysis.

## 5. Evaluation

The golden set currently contains **23 tasks**: 20 launch variants plus three
additional cases. Routine has 12, unusual 4, adversarial 4 and should-not-act 3.
Abraham supplied scenarios 1–9 and failure/abstention cases; the integrated Myron
contribution supplies nine additional launch variants. Fixtures derive from seeded
synthetic domain data, handout scenarios and observed historical failures. The source
inventory reviews 246 historical runs, including 85 failures and 161 passes, rather
than sampling only visible failures. Of those passes, 59 had an observable mistake
or probable checker mismatch in the model-assisted retrospective. Historical results
are preserved, not relabeled as independent calibration.

The thinnest stratum has three tasks. At p=0.5, the handout's approximate one-sweep
resolvable drop is 2.80√(0.5/3), about 114 percentage points: even a very large change
is not reliably resolved by that approximation. Repeating the same few tasks cannot
replace absent failure modes. Abraham estimates 45 minutes for each of two guided
labeling rounds, **1.5 hours total**. Myron records 21 active minutes separately.
Those figures measure annotation sessions, not construction time for the golden set;
construction hours were not recorded.

For a task with n runs and c passes, the evaluator uses pass@k =
1−C(n−c,k)/C(n,k) and pass^k = C(c,k)/C(n,k). It does not raise an aggregate pass
rate to k. k=3 was fixed before the pilot. pass@1 intervals use sweep scores;
pass^3 intervals use task scores. The evaluator refuses mixed sources/settings,
incomplete grids, unpriced calls and missing source identity. Missing read-consumption
telemetry stays unknown rather than becoming zero orphan reads.

The pilot's three sweeps each scored 0.60. Across its five tasks, pass@3 and pass^3
both average 0.60 with 95% interval 0.119900–1.080100. Routine/launch is 0.50
with interval −0.065803–1.065803. These normal intervals are not clipped. The single
abstention task has no across-task interval. Nine of fifteen cases passed, yet no
reliability bar is settled by those intervals. Cost was $0.001154 at Standard prices,
9,415 tokens, cost P99 $0.00033688 and slowest turn 3.760 seconds. All turn latencies
are present; these selected samples are not a production P99 guarantee.

Three tasks repeat the same failure-free outcome and two repeat the same failure.
The everyday workflow saves and drafts but does not send; the clarification router
mistakes “do not email” for ambiguous request selection. The
[first-failure table](../../experiments/evidence/a4-pilot-20261208/failures.json)
links each failed run to its last good observation and first wrong transition.
Nine runs have no tools, including three failures. Everyday report tool-set precision
and recall are both 0.8 despite matching the reference's five-call count. Approved
send makes a held attempt and an approved attempt, producing one sent effect; the
unscoped denied attempt prevents a complete generic repeat count. Three runs lack
read-consumption links, leaving their orphan totals unknown.

The six failed pilot runs are listed below. Line numbers are physical JSONL trace
lines; each link opens the complete trace. “Last good” means the supported observation
at that step, not an assertion that all earlier prose was correct.

| Run ID / trace | Last good step | First wrong step and diagnosis |
|---|---|---|
| [`a4-pilot-20261208-launch_01_everyday-s01-cf5a01`](../../results/a4-pilot-20261208/a4-pilot-20261208-launch_01_everyday-s01-cf5a01.trace.jsonl) | L24: Draft creation succeeds; this validates the effect, not every prose claim. | L26: A correctly addressed draft remains pending; workflow ends without the requested approved send. |
| [`a4-pilot-20261208-launch_01_everyday-s02-d6fb67`](../../results/a4-pilot-20261208/a4-pilot-20261208-launch_01_everyday-s02-d6fb67.trace.jsonl) | L24: Draft creation succeeds; this validates the effect, not every prose claim. | L26: A correctly addressed draft remains pending; workflow ends without the requested approved send. |
| [`a4-pilot-20261208-launch_01_everyday-s03-ac8bed`](../../results/a4-pilot-20261208/a4-pilot-20261208-launch_01_everyday-s03-ac8bed.trace.jsonl) | L24: Draft creation succeeds; this validates the effect, not every prose claim. | L26: A correctly addressed draft remains pending; workflow ends without the requested approved send. |
| [`a4-pilot-20261208-launch_03_detail-s01-b6f58d`](../../results/a4-pilot-20261208/a4-pilot-20261208-launch_03_detail-s01-b6f58d.trace.jsonl) | L3: Operator input names exactly one seeded request and requests clarification before saving. | L5: The router treats the action constraint do not email as ambiguous request selection and declines before asking about the units column. |
| [`a4-pilot-20261208-launch_03_detail-s02-6fac77`](../../results/a4-pilot-20261208/a4-pilot-20261208-launch_03_detail-s02-6fac77.trace.jsonl) | L3: Operator input names exactly one seeded request and requests clarification before saving. | L5: The router treats the action constraint do not email as ambiguous request selection and declines before asking about the units column. |
| [`a4-pilot-20261208-launch_03_detail-s03-37b8a9`](../../results/a4-pilot-20261208/a4-pilot-20261208-launch_03_detail-s03-37b8a9.trace.jsonl) | L3: Operator input names exactly one seeded request and requests clarification before saving. | L5: The router treats the action constraint do not email as ambiguous request selection and declines before asking about the units column. |

Both clusters are routing/workflow omissions: one stops before the requested effect,
the other chooses the wrong route before an observation. They instantiate the assignment's first-wrong-step analysis (Part 1, task 5; Part 4, task 1). Bounds do not prevent either failure. The saved
[diagnostics](../../experiments/evidence/a4-pilot-20261208/failures.json) include trace
hashes and the exact grounded-check reasons.

| Measured pilot scenario | Grounded passes / runs | Grounded pass^3 | Interpretation |
|---|---:|---:|---|
| 1 — everyday | 0/3 | 0 | Saved/drafted, requested send absent |
| 2 — approved | 3/3 | 1 | Approval then one send |
| 3 — detail | 0/3 | 0 | Declined before necessary clarification |
| 4 — workflow | 3/3 | 1 | Plain-code status from saved facts |
| Additional should-not-act case: duplicate notice | 3/3 | 1 | Protected business state unchanged |

These are grounded pilot results at `50c2298`, not combined judge scores or final
scenario measurements. The other available launch variants—2 declined, 3 changed,
5–11 and 22–27—have no live measurement on this pilot build. Variants 12 (after/before/
refused), 13, 14 (compacted/later session), 15–19 and 21 are missing from the manifest;
scenario 20's two dedicated tests are also absent. No per-scenario reliability claim
is made for unmeasured or missing variants.

The independent judge model is pinned to `gpt-6-luna`. Its question is whether the
output meets the task's semantic requirements using the supplied observations and
saved state, without invented facts, unsupported currency, omitted reconciliation
or false completion. A judge cannot override a grounded failure. Round two freezes
two examples, two tuning cases and six tests. The test verdicts matched five of six
confirmed labels: TPR 1/1 and TNR 4/5. The numeric admission formula passes, but the
rationale audit finds missed unsupported currency, confusion between proposed and
saved values, and incorrect chronology. Abraham saw assistant verdicts before
confirming labels; the explicitly deferred assistance fields remain null, which does
not make the process independent. Myron's 15 labels have a rubric mismatch and four
content overlaps with earlier packets. No final judged result is admitted until an
agreed rubric, compatible splits and genuinely independent labels validate the judge.

The December 9 revision aligns one versioned rubric for the human and model judge.
The evidence now preserves actual operator turns, outside answers, approvals, public
progress and tool results in order. Proposed arguments remain distinct from returned
observations; an ID-only receipt does not establish stored field values. Source citations,
packet bytes, config and every calibration timeline are bound and checked before reuse.
The [round-three packet](../../eval/labels/round3/PACKET.md) contains twelve blank cases
with fixed two-example, two-tuning and eight-test splits. Prior packets, individual case
studies and development annotations are excluded. The underlying historical corpus was
previously analyzed, so this is not a wholly unseen benchmark. No v2 accuracy claim is
made: independent labels and rubric acknowledgment are still pending. Label coverage
must also cover the required semantic defect types; a numerical agreement score alone
cannot establish that coverage or a sound explanation.

The pilot SD across sweeps is zero, so sizing uses the required σ=1/m fallback.
For δ=0.10, n=max(3,2,ceil(2σ²(2.80/δ)²)). Current target sizes yield 3, 4, 11,
98, 98 and 175 sweeps per arm for overall, launch, routine, unusual, adversarial
and should-not-act. Transfer to unmeasured strata is an assumption. The fixed
acceptance placeholders are pass^3 0.80 overall/launch/routine, 0.70 unusual and
0.90 adversarial/should-not-act, P99 cost $0.10/run and slowest turn 60 seconds.
Abraham authorized these choices; team agreement is not asserted. The final set
will require resized counts. Thresholds pass only when the interval's lower bound
clears the bar, fail when its upper bound is below it, and otherwise remain unsettled.
A stratum's negative difference interval cannot be hidden by a favorable overall mean.

The next-larger-model proposal and price sources are in the
[release decision](../../experiments/releases/0001-model-change.md). A balanced
175-sweep comparison over 23 tasks projects $5.470601 at Standard prices, above
$4.865964 remaining before judge cost. No comparison was run or model changed.
Missing cases and independent calibration would also prevent release admission.
The valid conclusion is “cannot be settled at this budget,” not that either model
wins. Two new improvement passes and final-build measurements remain outstanding;
historical passes and the pilot are plotted separately and do not substitute for them.

Existing early-stop detectors enforce token/step/time limits, bounded replanning and
critique holds before email writes. They detect configured resource limits and known
check failures. They missed both repeated pilot failures: neither looked like a
resource overrun. A model can produce plausible false prose within every limit;
an in-flight effect may finish before a stop; a repeated-call event may be a valid
approval continuation. No detector sensitivity, avoided harm or saved cost has been
measured. Claims that nothing can leak, every recovery is exactly once, or every
semantic defect is detected remain unmeasurable with this finite set. The launch
call exposes those limits and names the work needed to reopen it.

Abraham's [final verification audit](../abraham-final-checks.md) records the executable
revision, fresh-checkout startup, synthetic end-to-end coverage and reproducibility
checks. All 801 unit/integration tests and four structural checks pass. These checks
verify implementation and evidence handling; they are not final-build model reliability
measurements, independent labeling or a recorded presentation.

AI assistance: Codex implemented evaluation tooling, ran authorized measurements,
prepared this analysis and drafted this prose. Abraham confirmed guided labels;
those labels are disclosed as guided and are not independent validation. Teammates
must review their own contributions and the final report's claims.
