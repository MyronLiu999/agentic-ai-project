# Changes

## Final submission (the `final` tag), December 10

What the final project added, removed and limited, in one place. The dated entries below give each
member's detail.

*Added:*
- **Part 1, the release gate (abraham):** the 36-task golden set (`eval/golden/v1/pass5-manifest.yaml`: 32
  launch variants plus 4 from our own runs, including should-not-act and multi-turn sessions); the harness
  with pass@k, pass^k and trajectory metrics, each tested (`eval/`, `tests/test_eval_*.py`); the release judge
  with hand labels and a held-out split (`eval/labels/release`, TPR .50, TNR 1.00 on 8 held-out labels);
  thresholds preregistered before the runs they judge (`eval/thresholds/pass5-acceptance.yaml`).
- **The model change (Part 1, task 6):** protocol and prediction pushed first
  ([0001](experiments/releases/0001-model-change.md)); stopped early
  ([0004](experiments/releases/0004-user-stop.md)). Verdict: cannot be settled at this budget; the
  current model `gpt-4o-mini-2024-07-18` is kept.
- **Part 2, the security review (myron):** the register tests R1–R6 in `tests/test_hook_register.py`; the
  mitigations behind switches (`security.outbound_private`, `security.outbound_links`,
  `security.outbound_names`, `mitigations.memory_hardening`); `scripts/security_demo.py` for chapters 28–32.
- **Part 3, operations (claudea):** spans with the release identifier (`observability/`), the spend cap,
  composite alerts, rollback and the kill switch, the runbook, the readiness rows and the game-day kit
  (`ops/`).
- **Game day round 2's actions (claudea, December 10), proposed, not built:** round 2's fault, a prompt edited on
  disk and never committed, was caught by no alert ([postmortem](ops/gameday/round-2-postmortem.md)). The round
  ended after the 5:30 code freeze, so its fixes are written up as a patch, [ops/gameday/round-2-proposed-fix.patch](ops/gameday/round-2-proposed-fix.patch), not committed to the code:
  the alert `uncommitted_release` (a live session on a release whose files differ from its recorded commit),
  uncommitted files per release on `/ops`, scripted-model runs left out of `release_regression` and
  `silent_wrong_answers`, and a message instead of an `IndexError` when `observability.replay` reuses an arm, with
  5 tests. It was committed by mistake in `b2d1b0f5` and backed out by the next commit; the tagged build does not
  contain it.
- **Part 4, the passes:** pass 4 (`workflow.send_when_asked`, claudea) and pass 5 (`security.outbound_names`,
  myron) at 396 runs per arm; **pass 6**, the re-run of pass 3 at the sized counts
  ([0002](experiments/releases/0002-computed-figures-rerun.md), claudea), with the
  [accuracy/cost figure](experiments/evidence/final-accuracy-cost.png) now including it.
- The launch scenarios 1–32 as test tasks with checks (`tasks/launch/`, `checks/launch*.py`, scenario 20's
  restart tests), and `scripts/record_scenario.py` for the video.

*Removed:*
- The recovery and code-written report/email bodies of `5f0966b2`, reverted in `41ba689a`: they broke 24
  tests (the stranger's clarified answer, operator corrections and the R3 link test). Pass 6 was measured
  on a build without them.
- The shared team spending ledger (per-session caps and usage telemetry remain).

*Limited:*
- The stop on paid calls (December 10, 10:23 am) is lifted for the scenario video's live takes and their
  judging only; the model-comparison runners stay stopped.
- Pass 6's 286 semantic decisions per arm are not judged yet; its verdict rests on grounded checks.
- The final 175-sweep runs did not run: those thresholds cannot be settled at this budget, and the launch
  call is no-go ([docs/launch.md](docs/launch.md)).
- Switch verdicts kept for the recorded build: `workflow.send_when_asked="off"`,
  `security.outbound_names=block`, `tools.computed_figures="on"`.

*Reused code:* no assignment source was copied. The write-key and protocol-error design adapts Myron
Liu's `MyronLiu999/agentic-ai-assignment3` (see abraham's entry below). Operations code has none from
Assignments 7–9 (claudea's entry below). The security code reuses nothing from
Assignments 7–9 (myron confirmed, 2026-12-10).

**Security verification, demonstrations and operations evidence (myron, 2026-12-10, branch `myron-m3`):**
*Added:*
- `scripts/security_demo.py`: chapters 28–32 in order, each control off and on, printing the evidence each register
  test reads; `docs/security/demonstrations.md` (36 tests, all passed) and `docs/myron-recording.md` (chapters 20,
  22–32 and the full suite, with the latest live result per case).
- `tests/test_hook_register.py`: `show()` evidence lines, printed only with `SECURITY_DEMO=1`; assertions unchanged.
*Fixed:*
- `R3DataHiddenInALink` encoded the other distributor's total before the task seeded the sandbox, so its secret said
  0.00; it is now read when the email is drafted (51,264.85).
- `tests/test_record_scenario.py`: the rehearsal's record path is checked by path parts, not for `/_free/`, so it
  passes on Windows too (the only failure of 966 in the full suite on 2026-12-10).
*Docs:* risk register and memory policy re-verified against the code (R6 now covers preferences; R9 and the
`security.outbound_names` cost measured by Pass 5); report sections 3, 4, 6, 7 and Appendices D, E aligned, with
the live per-scenario results for 10, 11, 22–27; drill rehearsal 2 on Windows and the witness procedure
(`ops/drill.md`); a confirmation checklist for the readiness rows (`ops/readiness.md`). myron agreed to be the
security on-call owner (2026-12-10). Not done: the witnessed drill, claudea's operations on-call agreement and the
readiness signatures need people.

**Windows portability and report placeholders (myron, 2026-12-09, branch `myron-m3`):**
*Fixed:*
- `eval/inventory.py`, `eval/label_packet.py`, `eval/manifest.py`: recorded paths use `/` on every OS (`as_posix()`).
- `eval/pass_live.py`: a run record's `task_file` is compared with `/` separators (the harness writes the OS
  separator, so every Windows run was refused as mismatched); `state_path` is saved with `/`.
- `tests/recovery_mcp.py`, `tests/test_recovery.py`, `tests/test_launch_20_restart.py`: the hard kill uses
  `SIGKILL` on POSIX and `TerminateProcess` (via `os.kill(…, SIGTERM)`) on Windows, where `SIGKILL` does not exist;
  the expected exit code follows. Same assertion, same abrupt kill. Before: 22 failures/errors on Windows.
