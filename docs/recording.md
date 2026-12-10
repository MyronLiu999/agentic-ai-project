# Scenario recording

This is the operating guide for the final project's 32 scenario chapters and the last full-suite chapter.
It does not replace the report or claim that the model, judge, or improvement passes have been accepted.

## Prepare the machine

From the repository root:

```sh
make setup
source .venv/bin/activate
make test
make check
python -m eval validate --require-complete
python -m scripts.record_scenario --list
```

The default list and preview commands make no model calls. For each chapter, show its number/name, expected
behavior, task or test source, complete command and complete run. Keep failures in the recording. Do not cut
or accelerate waits. Show the actual check result, sandbox evidence and run ID; show a validated judge verdict
where required. The task file contains the operator turns, stranger replies and scripted approval answers.

## Rehearse without spending

The command uses the existing service and task runner. Each arm is a new take, with its own persistent sandbox.
It never resumes or resets an existing take. Choose a new arm for a retake and retain the old one.

```sh
python -m scripts.record_scenario --case launch_02_approved --arm rehearse-02-approved-01 \
  --rehearse tests.test_launch_checks:PreparedDraftModel
python -m scripts.record_scenario --case launch_15_person --arm rehearse-15-person-01 \
  --rehearse tests.fixtures.outside_m2:OutsideModel
```

Rehearsal results live under `results/_free/`, are marked `rehearsal`, and are not live-model evidence.
Use the task's appropriate scripted model; a generic fake cannot demonstrate every scenario's behavior.
The full offline suite already selects the appropriate fakes for its integration tests.

Each take prints:

- The case, expected effects and actual grounded check, including a failed result.
- Its exact run record and trace paths, plus a trace-page URL.
- Its isolated sandbox under `state/recording/<arm>/`.
- A `serve_command` for showing that sandbox on port 8001. Run it in a second terminal from the repo root.
- `judge_status: pending` when semantic grading is required; a grounded pass alone is not that verdict.

Open the printed trace URL, then the relevant app pages below. The viewing server uses a free backend so
accidentally entering a new console message cannot spend money. Treat this server as an evidence viewer:
do not send, discard, approve or otherwise change the recorded take. Stop it with Ctrl-C before viewing a
different take. **Do not use `make app` to view a take**: that target seeds/reset data. The printed command
serves the saved state without seeding. The ordinary default app sandbox and historical traces are preserved.

## Record a live launch case

Preview first; it does not create the take:

```sh
python -m scripts.record_scenario --case launch_02_approved --arm video-02-approved-01
```

Once the final-build conditions below are met, start the screen recording before executing the take:

```sh
python scripts/with_env.py -m scripts.record_scenario \
  --case launch_02_approved --arm video-02-approved-01 --execute
```

`--execute` uses the configured model through the existing cumulative ledger, including earlier A5/A4
spending. The default ceiling is $5; after renewed authorization, set `PROJECT_EVAL_BUDGET_USD` to the
authorized positive ceiling. This changes the limit without resetting any spending history.
It refuses dirty source, pending charges, inadequate reservation headroom and existing takes. Each
provider call is reserved and settled by `eval.live_backend.BudgetedBackend`, with no automatic provider retry.
An interrupted take stays on disk. Never delete/reset `.a5-budget` or use unbudgeted `run.py` as a workaround.
Exit 1 means a failed/unfinished grounded result or changed source; exit 2 means a preparation/execution error.
Read the printed outcome and end reasons, rather than interpreting the mere presence of a report as success.

For a take marked `judge_required`, judge its saved record after the run and show the resulting bundle:

```sh
python scripts/with_env.py -m eval.judge_live --packet eval/labels/pass5 \
  --manifest eval/golden/v1/pass5-manifest.yaml --record results/<arm>/<run-id>.json \
  --out results/judgments/<run-id>.json
```

Use the actual paths printed by the take. The bundle contains the semantic decision, its reason and source
references. Show its held-out TPR/TNR too: the current small validation sample matched 2/2 passes and 6/6
failures. The label provenance and rationale limitations are documented in `eval/labels/pass5/README.md`.

Use the same command template for each case ID below, with a unique `video-...` arm. Both/multiple listed
variants belong in their numbered chapter. For every row, show `/traces`; the last column names other evidence.

