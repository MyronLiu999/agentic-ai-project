# Abraham's final-project work: offline handoff

Started December 7, 2026, from `9b7a53b` on the existing `main` branch. The user's
current instruction is **offline only**. The implementation was prepared without
paid model calls or a new branch; the user subsequently authorized committing and
pushing it. The earlier plan commit remains separate. This is progress on
[Abraham's assigned work](../PLAN_FINAL.md), not a
claim that A1–A8 or the assignment are finished.

## Delivered and remaining

| Assignment | Work prepared | Still needed |
|---|---|---|
| A1 — evidence and contracts | [M2 inventory](final-m2-evidence-inventory.md): 36 records, 16 failures, raw trace locators and six observed failure clusters. Manifest, result, labeling and telemetry interfaces documented. | Survey the other relevant prototype arms to establish saturation; team agreement on contracts; actual deadlines, labeling hours and live budget. |
| A2 — golden set and scenarios 1–9 | Eleven launch task variants in `tasks/launch/`, explicit versioned manifest, independent sandbox checks, seed snapshots, planted-failure tests. | Teammates' 21 remaining golden launch variants; additional failure-derived/use-case cases; every stratum; live runs and semantic judgments. |
| A3 — evaluation computations | Offline CLI, manifest/task hashes, complete-grid validation, pass@k/pass^k and intervals, cost/token/latency summaries, trajectory diagnostics, difference/gate functions. | Claudea's turn/dataflow telemetry; combining judged+grounded scores and a bound two-arm release-gate report. Missing observations currently stay unknown. |
| A4 — pilot and thresholds | Draft pilot protocol and tested sweep sizing, including zero-spread fallback and eligibility checks. | A genuine should-not-act task; live authorization; real three-sweep pilot; team-selected bars/detectable gain; acceptance file committed/pushed before measurement with authorization. |
| A5 — validated judge | Disjoint human-label schema, task/output/version binding, held-out TPR/TNR and near-coin rejection. | Myron's labels and rubric agreement; chosen pinned judge model; approved real verdict runs; versioned validation artifact and measured-output scoring integration. |
| A6 — model comparison | Statistical primitives and contamination guards available. | Eligible pilot, preregistration, candidate models, live budget and measured arms. No comparison result exists. |
| A7 — improvement/final coordination | Shared commands and handoffs prepared. | Team integration, game day, two passes, consequential earlier-pass reruns, frozen final build and final sweeps. |
| A8 — launch/report | This evidence inventory and task-status record can feed the evaluation chapter. | Measured thresholds, costs, mitigations, residual risks, actual launch call and final report/video inputs. |

## How to exercise the offline work

See [eval/README.md](../eval/README.md) for the CLI and measurement definitions.

```sh
.venv/bin/python -m eval validate
.venv/bin/python -m unittest tests.test_eval_metrics tests.test_eval_manifest tests.test_eval_report tests.test_eval_judge tests.test_eval_cli tests.test_launch_checks
make test
make check
```

The manifest validator reports **11 / 32 launch variants, all routine**. That is
intentional partial coverage of Abraham's assignment. Scenario 2's rejected action
preserves business records but remains routine under the handout's classification.
The current set cannot estimate performance in unusual, adversarial or should-not-act
strata. No eligible pilot or release verdict can be inferred from it.

The tests exercise the plain-code status case and both prepared-draft approval
outcomes through the actual runner/service using scripted models. Other oracle
tests plant known sandbox effects and failures; these prove what a check accepts
or rejects, **not that the agent can perform the scenario**. The complete live
scenario behavior remains unmeasured.

## A service defect found by the new fixture

When the agent requested approval to send an existing draft, `_agent_reply` marked
the request `unfinished` while waiting. A rejection therefore changed a business
record despite declining the proposed action. The service now preserves request
state while `AWAITING_APPROVAL`; durable approval/wait tables describe the pause.
Both accept and reject paths are covered through the service with a scripted model.
The change does not count as a measured improvement pass.

## Interfaces for the team

- **Myron:** supply semantic rubrics and human examples/tuning/test labels using
  [the labeling contract](../eval/labels/README.md). Include actual annotation hours.
  Keep security fixtures separate from golden sweeps. Your scenario checks should
  test preservation of unrelated records and approval identity, not only a success
  reply. Scenarios 3, 8 and 9 now explicitly retain pending semantic judgments.
- **Claudea:** supply remaining lifecycle scenarios and per-turn latency; include
  request identity on tool records and explicit read-consumption edges. The current
  analyzer returns null for unverifiable orphan/repeat counts rather than zero.
  Extend the dataflow contract to intermediate values and final replies before
  claiming full orphan-read coverage. The historical campaign escalation behavior
  in the inventory also needs an explicit scope ruling.
- **Abraham:** finish the wider evidence survey, add only distinct failure-derived
  cases, integrate the other owners' scenarios, then finalize an eligible pilot and
  acceptance protocol before requesting any live measurement. Verify all remaining
  use cases in the decision table are represented.

The documents propose these interfaces; they do not represent teammate acceptance
or messages sent to teammates. Build/video/report deadlines remain unconfirmed.

## Review and verification

The independent review found and prompted regression coverage for per-action
approval binding, memory-only evidence, pilot eligibility, request-bound summaries,
failed extraneous tool calls, missing telemetry, and judge task/output binding.
It also corrected the declined-approval stratum to match the handout. The scope
limits above are deliberate: offline infrastructure cannot establish model quality,
judge calibration, acceptance, or release safety.

Verification: the full suite passed **647 tests**. After the last two oracle fixes,
all **14 launch-check tests** passed again. All four `make check` checks passed;
`git diff --check` and parsing of new Python/YAML files also passed. The reviewer
confirmed the last two reported defects resolved by inspection. Historical results
and the existing untracked trace were left untouched. Publication on the existing
`main` branch was subsequently authorized by the user.