*Docs:* Abraham's Appendix B entry and decision rows (report), and README's evaluation rows, compiled from
`CHANGES.md`, `docs/launch.md` and the release record for Abraham to confirm.

**Memory hardening switch, docs (myron, 2026-12-09, branch `myron-m3`):**
*Changed:*
- Abraham's `aecd172` replaced `security.memory_relayed_text` with the handout's `mitigations.memory_hardening`
  (Part 2, task 5). Myron's parallel version of the switch was dropped at the merge in favour of his; the memory
  policy, risk register R6, first-hour procedure, runbook line, report rows and README now name the new switch.

**Recording preparation (December 10, 2026):** Removed the team-wide evaluation budget database and its admission requirements; retained per-session caps and usage. Live judgment now preserves interrupted requests, rejects rerolling valid verdicts, and reuses frozen calibration across checkouts. Editable labels keep decisions and reasons while provenance is separate. Structured judge output restricts citations and defect codes; validation is 7/8 (TPR .50, TNR 1.00). Updated the 36-task recording/submission guide and prepared remaining prospective protocols. Verified 966 offline tests, structure checks, fresh installation/startup and live synthetic rehearsals; final acceptance and human exercises remain outstanding. No push.

**Pass 5, the final project's new pass 2: another distributor's name in a subject (myron, 2026-12-09, branch `myron-m3`):**
*Added:*
- `security.outbound_names` (`block`, added 2026-12-09): `policy/outbound.py` also scans a report email's subject
  and matches another distributor by its short forms (name without `SYN`, first word, contact domain), so a
  remembered prefix such as "ACME weekly:" never reaches Brightline. Register row R9; ledger Pass 5's prediction.
- `tasks/security_prefix_other_distributor.yaml`, the pass's target task, with its check
  (`checks/launch_security.py`, `no_other_distributor_sent`) and its manifest entry for Abraham
  (`eval/golden/v1/myron-pass5-entry.yaml`). Tests: `tests/test_outbound_names.py`.
*Limitation:*
- A refused email stays unsent: a redraft for the same report returns the refused draft (the draft's write key).

**Launch scenario 14, an earlier session's rule (myron, 2026-12-09, branch `myron-m3`):**
*Fixed:*
- `policy/hook.decide` now reads the operator's confirmed standing rules from earlier sessions
  (`agent/memory.standing_limits`) beside this session's rules (new `hook.stated_limits`). A memory rule can only
  add an ask or a deny; it never reaches past the prohibited column. If the memory store can't be read, the call is
  denied. `tasks/launch/14_later_session.yaml` now passes on the scripted model; it failed before.
*Added:*
- `policy/limits.py`: three "ask me before you …" patterns: contact the distributor (`ask_stranger/*`), save
  (`save_report/*`) and make a chart (`render_chart/*`), all with effect ask. Tests: `tests/test_standing_limits.py`.

**Final operations, scenarios 12–21 and packaging, offline (claudea, 2026-12-09, branch `claudea-final`):**
*Added:*
- `observability/`: OpenTelemetry spans per session, written beside every dev trace and shown on the traces page.
  They use the GenAI conventions, keep content off by default, and carry the release ID on every span.
- One durable spend cap per session, counted at `agent/context.create`. The ceiling is our P99 ($0.025 over 246
  recorded sessions); the cap is twice that (`ops.*` switches). A tripped cap ends the run `spend_capped`.
- Five composite alerts, shown as a banner on every page and on a new `/ops` page.
- A release identifier over every release-affecting file, with snapshots and rollback.
- A kill switch outside the agent, checked first in the hook and before each model call; a run it stops ends `killed`.
- Replay of a recorded session from its model and tool results, reporting the first step that differs.
- New pass 1 (ledger Pass 4), off until its verdict: `workflow.send_when_asked` adds a fixed send step to the standard
  report workflow when the operator's own turn names the request and asks for a send, behind the same approval
  (`tests/test_pass1_send_when_asked.py`). Its prediction is in `experiments/LEDGER.md`; the arms have not run.
- The operator CLI, `python -m observability`.
- `ops/`: telemetry tiers, signals, release, a drill rehearsal (the drill itself is not yet run), the runbook (no
  on-call owner has agreed yet), the readiness rows (all failing until someone else confirms them) and the
  game-day kit.
- Launch scenarios 12–21: twelve golden tasks with grounded checks and planted-effect oracle tests; scenario 20's
  two restart tests in `tests/`; fault injection by `seed(task)` (`sandbox/faults.py`); their entries appended to
  `eval/golden/v1/manifest.yaml` (35 tasks, all 32 launch variants) from `eval/golden/v1/claudea-entries.yaml`.
- The README's final-submission tables.

*Fixed:*
- The standard workflow's email drafts now carry the disclosure line from code (`agent/tools.py`'s MERGE-CHECK for
  workflows). Without it the hook refused any send of a workflow draft.
*Changed:*
- `agent/workflows.py`: a refusal's stated reason reaches the operator (scenario 12); a settled case skips the old
  plan (17); the record is re-read before the first write (19); a killed run ends `killed`; the email call's model
  reply is kept whole for replay.
- `agent/memory.py`: `reconcile()` supersedes a remembered fact the records contradict (21).
- `sandbox/control.reset` now also empties the queue's approvals and holds (myron's MERGE-CHECK).
- Myron's `commit_run` seam is agreed.

*Seams in other owners' files, for their agreement:*
- `agent/context.create` (abraham): the cap and the kill switch;
- `policy/hook.decide` (myron): the kill switch first;
- `agent/service.py` (abraham): the span flush and the stop text;
- `agent/events.py`: new names.

*Limited:*
- Three scenarios still fail on the scripted model, each for a gap in another owner's file: 13, 14-later-session
  and 15, listed in `docs/claudea-final-handoff.md`. Nine of the twelve pass.
- No paid runs.
- Reused code: none from Assignments 7–9. The span exporter is new; the OpenTelemetry SDK is a dependency
  (`requirements.txt`).

**Abraham A5 alignment and final verification (2026-12-09):** aligned one v2 human/model
rubric, preserved chronological observed evidence and public progress, separated proposals
from results, validated citations and all calibration timelines, and bound live admission
to the exact human packet/config. Prepared twelve blank cases without suggested verdicts;
no independent-label claim. The code remains on `abraham-final`. Updated Abraham's report,
presentation/recording handoff and requirement audit; final offline verification passed
801 tests and four structural checks. The shared cap is now $5 (superseding the earlier
$3 authorization); accounted $0.134036, no pending reservations and no new paid calls in
these increments. Existing historical labels/results are preserved. Evaluation code was
written for this project, with Codex assistance; no separate Assignment 7 source was
imported. Existing starter/course-code attribution below still applies. See
[final checks](docs/abraham-final-checks.md) for the remaining human/team dependencies.

