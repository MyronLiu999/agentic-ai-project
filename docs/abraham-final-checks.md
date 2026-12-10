# Abraham's final checks — December 9, 2026

Historical handoff. Current release status and commands are in [submission.md](submission.md) and [recording.md](recording.md).

The owned implementation, report contributions and handoff were checked on
`abraham-final`, executable revision `50fc8de9e1fdfd35147dbc8d4af5b440930f206d`.
This is **not a declaration that A1–A8 or the complete final project are finished**.
The remaining acceptance dependencies are listed below. This increment changes
only documentation and verification evidence; it introduces no application features.

The [machine-readable receipt](../experiments/evidence/abraham-final-checks-20261209.json)
records source hashes, commands, outcomes, coverage and the unchanged shared budget.
No provider calls were made. Conservative cumulative accounting is **$0.134036 of
$5**, pending **$0**, remaining **$4.865964**.

## Final check results

| Check | Observed result | What it establishes |
|---|---|---|
| `make test` | 801 tests pass | Existing implementation, statistical computations, oracles, security boundaries and judge/packet regressions pass their tests |
| `make check` | All four checks pass | One service path, switches recorded, task validation and historical ledger structure |
| `python -m eval validate` | 23 tasks, 20/32 required launch variants | Current integrated manifest is valid; it is incomplete |
| `python -m eval validate --require-complete` | Expected exit 2; twelve variants missing | The completeness gate correctly refuses to call the whole scenario set complete |
| Owned scenario coverage | All 11 variants for scenarios 1–9, plus three other Abraham cases | Every owned launch fixture and manifest entry is present; final recordings remain pending |
| `python -m experiments.analysis.recompute --check` | Six derived artifacts verified | Saved historical analysis recomputes without changing raw runs/traces |
| Saved A4 pilot report | Exact recomputation | The immutable 15-run, 9-pass pilot remains reproducible |
| Accuracy-cost source data | All four panels match recomputation from seven saved arms | Plot values match the historical/pilot records; no new pass or final-build comparison is implied |
| Round-3 packet | 12/12 sources verified; shared rubric/config and packet hashes match; 0/12 labels filled | The packet remains blank and bound to its sources, with no suggested verdicts |
| Fresh detached checkout | `make setup` succeeds; `make app BACKEND=never-stops` serves six required pages with HTTP 200 | The checked executable starts with clean dependencies and isolated app state |
| Full available golden-set smoke | 23 tasks × 3 sweeps = 69 scripted runs; report exits 0 | Every present task executes through the service/evaluator; this is not real-model accuracy evidence |

The scripted backend is deliberately limited and many grounded cases fail under it.
“69 runs completed” means the execution/reporting path worked, not that 69 tasks
passed. The receipt does not admit synthetic results as release evidence.
An initial archive check lacked `.git`; report assembly rejected its missing revision
identity. The successful repeat used a real temporary checkout with detached HEAD.
No code was loosened to admit unidentified records. App processes were stopped and
all smoke state/results stayed outside the user's working sandbox.

## A1–A8 acceptance audit

