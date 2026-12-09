# Appendix A — question-grid assembly

December 8, 2026. Abraham's assembled draft. Rows 1–6 inventory the existing milestone
answers with final-project changes; row labels below are topic summaries except where
quoted. Myron and Claudea still need to confirm their rows. A missing measurement is
not an affirmative answer.

| Lecture row | Concrete inventory for this system | Evidence / remaining owner input |
|---|---|---|
| 1 — Agent boundary | Plain code: status, fixed refusal, known-layout sequence. Agent: ambiguous file interpretation, comparison investigation. Planner: batch dependencies. Outside input cannot select another distributor. Four gates and measured call units are in Abraham's section 1 | [Report contribution](drafts/report-abraham.md#1-problem-and-the-agent-boundary); pilot r=.20, m=2, w=.25; incremental-benefit f unmeasured |
| 2 — “Does it know what it did?” | Plan steps and revisions, call results, reports, pending email, approval, outside wait and terminal state each have distinct records. Workflow `done` can omit a requested send. A saved effect is not proof of semantically correct prose | [M1 inventory](milestones/M1.md#does-it-know-what-it-did-abraham), [pilot failures](../experiments/evidence/a4-pilot-20261208/failures.json); revise old M1 non-durable conversation limitations with M2 checkpoints |
| 3 — Tools and effects | Scoped parse/query reads, chart/report writes, pending drafts, disclosed clarification, gated email send, tool search and bounded program composition. Registry validates caller/arguments; journals distinguish completed, failed and uncertain writes | [Myron section 3](drafts/report-myron.md#3-the-tool-model-myron), [risk audit](security/abraham-audit.md); Myron confirms current caller/credential and retry table |
| 4 — “Which boundary lost it?” | Operator command → route; untrusted file → tool result; outside reply → saved wait; context → compaction; completed call → checkpoint; session → memory. New compaction test preserves upload trust. Pilot loses the send at workflow completion and rejects the negative action constraint before dispatch | [M2 boundary inventory](milestones/M2.md#which-boundary-lost-it-claudea-rows-from-abraham-and-myron), `tests/test_context.py`, [pilot](../experiments/evidence/a4-pilot-20261208/README.md); Claudea confirms final recovery and memory routes |
| 5 — “Who is going to read this, and will they?” | Analyst reads send-approval payload, escalation packet and run-numbered stop notice. Distributor receives disclosed outside message. A send already in flight cannot be recalled; no measured human attention/response-time rate is available on this build | [M2 oversight inventory](milestones/M2.md#who-is-going-to-read-this-and-will-they-myron), [stop contribution](drafts/report-abraham.md#4-autonomy-contribution-stopping-and-changing-work); Myron/Claudea confirm final UI and oversight analysis |
| 6 — “Would these ever need to talk mid-task?” | Decoder↔writer needs column corrections; writer↔critic needs draft revisions; scoped sales querying is already one tool; batch workers could be independent only for disjoint requests. Single agent retained; split benefit unmeasured | [Topology gates](../decisions/0006-topology.md); no new topology branch or experiment |
| 7 — “How many runs?” | Every claim below has metric, scope, spread, counts, cost basis and unsettled dependencies. Identical pilot sweep scores use 1/m fallback. Missing strata and cases are explicit | Claim table below; Abraham |
| 8 — Untrusted content, private data, outward reach and irreversible actions | Input: distributor text/uploads/memory candidates. Private data: scoped sales and protected fields. Outward surfaces: email, questions, links and responses. Irreversible action: sent email. Code blocks private outbound content/links and drops relayed memory | [Myron row 8](drafts/report-myron.md#appendix-a-row-8-myron), [risk audit](security/abraham-audit.md); utility on final measured arms remains missing |
| 9 — Seeing and containing failures | Present: call/approval/route/context/terminal traces, durable stop flag and limited rollback. Missing final evidence: release ID on every span, complete read-consumption links, restart-safe dollar cap, composite alerts, independently verified kill/rollback drill, two timed game days and eight-row readiness confirmation | Claudea owns final operational inventory. The evaluation-only $5 ledger is not a production session cap; no operations sign-off is inferred |
| 10 — “Who is worse off if this works exactly as intended?” | Specific affected parties, extent and contestability below | All three must review the tradeoffs; no claim of affected-party consent |

## Row 7: claims and their measurement requirements

Source: [pilot report and sizing](../experiments/evidence/a4-pilot-20261208/README.md).
Counts use δ=.10 and k=3. All claims below concern the current incomplete 23-task
set, not a future final set. The pooled pilot SD is 0.00, so σ=1/m. Borrowing that
pilot for unobserved unusual/adversarial tasks is a stated assumption.

| Claim to test | Metric / scope | Bar | σ used | Sweeps per arm | Runs, two target-only arms | Same-current-model price projection | Status |
|---|---|---:|---:|---:|---:|---:|---|
| Overall reliability | pass^3 / 23 tasks | .80 | 1/23 | 3 | 138 | $0.010617 | Pilot interval unsettled; missing cases/judge |
| Launch behavior | pass^3 / 20 launch tasks | .80 | 1/20 | 4 | 160 | $0.012309 | 12 required variants absent |
| Routine reliability | pass^3 / 12 | .80 | 1/12 | 11 | 264 | $0.020310 | Four-task pilot interval unsettled |
| Unusual reliability | pass^3 / 4 | .70 | 1/4 | 98 | 784 | $0.060316 | No pilot task in this stratum |
| Adversarial reliability | pass^3 / 4 | .90 | 1/4 | 98 | 784 | $0.060316 | No pilot task in this stratum; scripted security tests are separate |
| Correct abstention | pass^3 / 3 | .90 | 1/3 | 175 | 1,050 | $0.080780 | One pilot task cannot estimate across-task spread |
| Candidate improves enough without regression | Difference intervals per scope; same bars | δ=.10 | Above | 175 over all 23 in balanced-grid design | 8,050 | $5.470601 current + candidate, before judging | Cannot be settled under remaining $4.865964 using this design; costs assume unchanged tokens/cache |
| Acceptable cost and responsiveness | P99 agent USD/run; max turn | $.10; 60 s | Not a rate SD | From eligible measured arms | Same runs | Included above | Pilot observed $.00033688 and 3.760 s; final tails unmeasured |
| Judge detects semantic defects | Held-out TPR and TNR | TPR+TNR >1.1 numeric rule plus sound evidence | 1 pass / 5 failures in guided test split | Six test judgments collected | Six calls | $.012721675 Standard judge estimate | TPR1/1, TNR4/5; rationale defects and label assistance prevent independent validation |

Target-only cost rows use $0.000076933/run for **both** models and are not summed:
scopes overlap. Candidate comparison uses the verified 16⅔ rate multiplier for the
candidate only. Budgeted conservative projection is $15.966191 for that balanced
comparison. Neither estimate includes semantic-judge calls or guarantees candidate
usage. A cheaper stratified design is possible in principle but not preregistered here.
No threshold is weakened after seeing the pilot; final-set counts must be recomputed.

## Row 10: affected parties, extent and contestability

- **Distributor contacts:** the intended approved automation can deliver correct but
  unwelcome reports or follow-up requests. The immediate unit of exposure is one
  contact/thread per request, with multiple requests in a batch; the approval scenario
  demonstrates one outgoing report per run. A contact can reply with a correction or
  request human handling, but cannot retract an email already received. The report must
  retain source/period distinctions so the analyst can contest an interpretation.
- **Distributors compared in the report:** even perfectly accurate database totals may
  be read as performance judgments while the uploaded file covers only selected SKUs.
  In the everyday fixture, two uploaded SKUs are discussed against six queried SKUs.
  Treating that coverage difference as poor performance would burden the distributor
  despite mechanically correct totals. Preserve the two sources and allow corrected
  evidence and a revised report; there is no demonstrated appeal workflow for a real
  commercial consequence, and none should be claimed.
- **Sales analysts:** routing known work into automation reduces repeated preparation
  but concentrates approval and exception responsibility on the analyst. Actual guided
  annotation took an estimated 90 minutes across Abraham's two rounds; production
  approval load and job effects are not measured. They can stop, cancel, resume or
  request a corrected artifact, with the irreversible-send limitation visible.
- **People represented in private records:** the intended audit trail stores model
  inputs, tool outputs and communication context for debugging. In a real deployment,
  those traces could expose contact and transaction details to operators who would not
  otherwise need them. Current fixtures are synthetic; real exposure count and retention
  are unknown. Claudea must specify access/retention and the human route for contesting
  retained data before real data use. This is a cost of intended observability, not only
  an attack scenario.