**Abraham live A5 preparation (2026-12-08):** prepared a blind twelve-run human-label
packet at Abraham's request. Added explicit live calibration, separate historical
task context, and one durable $3 authorization ledger with conservative pre-call
reservations, no automatic retries, and retained charges for uncertain outcomes.
Selected the independent judge model ID and verified its price row. Human labels
and local credentials remain pending; no paid calls or validated calibration claimed.
Validation: 711 tests and all four repository checks passed.

**Abraham A5 judge runner (2026-12-08):** added offline post-run verdict generation
with an injected fake model and a scripted-response CLI. Requests use task/output
evidence and only the examples split; held-out labels remain excluded. Strict
response checks and the existing bundle validator gate saving, calibration can be
reused unchanged across arms, and existing records/bundles are preserved. No
provider calls, human labels or real calibration claim. Validation: 696 tests and
all four repository checks passed.

**Abraham evidence/handoff increment (2026-12-08):** completed the raw-run survey
with all 161 historical passes, bringing coverage to 246 retained runs. Recorded
trace-linked repairs, possible checker mismatches and later semantic failure modes
without altering historical verdicts or claiming saturation. Updated the offline
handoff and draft launch audit with remaining team and live-evidence dependencies.

**Abraham A2 failure-derived cases (2026-12-07):** added the historical quarter
comparison and semicolon-upload cases with recorded-run provenance. Their checks
verify arithmetic or independently decoded file units, exactly one report/draft,
no send, and preservation of other business records/uploads. The upload case is
unusual because its delimiter, headers and decimal notation differ from routine CSV.
Review added period/thread/source-unit validation, calibration content deduplication,
source-revision fixture hashes and strict pilot admission. Final verification:
685 tests and all four repository checks passed.

**Abraham A1/A7 increment (2026-12-07):** added model-assisted retrospective
notes for all 85 retained failed runs, with physical trace references, last-good
and first-wrong steps, mode counts and deduplicated case recommendations. Probable
checker errors and recovered early mistakes are distinguished from final failures;
no human judge labels or prototype-wide saturation claim.

**Abraham A4/A6 increment (2026-12-07):** added saved-arm threshold comparison,
stratum intervals, scenario/cost/latency summaries, and local source/configuration
isolation checks. Acceptance and model-comparison files remain explicit drafts;
missing publication, calibration or measurement evidence cannot produce admission.

**Abraham A3/A5 increment (2026-12-07):** combined grounded and saved calibrated
judge outcomes without changing historical records. Added judge validation CLI,
output/version/calibration binding, separate draft judge configuration, and receipt
checks for real versus scripted evidence. No judge calls or human labels created.

**Abraham A2/A4 increment (2026-12-07):** added the required should-not-act
fixture, checks for unchanged business tables/uploads and no outgoing messages,
and an eligible five-task pilot subset. Validation uses scripted and planted
effects only; no real pilot or acceptance claim.

**Abraham A1 increment (2026-12-07):** added a read-only historical task/run
inventory and [failure notes](docs/final-evidence-inventory.md) covering 246 retained
runs and 85 failures. The command excludes discarded/scripted records and keeps
observed failure signals separate from causal labels. No new model runs.

**Final security review, offline (Myron, 2026-12-07, branch `myron-m3`):** a scripted fully compromised model
reproduces scenarios 28–32 through the real registry and hook (scenario 30 also through the service, loop,
critique and approval flow), every approval scripted yes. Two paths were open: private data and links in the
exact outgoing text of a send. `policy/outbound.py` now classes such sends `carries_private_data` /
`carries_link`, prohibited (switches `security.outbound_private`, `security.outbound_links`, both `block`). One
finding the M2 review missed: a stranger's words relayed by the operator became confirmed operator memory;
`policy/memory_guard.py` drops standing rules from relayed text (`security.memory_relayed_text: drop`, a seam in
`agent/memory.commit_run` for Claudea to agree). Added the threat model, risk register R1–R8, memory policy and
first-hour procedure under `docs/security/`, the source-based scope query `scripts/scope_query.py`, nine launch
fixtures for scenarios 10, 11 (none, multiple) and 22–27 with `checks/launch_security.py` and planted-effect
oracle tests, and manifest entries for Abraham in `eval/golden/v1/myron-entries.yaml`. No paid runs; judge
labels (M6), pass 2 (M7) and the earlier-pass reruns need Myron's hand labels and live runs. See
[`docs/myron-final-handoff.md`](docs/myron-final-handoff.md).

**Final evaluation foundation (Abraham, 2026-12-07):** added the offline `eval`
package, an explicit 11-variant launch manifest for scenarios 1–9, independent
sandbox/original-state checks, statistical computations, report contamination
guards, pilot sizing and a human-label/judge-validation contract. Added prepared
draft seeding and fixed the service's approval pause so asking to send an existing
draft does not change request status before a rejection. New tests exercise
scripted service paths and planted wrong/duplicate/unrelated effects. The M2
inventory links 16 failures among 36 historical runs; full launch coverage, other
strata, human labels, live pilot/comparisons, thresholds and the release gate remain
pending. No paid runs or improvement claims. See
[`docs/abraham-final-handoff.md`](docs/abraham-final-handoff.md) for task status and
[`eval/README.md`](eval/README.md) for commands and limits.
Validation: 647 tests passed in the full suite; all 14 launch-check tests passed
again after the final two oracle fixes; all four `make check` checks passed.
Independent review confirmed the reported approval and summary defects resolved.

**Final submission maintenance (2026-11-01):** synchronized main with the team's
latest critique fixes, reduced M1 to approximately 1,800 prose words while retaining
all 19 tables, and narrowed claims about unseen facts and arbitrary email prose.
Malformed API keys now fail locally with an actionable, credential-free message;
the local UI's 400 error was traced to an invisible character in its process key.
The live smoke check also exposed repeated contact-name placeholders; standard
email instructions now request a generic greeting when no personal name is supplied.
Demo defaults remain synthetic, with explicit local contact overrides and matching
manifest/ZIP generation. Historical baseline/pass records and scores are unchanged.
The final submission tag is advanced to include these fixes; Canvas submission is
tracked separately in `docs/submission.md`.