| Task | Abraham deliverable available | What still prevents full acceptance | Next owner/action |
|---|---|---|---|
| A1 | 246-run inventory, failure/passing-run reviews, trace locators and field contracts | Both teammates have not confirmed the common contract; finite review does not prove saturation | Myron/Claudea confirm metadata and evidence format |
| A2 | All 11 owned launch variants, three additional cases, integrated 23-task manifest and grounded oracles | Twelve Claudea launch variants and both scenario-20 demonstrations are absent; recording is pending | Claudea supplies her cases; Abraham integrates and revalidates |
| A3 | Tested metrics, intervals, trajectories, no-tool support, contamination checks and saved-judge integration; clean-checkout execution verified | Actual read-consumption telemetry is incomplete, so orphan totals remain unknown on affected runs; final model-only gate also needs verified configured/served model identity | Claudea supplies trace/dataflow capture; Abraham validates the completed telemetry and model provenance before final measurement |
| A4 | Completed five-task/three-sweep pilot, fixed k=3, zero-spread sizing, user-authorized placeholder bars | Final set changes require new sizing and publication; placeholders are not teammate agreement | Abraham resizes once the set is complete; team confirms acceptance bars |
| A5 | Shared rubric v2, chronological evidence/citation checks, frozen-source admission, blank round-3 packet | Independent human labels, rubric acknowledgment, coverage of required semantic defect types and sound held-out validation are missing | Abraham/Myron labels independently; Abraham runs guarded calibration and audits its reasons afterward |
| A6 | Model-comparison gate, candidate/pricing analysis and explicit budget-limited decision | No two measured arms; projected balanced design costs $5.470601 before judging, exceeding $4.865964 remaining; independent judge and full set also missing | Complete prerequisites and a budget-feasible authorized design before measurement; current model is retained |
| A7 | Historical/pilot first-failure tables, stop-detector limits, unmeasurable claims, plot and Appendix C assembly | Two real game-day rounds, owners' two measured passes, consequential earlier reruns, independent plot review and final sweeps are absent | Claudea/Myron own their passes; Abraham coordinates analysis, responds/postmortems round 1 and breaks round 2 |
| A8 | Updated evidence-based no-go, report opening/sections 1 and 5, architecture/stop contributions, Appendix A/C assembly, presentation and recording handoff | Team review, final source freeze, complete report/video, operational acceptance and submission evidence are absent | Complete the named evidence; Claudea assembles; Abraham rechecks the launch call and coverage |

The distinction is deliberate: an honest no-go can satisfy the launch-decision
argument, but it cannot substitute for unperformed required experiments or human
activities. No `final`/`report` tag, merge to main, Canvas submission, teammate message,
independent sign-off or invented label was produced.

## Presentation slot check

The [course project sign-up sheet](https://docs.google.com/spreadsheets/d/19TYahpWJaf0nppsXr-XX7xOV5hYdAu6yhSI4N_JFVyw/edit#gid=0&range=A8:F8) was read on December 9, 2026.
`Sheet1!A8:F8` names the Data Analyst team and lists **2:21–2:37 pm**, matching the
handout's sixteen-minute slot. That row has no date or event time zone; these remain
to be confirmed before deriving exact submission deadlines. The sheet was not edited.

## Immediate handoff

1. Independently read [the rubric and blank packet](../eval/labels/round3/PACKET.md).
   Decide labels and reasons before asking for any verdict. Record the actual labeler,
   assistance status and time. Rubric acknowledgment and both test classes are required;
   unresolved cases stay in their assigned split. The packet is from the previously
   analyzed historical corpus, not a wholly unseen benchmark. Verify semantic-kind
   coverage before treating one calibration as validation for every required kind.
2. Obtain Claudea's missing fixtures/telemetry/operations and the pass owners' evidence.
   Keep earlier guided labels, source files and frozen measurements unchanged.
3. After those inputs, resize and freeze the final measurement protocol. The $5 cap
   still applies; do not use an unbudgeted backend or reset its original ledger.
4. Use [Abraham's speaking and recording notes](abraham-final-handoff.md#abrahams-presentation-and-recording-notes)
   for rehearsal and the same-build video. They are prepared notes, not a recording.

## Reproduce the checks

Use a clean Git checkout at the stated revision; an exported archive cannot supply
Git source provenance for the evaluator. Use a new arm name for repeated smoke runs.
The following checks spend no model tokens:

```sh
make setup
make test
make check
.venv/bin/python -m eval validate
# Expected failure until the twelve absent launch variants are supplied:
.venv/bin/python -m eval validate --require-complete
.venv/bin/python -m experiments.analysis.recompute --check
.venv/bin/python -m eval report results/a4-pilot-20261208 --k 3
.venv/bin/python -m eval run --arm abraham-offline-final-check --sweeps 3 --k 3
.venv/bin/python -m eval report results/_free/abraham-offline-final-check --allow-free --k 3
```

In a temporary checkout, start `make app BACKEND=never-stops PORT=8000` with a fresh
`PROJECT_STATE_DIR`; check `/`, `/console`, `/queue`, `/threads`, `/approvals` and
`/traces`, then stop the server. The actual receipt used an available local port.
The current live pilot command is restricted to its fixed five-task protocol and
cannot replace the final-sweep/video procedure.

AI assistance: Codex performed these checks, prepared the receipt and drafted the
updated prose. No model supplied a label for the new independent packet. Human and
team-dependent completion claims remain open for the named people to verify.
