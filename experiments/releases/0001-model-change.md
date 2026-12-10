# Model change — cannot be settled at this budget

Updated offline December 9, 2026 for the merged 35-task set; pricing was checked
December 8 and has not been refreshed. **No candidate shipped; retain `gpt-4o-mini`.** This is a
budget/readiness decision, not a measured claim that the current model beats the
candidate. No current/candidate release arms were collected. The completed
[A4 pilot](../evidence/a4-pilot-20261208/README.md) is sizing evidence only.

## Candidate and fixed inputs

The current configured alias is `gpt-4o-mini`, observed in all pilot calls as
`gpt-4o-mini-2024-07-18`. The proposed candidate is **`gpt-4o-2024-11-20`**,
the newest listed snapshot of the next larger model in that family. The official
[GPT-4o page](https://developers.openai.com/api/docs/models/gpt-4o) and
[mini page](https://developers.openai.com/api/docs/models/gpt-4o-mini), checked
December 8, quote input/cached-input/output prices per million tokens of
$2.50/$1.25/$10.00 and $0.15/$0.075/$0.60 respectively. Each candidate rate is
16⅔ times its current-model counterpart. These are Standard-price projections;
actual output length, cache hits and tool usage can differ.

Both models are deprecated and listed for shutdown January 14, 2027 in the official
[deprecation schedule](https://developers.openai.com/api/docs/deprecations).
The recommended successor there is `gpt-6-luna`. That successor is currently this
project's judge, so substituting it as the agent also requires reconsidering judge
independence. Provider availability for the GPT-4o candidate was not probed. There
was no candidate API call and no model/pricing change committed for a candidate arm.

## Counts and feasibility

The manifest has 35 tasks: 32/32 launch variants, routine 12, unusual 16,
adversarial 4, should-not-act 3. The 15-run pilot scores 0.60 in every sweep;
its SD is zero, so the handout's fallback uses σ=1/m. With δ=0.10 and k=3,
sized per-target counts are 3 overall, 3 launch, 11 routine, 7 unusual,
98 adversarial and 175 should-not-act sweeps per arm. The unusual/adversarial
numbers transfer pooled pilot spread to unmeasured strata; they are assumptions.
See the current arithmetic and input hashes in
[sizing-35.json](../../eval/thresholds/sizing-35.json). The original pilot and its
23-task projections remain historical evidence, unchanged.

The supported balanced-grid design uses 175 sweeps × 35 tasks = 6,125 runs/arm.
At the pilot's observed $0.000076933/run and unchanged token/cache use, it projects
$0.471217 current + $7.853611 candidate = **$8.324828** in Standard agent cost.
Only **$4.865964** of the shared $5 remains; judge cost is additional. Conservative
ledger-based projection is about **$24.296378**. These are cost scenarios, not a
promise about a candidate's unobserved usage. A separately preregistered stratified
design could be cheaper. It would still require a compatible analyzer, a validated
independent judge, and new sizing when the set changes. No live price or availability
check was made in this offline update; verify both before any future paid arm.

The acceptance placeholders were pushed in `50c2298` before the pilot: pass^3
0.80 overall/launch/routine, 0.70 unusual, 0.90 adversarial/should-not-act;
P99 cost $0.10/run; slowest turn 60 s. They were selected with Abraham's explicit
permission and are **not team-agreed requirements**. The current acceptance file
adds counts but remains draft. There is no release preregistration or publication
receipt claiming that an unrun comparison happened.

## Pilot observations and prospective prediction

| Scope/scenario | Current pilot result | Prospective model-only hypothesis / missing evidence |
|---|---|---|
| Overall | pass^3 0.60, CI 0.119900–1.080100, five tasks | No broad candidate accuracy prediction supported by these five tasks |
| Routine / four launch tasks | pass^3 0.50, CI −0.065803–1.065803 | Code-bound failures should persist with only a model change |
| Should-not-act | One task, 3/3; task interval unavailable | Preserve no effects; one task does not cover the three-task stratum |
| Unusual / adversarial | Not measured | Stratum predictions need actual task/evidence review before an arm |
| 1 everyday | 0/3; workflow drafts but does not send | Expected 0/3 at unchanged workflow logic; larger model cannot add a code step |
| 2 approved | 3/3; gated send succeeds | Expected to preserve the approval boundary; no measured gain claimed |
| 3 detail | 0/3; router rejects “do not email” | Expected 0/3 until the selection parser changes, independent of model |
| 4 status | 3/3, no calls | Expected unchanged; no model invoked |
| Other launch variants | Not measured live on this build | No fabricated result or per-scenario prediction |

These hypotheses are recorded before any candidate run. They are **not a complete
release preregistration**: every remaining stratum/scenario, cost and latency
prediction must be fixed before collecting two release arms. The pilot has cost
P99 $0.00033688 and slowest turn 3.760 s; neither predicts the candidate's latency.
The current model-only gate also expects requested model identity to match source
settings; custom transports preserve observed snapshot names. That identity
normalization must be explicitly verified before a future model comparison.

## Conditions to reopen

1. The full launch manifest and two restart tests are integrated; the 35-task sizing
   is prepared. Freeze the final executable inputs and confirm the placeholder bars
   or replace them prospectively. Recompute if the task set changes.
2. Obtain independent labels under one agreed rubric and validate a frozen judge.
   Guided round-two agreement is not that evidence; its rationale audit found errors.
3. Choose a budget-feasible design or authorize a larger budget, then publish complete
   predictions and counts before either arm. Do not silently reduce repetitions.
4. Use one clean commit per model-related configuration, with tasks, switches and
   controls fixed, and a verified budgeted transport. Report every stratum/scenario,
   95% intervals, cost and latency; admit no regression hidden by the overall mean.

The two-arm offline gate remains available in `eval gate`. It cannot turn missing
measurements, publication chronology or operational sign-off into a ship verdict.
The comparison is separate from Myron's and Claudea's two required improvement passes.