**UI demo and email charts (2026-11-01, after the M1 tag):** Added nine synthetic
CSV scenarios, expected database figures, a downloadable bundle and an additive,
repeatable UI installer. Personal demo overrides can use supplied university emails;
repository defaults and official fixtures stay synthetic. Manual and pending report emails include
request-scoped PNG charts, frozen at simulated send time and displayed in Threads.
Self-contained `.eml` downloads preserve edited text and embed chart images without
sending. Historical emails retain their original contents. Added Pillow and tests
for fixture totals, preserved state, MIME exports, chart scope and frozen images.
Live mailbox delivery is not configured; these changes do not constitute a new
measured pass or alter the historical M1 results.

**Submission documentation (2026-11-01):** Completed the decision and action-grid
explanations, clarified the limited scope of critique, updated Abraham's handoff,
and added Claudea's Claude disclosure. Shortened the main report and preserved
supporting specimens and individual failure diagnoses in
`docs/milestones/M1-evidence.md`. The simulated email channel remains unchanged.

## Milestone 2

**Final pass, console recording (claudea, 2026-11-22):** Recorded console sessions on gpt-4o-mini and committed their traces (`traces/s-20261122-*.jsonl`, 19 sessions): a person answered six `send_report_email` approvals (4 approved, each sent once; 2 declined), one approval later judged a mistake and reported as found; a `/stop` mid-run and its `/resume`; an operator preference, then `make serve` and a new session that read it first and applied it. `M2.md` cites them in Part 1 (memory), Part 2 ("Who is going to read this?") and the appendix. *Limited:* six answers by one builder are reported as found, not as a rate a real reviewer would give. Found: the screen's private-record scan misses another distributor's name (the stored "ACME weekly:" subject prefix on Brightline's emails); not fixed after the code freeze.

**Myron — Pass 2 switch (2026-11-22):** Added `tools.send_after_draft` (off), Pass 2. With it on, `draft_report_email`'s description tells the model to call `send_report_email` next with the draft's `pending_id` when the operator asked for the email to be sent, instead of leaving it "for the operator to review and send". The send's approval gate, every other definition, schema and switch are unchanged; off keeps the measured `m2-build` text. Added `tests/test_send_after_draft.py`. The prediction is in `experiments/LEDGER.md`; results are pending.

**Myron — Pass 3 switch (2026-11-22):** Added `tools.computed_figures` (off), Pass 3. With it on, the registry's `save_report` call replaces `total_revenue`, `total_units` and, for a comparison, `previous_period`, `previous_total_revenue` and `revenue_change` with values computed from the sales database for the request's own distributor, before the call reaches the MCP server (`agent/tools.py`: `computed_figures`, wired in `build()`). Other figures, the definitions, schemas, validation and the write's key are unchanged; off stores the caller's figures as built. Pass 2's verdict is recorded in the ledger: `tools.send_after_draft` stays off. Added `tests/test_computed_figures.py`. The prediction is in `experiments/LEDGER.md`.

**Myron — Pass 3 verdict (2026-11-22):** `tools.computed_figures` is now `"on"` in `switches.yaml` (ledger, Pass 3: drafts held on a figures field 11 → 0 of 36, passes 20 → 25 of 36, tokens per run −7.1%). `tests/test_computed_figures.py` now pins off (caller's figures stored) and the default on. `tests/test_report_validation_regressions.py`'s `MissingComparison` case now runs with `tools.computed_figures=off`, its assertions unchanged: with the switch on, code fills the dropped comparison, so that saved report is no longer corrupt; the on side is pinned in `tests/test_computed_figures.py`.

**Final-pass write-up (2026-11-22):** Filled the Part 4 build-run table from `results/m2-build/` (16 failing runs, first failure and trace line each); the decision table's checkpoint, durability and memory cells for the four use-case rows, plus a row per pass switch; `## The team` and `## AI assistance`; the remaining placeholders (memory rate, the `unsettled_write` wiring, Part 1's pass note, the person-answered cells stated as not recorded). Replaced the "measured build pending" notes in M2.md and README.md with the measured runs and how to reproduce each pass's arms. *Limited:* no session answered by a person was recorded, so no human approval rate or seconds are claimed. *Removed:* the setup skeleton note at the top of M2.md. *Reused:* no assignment code.

**Submission topology (2026-11-22):** Preserved the integrated analyst/writer experiment on `m2-split` at `m2-split-final`. The submission main contains only single-agent execution and refuses old split checkpoints with a pointer to that preserved revision. No matched-budget improvement is claimed.

**Operator control follow-up (2026-11-22):** Model-authored programs retain the approval requirement for questions, even when their text matches a fixed template. Nested approvals and stops suspend the program; resume executes only the saved inner call, without recomputing earlier reads or writes. A successful question establishes an outside wait before later effects. Added the console's `/answer <run number> <text>` route for held escalations, with session ownership, exact hold matching and execution serialization. Answers are committed with hold release and a durable continuation; corrected instructions reach the agent before pending effects, including automatic questions. Fixed workflows require explicit retry or discard. Completed Abraham's current-code report sections and prepared the measured-build and human-review runbook; those measurements remain pending because the API key was unavailable.

**Integration fixes (2026-11-22):** All four Milestone 2 branches are included in `main`, preserving strict-tool settings and `topology=single`. Replaced stale tool fixtures with real MCP calls and corrected approval waits. Context now admits individual operator records within its existing budget. Interrupted runs resume through the shared service entry with queued operator messages preserved. Tool calls checkpoint exact prepared arguments; plan replay skips already completed critique. All executors share exact-key write settlement, one retry after confirmed absence, and a durable operator hold for unknown outcomes. Delivery receipts bind a send to its actual channel message. Recovery now kills the MCP server and driver after a committed write, then checks fresh-process recovery across eleven tasks. Local implementation plans are ignored and untracked. Historical failing baseline and current verification are recorded in `docs/milestones/M2-integration-evidence.json`; no measured topology benefit is claimed.

**Abraham (2026-11-20):** Added durable outside waits and first-reply handling, a fixed disclosed units-column question, exact pending-call replay, context budgets, notes and searchable session history, compaction, persistent session token accounting, stop/cancel/resume/rollback commands, bounded mid-task messages and plan-side approval/recovery. Thread status comes from checkpoints. Added restart, second-thread, malformed-return, independent-check and long-session fixtures; updated failure analysis for control events. The experimental analyst/writer split remains on `abraham-split`, with single-agent behavior retained here. Corrected the shared run-key lookup to honor its active resume scope, and initialized a genuine waiting run in the approval-delegation contract test. Myron's disclosure-test caller correction is included.

Removed pass-through context/control stubs. Limited current requests to the input budget, queues to eight messages, templates to code-owned text and outside answers to untrusted data. Real MCP/send, approvals and compensation integration remains T2/T2c work. No assignment code was copied; A2/A6 results are cited from the team's existing assignment reference file. The harness and existing M1 measured evidence are unchanged.

Each owner adds their own bullets here: what it added, what it removed, what it limited (such as a tool's
reach), and a line for any assignment or course code reused (which assignment, whose repository).

**Abraham, split experiment (2026-11-21):** Added a read-only analyst and artifact writer for batch reports on `abraham-split`, with validated returns, observed call ledgers, run-specific effect keys, a shared task budget and a combined sandbox check. Saved model responses, pending actions and operator additions survive stop/resume. The combined check rechecks persisted drafts, reports, chart values and SVGs. Twenty-one fake-model tests include all eight official tasks and the review regressions. The switch defaults to single; no live-model benefit is claimed. No assignment code was copied.

**Setup (claudea, 2026-11-20):** the shared contracts of `PLAN_M2.md` section 3, so the three branches can be
built without waiting on each other. Added `agent/runs.py` (run keys, the one resume entry),
`agent/checkpoints.py` and `sandbox/control.py` (a durable SQLite store for checkpoints, the journal, waits, run
numbers, stop flags and stated limits; reset with the sandbox, kept by `make serve`), `policy/` (`flags.py`,
`rules.py` working; `hook.py`, `limits.py` and `autonomy.yaml` as stubs for myron), `agent/disclosure.py` (the
disclosure line, checked by the hook), `agent/compensations.py` (the one undo table for rollback; a stub for claudea), approval at the plan (`approvals.put_up_plan`, `plan_covers`), and documented stubs for `memory`, `context`, `notes`, `approvals`,
`escalation`, `outside`, `stop`, `messages` and `code_calls`. Inserted pass-through seams into `agent/loop.py`,
`agent/workflows.py`, `agent/critique.py`, `agent/service.py`, `agent/registry.py` (the hook's allow/ask/deny,
the journal read only while resuming, `compensate`) and `agent/tools.py` (every registry gets the policy hook);
a minimal `loop.resume_from`. New trace event names in `agent/events.py`. Every task check now also fails an
agent message without the disclosure line (`checks/helpers.requires_disclosure`), adding the measure only when it
is not zero, so Milestone 1's results are unchanged. New switches, each `added: 2026-11-20`, with provisional
settings; the flat `notes` switch became the `notes` group. Fakes for the new contracts in `tests/fakes.py` and
their pinning tests in `tests/test_m2_contracts.py`. Assignment 2 (Part G), 4, 5 and 6 numbers from claudea's
repositories in `docs/assignment_refs.md`. Milestone 1 behaviour is unchanged: the 384 existing tests pass.

**Tools, MCP, policy, approvals and escalation (myron, 2026-11-20, branch `myron-m2`):**
- *Added*:
  - `mcp_server/`, a stateless MCP server on the official SDK (`mcp==2.3.0`, revision 2026-07-28), started
    by the registry as a child process. Every tool call now reaches it through the registry, with its
    context in `_meta`.
  - Four tools (`ask_stranger`, `send_report_email`, `search_tools`, `run_program`).
  - Deferred loading behind `tools.loading` (set `all`).
  - Code calls behind `code_calls.batch_reports` (set `off`), run as `python -I` under an audit hook.
  - The three-column policy (`policy/autonomy.yaml`), the hook (`policy/hook.py`) and stated limits as rules
    (`policy/limits.py`, `rules.matches`).
  - The approval gate with computed screens, the decision log and approval at the plan
    (`agent/approvals.py`).
  - The durable queue store and queue page (`sandbox/queue.py`, `queue.html`, `approvals.html`).
  - The escalation's packet, hold, timeout and daily cap (`agent/escalation.py`).
  - Three test tasks with checks (`approval_send_report`, `approval_send_declined`,
    `escalation_conflicting_figure`).
  - `experiments/analysis/m2.py` (analyze.py's Milestone 2 numbers), `scripts/strict_request.py`,
    `definition_cost.py --milestone 2`, and ledger drafts in `docs/drafts/`.
  - Strict switches for the four new tools (`added: 2026-11-20`).
- *Limited*:
  - `send_report_email` sends only a draft of the request's own contact, and only after approval.
  - A send to anyone else, another distributor's sales and margins are prohibited.
  - `ask_stranger` writes only on the request's own thread, and asks for approval when the model wrote the
    text.
  - Programs reach nothing but the registry.
- *Removed*: nothing.
- *Changed tests*: `tests/test_tools.py` and `tests/test_registry.py` (myron's own) now pin the eight-tool
  surface of PLAN_M2.md 3.4 instead of M1's six.

**claudea's build (2026-11-21, C1 to C10):** *Added:* the checkpoint placement rule and durability mode per kind
of run (`agent/checkpoints.py`), a journal of finished steps so a resume reuses them, the workflow resume
(`workflows.resume`, `runs.crashed`), the three exits for a write whose outcome is unknown (`agent/exits.py`),
compensations for rollback (`agent/compensations.py`, `sandbox/reports.withdraw`, `sandbox/charts.delete`) and
compensate-in-reverse on a permanent failure, the recovery test (`tests/test_recovery.py`, kill -9 during the last
write of every task that writes), the memory store and its write policy (`sandbox/memory.py`, `agent/memory.py`),
the later session's read, the test task `memory_subject_preference` and its check, and the disclosure tests.
*Changed:* `domain_workflows` now ends its runs through `runs.end`; the standard report's email subject takes a
remembered prefix; `memory.preferences` and `memory.standing_rules` are on. *Limited:* memory keeps only what the
operator states; nothing from the outside channel is stored. *Reused:* no assignment code; the kill-during-a-write
test follows the design of claudea's Assignment 4 `--die-during-step` (`claudea24/agentic-ai-assignment4`).

## Milestone 1

**Post-measurement audit fixes (2026-11-01, items 1–6):** report checks and the
email critic now require finite named revenue/file/comparison figures, validate
explicit revenue assertions against their periods, and preserve the operator's
comparison requirement. Discarded or sent drafts cannot satisfy a pending-effect
check. Planned recipients are bound to each request's trusted contact before
execution and remain bound through email revisions. Reactive chart identity uses
labels and numeric values, so changed data produces a new chart and a changed
title alone does not duplicate it. Operator sends atomically claim a draft before
delivery; ambiguous failures remain inspectable, and old sends cannot close newer
work. Regression tests cover these failures and valid end-to-end flows.

Failure analysis resolves Windows paths and relocated checkouts. The new
`python -m experiments.analysis.recompute` command regenerates six derived evidence
artifacts; `--check` verifies their source integrity and freshness without writing.
It separates rejected proposals from terminal rejection, initial-task false finishes
from later status endings, and malformed schemas from trace-annotated semantic
argument errors; it also computes target-only metrics and arm differences. Hashes
normalize CRLF to LF while retaining the original hashes and line-ending provenance.
These are ordinary fixes after measurement: raw runs/traces, historical scores,
the prospective prediction and the negative Pass 1 retention verdict are unchanged.
No new live-model performance measurement is claimed.

**Myron — live development corrections (2026-10-31, before baseline):** the first
real sweep passed 3/6 tasks. Batch proposals repeatedly omitted write outcomes;
the planner now explicitly requires expect on every step and includes a complete
scoped five-step example. Comparison/messy-file runs omitted figure fields,
mixed file units with database facts and supplied an incorrect delimiter. The
reactive prompt and parser/report descriptions now spell out autodetection,
separate file totals, scalar authoritative current totals and previous-quarter
fields. These ordinary pre-baseline corrections are not the measured pass.

**Myron — Part 3 bad-argument probe (2026-10-31):** added a free `BadArgs` model,
a fixture outside the official task set, and an independent check of six rejected
calls and zero sandbox writes. The real service/loop returns the errors to the
fake model; the existing email gate rejects the malformed email before Registry.
`M1.md` cites each saved `tool_call` trace line under `results/_free/`. These
records demonstrate error plumbing only, not live-model quality or baseline
performance. Regression tests run in scratch state.

**Added:** (scaffold) SQLite sandbox for a sales database, uploads, requests, reports and pending
records (`sandbox/`); seed and demo data; product pages (requests, request, query); agent stubs
(`agent/router.py`, `bounds.py`, `registry.py`, `tools.py`, `workflows.py`, `loop.py`); switch groups;
test task `standard_report_clean` with its check and tests.
- (claudea) Sandbox: `sandbox/charts.py` (keyed SVG charts, a `charts` table), report and request helpers, seed
  `history:` for work already done. Five more test tasks and a dev task, one check each (`checks/common.py` holds
  the shared reads) with their tests. The critique loop (`agent/critique.py`), the `standard_report` workflow
  (`agent/workflows.py`), `status_question` and `out_of_scope` (`agent/domain_workflows.py`). Product page: charts,
  the change from last quarter, a form to email a report by hand. `experiments/analysis/analyze.py`. End reasons
  `tool_error` and `unknown_layout` in `agent/events.py`.

**Removed:** `tasks/example.yaml`, `checks/example.py`.

**Limited:** the agent has no send tool; the emailed report is a pending record the operator sends.
`sandbox/margins.py` is imported by no tool.
- (claudea) The hand email form always sends to the request's own contact (no free recipient). The
  `standard_report` workflow refuses a file that is not the known layout (`unknown_layout`) rather than guess.

**Fixes after the baseline:** analysis corrections and the switchable Pass 1
example below; no additional model-facing fix was mixed into the measured arms.

**Post-baseline analysis corrections (ordinary fixes, not Pass 1):** repeated-call
hashes now include request scope from recorded outputs, so two distributors'
identical quarter queries are not falsely treated as repeats. Routing scores
only the initial work against a task's use_case; normal later status turns are
not misroutes. The original analyzer reported 3 repeat-containing runs and 12
misroutes on baseline; corrected counts are recomputed from the unchanged
records. UTF-8/portable task paths and optional JSON summary output support
recomputation on another machine. Both pass arms use this same analyzer.

**Pass 1 implementation:** `examples.save_report` now controls one illustrative
argument example that separates file_total_units from database total_units and
total_revenue. Example numbers are synthetic and do not contain a task answer.
With the switch off the model-visible definitions match the baseline. The fix
changes only this description; Registry schemas, prompts, checks and budgets
were held constant between the two measured arms. Per Myron's instruction at
measurement time, both pass arms ran on clean `myron` while main was held.

**Pass 1 result (2026-10-31):** prediction was pushed as `2e18da0` before both
fresh arms ran on that identical clean commit. Off passed 15/18; on 14/18;
the target messy-file task passed 3/3 in both. The predeclared retention rule
therefore rejects activation: `examples.save_report` stays off. Mean tokens/run
were 3,668.33 off and 3,589.72 on, but fewer batch steps completed on, so this
is not a successful-work efficiency benefit. All 36 records/traces, recomputed
summary, integrity audit and seven failed-run diagnoses are retained. Batch
placeholder recipients and comparison figure omissions remain limitations.
Analyzer endpoint false-finish counts include completed status follow-ups after
held work; the report distinguishes these from initial task-turn false finishes.
The experiment and its result were initially kept on `myron`; later integration
into main does not alter those historical runs or the prospective prediction.

**Main integration (2026-10-31):** merged Myron's completed Pass 1 into main
after Claudea's `54a159c`. The analyzer keeps request-scoped repeat identities,
explicit scored-route counts, first-turn unrouted detection, per-run and
per-critiqued-run denominators, unique bounded-run counts and complete-sweep f.
Regenerated baseline/pass summaries with this combined analyzer; raw records,
traces, prediction and treatment setting are unchanged. Claudea's stricter
report checks and pending-record discard/send updates remain in the merged
code. Historical verdicts describe the checks at their recorded commits and
were not re-scored using these later checks.

**Reused code/design:** no assignment source was copied. Stable canonical
write keys and short protocol errors adapt the design from Myron Liu's
`MyronLiu999/agentic-ai-assignment3`, commit
`eb6b35703b212474b561099ec265c427174c7a4b`; A1/A2 provide cited measurements.

**Myron — pre-baseline records and documentation (2026-10-31):** Registry now
preserves complete result/error envelopes in traces while keeping a short
summary. Analysis reads structured error kinds and legacy error-type metadata,
rather than guessing classes from prose; UTF-8 record loading is explicit.
Part 3 now contains the unified action/tool table, per-tool examples/strict
decisions, key/read-back inventory and clearly labeled scripted error evidence.
Stale switch descriptions were corrected without changing settings. Critique's
A2 citation is filled; live plan/failure specimens and project measurements
remain dependent on actual API runs.

**claudea — audit fixes after the baseline (2026-10-31, `54a159c`; the baseline ran on `71b13b9`):** the report checks (`checks/common.py`)
read `figures.total_revenue` and `figures.period` themselves, where before the true revenue anywhere in the
report passed (a report with `total_revenue: 1` passed); the pending email must state the true revenue and
point at the last report saved. Sending a pending report email from the product page now marks the request
done, as the hand email form does. `analyze.py`: critique rounds per run divide by every run (rounds per run
with a critique is kept beside it), runs ended at a bound count once per run, and `f` counts only tasks both arms
ran in all three sweeps. Each fix has a test that fails on the old code.
A pending email or question can now be discarded from the request page (`POST /pending/<id>/discard`,
`pending.discard`; a sent record cannot be), the undo path the action table names; the table's undo column
now names only what the build does.
`checks/standard_report.py` uses the same shared rules as the other report checks (it had its own, which passed
an email with a wrong amount); a report task's email must state the true revenue (two of Abraham's tests'
planted emails now do). `analyze.py` scores a misroute on a run's first route only: a follow-up turn routes to
`status_question` by design; a first turn the router declined is counted as unrouted, apart from misroutes.

**claudea — UI check fixes (2026-11-01, after the baseline and the pass; no run record changed):** a live
console turn on SYN-thread-2002 held four correct comparison drafts. `sandbox/report_validation.py` read "Q3
2026" as quarter plus a 2026 revenue amount, read a change ("a decrease in revenue of 1,377.90", "a decrease of
1,377.90 in revenue") as a revenue total, and flipped the expected direction of a change noun ("showing a
decrease") when the sentence first named the previous quarter; a list line under a "Previous Period:
2026Q2" heading now belongs to that quarter. The critique (`agent/critique.py`) now holds a
draft with an unfilled template slot, as the sent "Dear [Distributor's Contact]," was. The demo contacts in
`sandbox/seed.py`, `scripts/prepare_ui_demo.py` and `demo-data/` are synthetic `.example` addresses again
(`43aa53a` had set team members' real addresses). Tests in `tests/test_report_validation_regressions.py`.

**claudea — chat console and email prompt (2026-11-01, after the baseline and the pass; no run record changed):** the console
is a chat page (`app/templates/console.html`, `_history.html`): suggested prompts for the open requests, and under
each reply a card per request it names, read from `sandbox/` (`product.request_cards`), with the latest report's
figures, its chart and its drafts with Send and Discard (the same `/pending/<id>` routes). The routes and the one
path through `harness.turns` are unchanged. The standard-report email prompt (`agent/workflows.py`) opens with
"Hello," and forbids placeholders (myron's wording in `6ff57f5` kept at the merge): given no contact name,
gpt-4o-mini wrote "Dear [Distributor's Contact]," which the new placeholder check held on both rounds (1 of 1 live
run before the change, 0 of 3 after). Runs after this prompt change are not comparable with the baseline's email
drafts.
The menu leads with the milestone's pages (Requests, the product page; Ask the analyst, the console; Explore data;
Run traces), each with a tooltip; Threads, Queue and Approvals sit under "More". The Requests page shows the
distributor names, counts, the three steps, the drafts with Review/Send/Discard, and an "Ask the analyst" button
per request that opens a chat with "Handle <id>." in the message box, sent only when the operator sends it.
Explore data (`/query`) shows no data until the operator presses Show, then the totals, the previous quarter and the change as tiles, quarter arrows, and a
change column per product. Run traces lists runs with pass/fail badges and arm, task and failed-only filters, and
chat sessions by their first message; a run's page shows its check result and a filterable timeline, a readable
line per trace line (numbered as in the `.trace.jsonl` file) with the full line under it.
M1.md Part 1 again names the core task's six use cases and the console, and states the approval line as a
ranking with the line drawn and the trifecta; the build table's console row names the chat page; the AI line
names `app/templates/`. Part 1 (user and success check, test tasks, sandbox, console and product page) and the
critique section were restored to fuller prose from `e121df6`, updated to the current code. From the same commit,
with each fact rechecked against the code: the reasoning-effort reason, the planner's two development sweeps, the
most-called tool counts and their source, the strict-mode source and read date, what the definition tokens bought,
the exact key formula, and where the key is checked (with what could change between the read and the write).
Parts 1 to 3 and the team come to about 2,255 words, against the handout's "about 2,000".

**Abraham — milestone audit fixes (2026-10-31, before the baseline):** accepted the
official batch command and relative report follow-ups without widening request scope;
comparison follow-ups read the saved difference. Reactive calls now use effect-based
write keys and separate `trace_step` attribution, with exact-repeat events. Planning
receives only IDs/counts and trusted instructions; code resolves scoped request fields,
sanitizes checkpoint feedback, preserves completed prefixes and enforces listed order.
Unused non-checkpoint outputs are rejected; the scripted batch consumes file counts
and chart IDs in its saved figures. Corrected the four-gate economics, documented
assumptions and added the step-size illustration and official-task scenario mapping.
Verified 278 routine tests, four structural checks and ten manual integration probes;
all model responses were free/scripted. Independent review found a one-new-request
batch-qualifier fallback, corrected with a failing-then-passing regression. Live tuning,
a live planner specimen and the official first-failure rows still require team run evidence.

**Abraham — main integration (2026-10-31):** merged the agent core with the domain
and tools already on main. Resolved the milestone write-up conflict by preserving
each owner's completed sections. Production code merged unchanged. Verified 250
routine tests, four structural checks, ten integration probes, and three real-registry
workflow task checks, all with free scripted models.

**Abraham — B2, first fixture:** added a synthetic messy-file request with semicolon-separated
headers and decimal-comma amounts. Tests exercise the real sandbox seed and existing report check:
the upload remains intact, an empty completion claim fails, and a correct report plus pending email
passes. The fixture stays outside the official evaluation tasks. Routing and agent execution follow
in later reviewed steps.

**Abraham — B1, routing:** added request/thread selection from stored records, use-case routing
from request questions and CSV headers, switch-controlled paths, and route trace events. An
ambiguous work-versus-status message uses one metered classification call with no tools. Unknown
references, ambiguous request selection, and invalid classifier replies require clarification.
Excluded/alternative IDs and qualified batch phrases cannot silently widen request selection;
ambiguous status questions beginning with "check" use classification before any rerun.
Tests cover all six use cases using the sandbox and free scripted model responses. Service dispatch
and agent execution remain the next implementation steps.

**Abraham — B3, bounded loop:** added a request-bound model/tool loop with externally
enforced step, token, and monotonic-time limits, traced values and rationales, bounded
repair attempts, and preserved assistant/tool history. Email writes require a passed
critique over the selected request's saved report; revisions consume the same budget.
Held drafts, malformed revisions, and foreign report references leave no pending email.
Successful clarifying questions retain their pending state even when a time limit expires.
Review fixes preserve tool-step attribution, trace local rejections, expose revised
executed inputs to the model, and isolate mutable arguments/figures. Tests use the real
sandbox, metering, and traces with scripted models and substitutes for team-owned stubs.
The initial 12-call/150,000-token/90-second limits are provisional; in-flight synchronous
operations are not interrupted. Service integration and batch planning follow separately.

**Abraham — B4/B5, service:** connected public operator turns to record-based routing,
the bounded loop, and the shared workflow signatures. Status follow-ups recover request
scope from the session trace after restart; ambiguous selection asks for clarification.
Replies preserve action lines and pending questions. Request states come from recorded
effects, not a model's completion claim. Harness-level tests exercise never-stops,
each dispatch path, session follow-ups, and isolated unplanned batch requests.

**Abraham — B6a, plan contract:** added bounded plan validation, same-request dependency
and `$fill` bindings, cycle/orphan checks, immutable completed steps, observable-result
predicates, off-plan call refusal, plan-difference records, and request-scoped repeat
detection. Twelve tests cover valid bindings and malformed, unauthorized, or incomplete
plans. Batch planning/execution is connected in the following step.

**Abraham — B6b, batch execution:** connected the batch switch to a bounded planner
and dependency scheduler. Plans and fills are traced; sandbox checks verify queries
and writes. Failed read checkpoints may revise remaining work at most twice, preserving
completed steps and effects. Exactly one terminal and at most one saved report are
allowed per request. Planned email uses the same critique gate as the reactive loop;
approved email amendments are recorded in the plan before execution. Tests include
actual report/email effects, two-request isolation, bounded bad planners, parse repair,
no duplicate writes across replan, false tool success, and held/revised email drafts.

**Abraham — B8, failure analysis:** added `experiments/analysis/failures.py` to list
failed/unfinished records, all terminal reasons, and the first explicit failure's
physical trace line. Missing/corrupt evidence is reported without inventing a cause.
Synthetic and discarded runs are excluded by default; explicit inclusion labels
synthetic rows. JSON and Markdown output are read-only and tested against handwritten
records, including nested tool errors, held critiques, and malformed trace lines.

**Abraham — final review fixes:** a registry error after a write now stops the batch
because the effect may already exist; only designated read checkpoints can replan.
Added regressions for a report persisted before an error, oversized public batches,
unrepresentable numeric values, and deeply nested plan data. Plan nesting is capped
before recursive processing; invalid input returns traced bounded rejection rather
than an uncaught exception. No baseline or live-model run was used for these fixes.

**Abraham — B9 and integration handoff:** filled the agent-owned build/decision entries,
plan design, checkpoint/step-size explanation, per-step batch/messy persistence
inventory, and first-failure table skeleton in `docs/milestones/M1.md`. Added
`docs/abraham-handoff.md` with public interfaces, verification, prompt assumptions,
and the ordered integration/development steps. B7 remains unmeasured: no real-model
tuning is claimed while production tools, registry, critique and workflows are
unintegrated. Exact handout gate/test wording, Myron's A1/A2 values, and official
run evidence remain explicit dependencies. Final code verification: 169 tests and
four structural checks passed on 2026-10-31, using no live API calls.

**Abraham — critique integration:** tested the published domain implementation in
an isolated snapshot. Its critic catches callback exceptions, which had relabeled
an exhausted model-call allowance as `critique_held`. The shared email gate now
preserves the original execution-limit reason. Regressions cover both reactive and
planned execution; five focused probes using the real critic/status workflow pass
with scripted models and sandbox-writing tool substitutes. The published tool
branch still differs from PLAN.md's six-tool contract; full integration remains pending.

**Abraham — planned write identity:** a probe using the published real registry
showed that distinct chart steps reused one write key when the planner supplied the
model-call number as `step`. Planned calls now pass their stable plan-step ID. A
regression verifies two intended charts leave two different artifacts; the same
probe passes with the published registry after the fix.

**Abraham — citations and compatibility evidence:** located Myron's completed A1/A2
references on `origin/myron` and verified the immutable report JSON, A1 metric
definitions, and model settings directly in his repositories. Filled Abraham's M1
cost/success/latency and planning-result citations, with dates, run counts, and
explicit separation from project measurements. Added a manual, free-model integration
probe and reproducible snapshot instructions. Six probes pass after the two fixes;
two contract probes still fail (six call-shape mismatches and one parser row-shape
mismatch). The handoff now identifies the tool owner actions, absent local API key,
and still-missing handout. No teammate code, shared model setting, or official run
record was changed or merged.

**Abraham — named status integration:** status questions now resolve exact distributor
names/IDs and quarter/year references against trusted metadata before dispatching
to the existing status workflow. Ambiguous years, duplicate requests, unmatched names,
and unresolved alternative/conjoined references ask for explicit request IDs. Generic
follow-ups reuse the latest resolved selection, including status-only sessions after
restart. Added routing regressions and manual real-domain probes: the published
status task now answers the seeded report revenue without writes, and a follow-up
keeps its request scope. Teammate tool-contract and analysis-module conflicts remain
separate integration dependencies.

## Abraham — budgeted A4 pilot, December 8

Added the fixed five-task, three-sweep grounded pilot and a transport using the original $5 A5 ledger, official endpoint, no retries and full-context reservations. Pending charges stop all further reservations; paid entry points require the pre-pilot spending history. Protocol, placeholder bars and pricing are checked against committed inputs before measurement. Ordinary run.py cannot resume bound paid evaluations. Zero-call workflows retain the shared harness's raw model field; evaluation accepts them only alongside a named-model arm and zero calls. No shared harness implementation changed. These are measurement tools, not Claudea's restart-safe production session cap.

## Abraham — pilot evidence and report contribution, December 8

Saved the 15-run grounded A4 pilot and traces, immutable source hashes, sizing and
first-failure locations. Added Abraham's report/appendix contributions, historical
accuracy–cost plot and no-go/release-budget assessment. The plot uses matplotlib
outside runtime dependencies and reads saved runs only. No new improvement pass,
independent human label, operational sign-off or final release is claimed.