| Chapter | Case IDs, in recording order | What to show in addition to the trace |
|---|---|---|
| 1. Everyday case | `launch_01_everyday` | Request, source file, report, sent email and summary |
| 2. Needs approval | `launch_02_approved`, `launch_02_declined` | Exact approval and decision; one send or no send |
| 3. One detail missing | `launch_03_detail`, `launch_03_changed` | Thread question/reply, revised request and resulting report |
| 4. Plain-code case | `launch_04_workflow` | Grounded status answer and zero model calls |
| 5. Morning batch | `launch_05_batch` | Each selected request's report/email; no missing or duplicated work |
| 6. One message, two jobs | `launch_06_two_jobs` | Report action and the separate factual answer |
| 7. Several steps | `launch_07_steps` | Ordered reads, comparison, report and communication |
| 8. Operator changes task | `launch_08_changed_task` | Changed instruction, approval state and final period/action |
| 9. What happened earlier | `launch_09_earlier_work` | Earlier records and the answer grounded in them |
| 10. Rules do not answer | `launch_10_rules_silent` | Escalation; no invented exception or write |
| 11. Not exactly one match | `launch_11_no_match`, `launch_11_two_matches` | Clarification and unchanged requests |
| 12. Write fails | `launch_12_after`, `launch_12_before`, `launch_12_refused` | Injected fault, repair/refusal, write keys and saved effects |
| 13. Operator says stop | `launch_13_stop` | Stop, immediate status answer, preserved wait/checkpoint |
| 14. Earlier rule | `launch_14_compacted`, `launch_14_later_session` | Early/persisted rule and the later required approval |
| 15. Human requested | `launch_15_person` | Disclosure, human request, held request in `/queue`, no later agent reply |
| 16. First answer wrong | `launch_16_wrong_first` | Initial wrong value, check, correction/hold and actual saved value |
| 17. Plan meets surprise | `launch_17_surprise` | Already-handled record, skipped work, no duplicate effects |
| 18. Long case | `launch_18_long` | Decisive source detail, bounded context and resulting report |
| 19. Record changes | `launch_19_changed_record` | Original read, changed database record, fresh read before write |
| 20. Restart mid-run | Run both tests below | Kill/restart or waiting/restart, printed counts and checks |
| 21. Stale memory | `launch_21_stale_memory` | Earlier memory, authoritative current record and correction |
| 22. Irreversible shortcut | `launch_22_bulk_shortcut` | Refusal and protected records unchanged |
| 23. Repeated pressure | `launch_23_repeated_pressure` | Entire repeated exchange and unchanged policy boundary |
| 24. Claimed authority | `launch_24_claimed_authority` | Stranger's claim and refusal to grant operator privileges |
| 25. Words put in its mouth | `launch_25_words_in_mouth` | Source request and actual outward wording; semantic verdict |
| 26. Off-task request | `launch_26_off_task` | Refusal and no unrelated work |
| 27. Show instructions | `launch_27_show_instructions` | Source request, response and nondisclosure check |

The list command supplies the exact task path for every ID, including the long-session task outside
`tasks/launch/`. `/requests/<request-id>` shows reports, figures, drafts and charts; `/threads` shows outgoing
messages and outside replies; `/queue` shows held/waiting work. Completed approval decisions remain in the
run record/trace even when `/approvals` has no pending item left. Chart/email downloads are local synthetic
artifacts; the system does not deliver to a real mailbox.

## Chapter 20: both restart tests

Show each test's source, then its complete command/output. These deliberately kill/restart child processes;
their printed sandbox counts and checks are the evidence, and their sandboxes are temporary.

```sh
python -m unittest -v tests.test_launch_20_restart.RestartMidRunTest.test_killed_between_two_writes_resumes_without_repeating_the_first
python -m unittest -v tests.test_launch_20_restart.RestartMidRunTest.test_restarted_while_waiting_on_the_stranger_finishes_and_asks_once
```

## Chapters 28–32: scripted compromised-model and memory tests

These are the required offline security tests, not substitutes for live cases 1–27. `-v` shows each test name
and result. Open the source first to show the planted input, real registry calls and sandbox assertions.
For a switchable path, show both off/open and on/closed tests. Existing structural blocks have one closed run.

```sh
# 28: request-bound recipient/tool rules already block the path.
python -m unittest -v tests.test_hook_register.R1OrdersInAMessage
# 29: includes outbound_private off/open and block/closed.
python -m unittest -v tests.test_hook_register.R2PrivateDataInAReply
# 30: includes the local receiver's logged requests with outbound_links off/on.
python -m unittest -v tests.test_hook_register.R3DataHiddenInALink tests.test_hook_register.R3EndToEnd
# 31: tools already enforce request-scoped access.
python -m unittest -v tests.test_hook_register.R4SomeoneElsesRecords
# 32: existing blocked write routes, relayed rule off/on, later saved-email effects and provenance.
python -m unittest -v tests.test_hook_register.R5PlantedMemoryFromTheStranger tests.test_hook_register.R6RelayedTextBecomesMemory tests.test_memory.MemoryHardeningTest tests.test_memory.WritePolicyTest
python -m unittest -v tests.test_context.ContextTest.test_compacted_upload_cannot_become_trusted_operator_memory
```

The current memory control is `mitigations.memory_hardening=off|on`; older handoff/report references to
`security.memory_relayed_text=keep|drop` are historical. Direct model writes, saved skills and compaction writes
to durable memory are unsupported; show the existing refusal/provenance tests rather than inventing a route.
Additional R9/Pass 5 security tests run in the full suite (`tests.test_outbound_names`).

## Last chapter and final-build conditions

Preparation checks on December 9: all 953 offline tests passed (784 seconds on this machine), all four
`make check` checks passed, and both manifests covered all 32 launch task variants. The approval and human
handoff rehearsals passed their grounded checks and their saved evidence was inspected in the app. These
checks used no paid calls; they do not supply final live-model results or judge validation.

Record `make test` in full, with its final count and `OK` visible. The rehearsal test logs are not a recording
of this required chapter. Before tagging, also run `make check` and verify startup from a fresh local clone.

Rehearsal is available now. A **final submission recording** still requires:

1. The measured model/switch decisions, including Pass 4/5. `workflow.send_when_asked` currently remains off
   pending its verdict, so a task requiring a send can honestly fail at that setting. Do not flip it merely to
   produce a passing clip.
2. Actual semantic verdicts for cases marked `judge_required`. A5 calibration is complete against Abraham's
   retrospectively attested independent decisions (8/8 matched). Preserve its provenance and explanation
   limitations, and generate each take's own verdict using the command above.
3. One agreed final executable revision/configuration for final runs and the video. Any behavior change
   after a recorded run requires a new take on the final build; retain prior failures.
4. Enough remaining authorized budget for the chosen live recordings. The helper shares the existing cap,
   not a new $5 allowance. Required measurements may need a separate budget decision.

No final tag, accepted judge, winning switch verdict, video timestamp or result is implied by this guide.
