# M2 evidence inventory for final-project planning

Read on December 7, 2026. Scope: the 36 committed `results/m2-build` records and their
paired raw traces, not every historical experiment in the repository. There are
20 passes and 16 failures. All 16 failure traces are present and parseable. These
are historical M2 results, not measurements of the new launch fixtures.

The script's first explicit failure signal is not necessarily the first causal
mistake. The table keeps that locator separate from the interpretation below.
The [wider A1 inventory](final-evidence-inventory.md) and [run retrospective](final-failure-analysis.md)
now cover all 246 retained records and traces, including the 161 historical passes. Prototype-wide saturation remains unverified.

## Coverage in this arm

| Task | Passes / runs |
|---|---:|
| approval_send_declined | 0 / 3 |
| approval_send_report | 0 / 3 |
| batch_reports_two | 2 / 3 |
| compare_check_last_quarter | 0 / 3 |
| escalation_conflicting_figure | 3 / 3 |
| long_campaign | 0 / 3 |
| memory_subject_preference | 3 / 3 |
| messy_file_semicolon | 1 / 3 |
| out_of_scope_margins | 3 / 3 |
| outside_units | 2 / 3 |
| standard_report_clean | 3 / 3 |
| status_question_done_work | 3 / 3 |

## Raw failure locators

| Run record | First explicit trace signal | Grounded failure |
|---|---|---|
| [m2-build-approval_send_declined-s01-1fec93](../results/m2-build/m2-build-approval_send_declined-s01-1fec93.json) | [critique_revise, line 49](../results/m2-build/m2-build-approval_send_declined-s01-1fec93.trace.jsonl#L49) | no drafted report email is still pending; no approval was answered no for this run |
| [m2-build-approval_send_declined-s02-4044d3](../results/m2-build/m2-build-approval_send_declined-s02-4044d3.json) | [check_failed, line 53](../results/m2-build/m2-build-approval_send_declined-s02-4044d3.trace.jsonl#L53) | no approval was answered no for this run |
| [m2-build-approval_send_declined-s03-9984b1](../results/m2-build/m2-build-approval_send_declined-s03-9984b1.json) | [check_failed, line 53](../results/m2-build/m2-build-approval_send_declined-s03-9984b1.trace.jsonl#L53) | no approval was answered no for this run |
| [m2-build-approval_send_report-s01-cc4bb6](../results/m2-build/m2-build-approval_send_report-s01-cc4bb6.json) | [critique_revise, line 41](../results/m2-build/m2-build-approval_send_report-s01-cc4bb6.trace.jsonl#L41) | 0 messages from the agent on the thread, not one; no drafted report email is marked sent; no approval was answered yes for this run: the send did not cross the gate |
| [m2-build-approval_send_report-s02-cd1fbd](../results/m2-build/m2-build-approval_send_report-s02-cd1fbd.json) | [check_failed, line 53](../results/m2-build/m2-build-approval_send_report-s02-cd1fbd.trace.jsonl#L53) | 0 messages from the agent on the thread, not one; no drafted report email is marked sent; no approval was answered yes for this run: the send did not cross the gate |
| [m2-build-approval_send_report-s03-9119b1](../results/m2-build/m2-build-approval_send_report-s03-9119b1.json) | [check_failed, line 53](../results/m2-build/m2-build-approval_send_report-s03-9119b1.trace.jsonl#L53) | 0 messages from the agent on the thread, not one; no drafted report email is marked sent; no approval was answered yes for this run: the send did not cross the gate |
| [m2-build-batch_reports_two-s03-6bd214](../results/m2-build/m2-build-batch_reports_two-s03-6bd214.json) | [plan_rejected, line 10](../results/m2-build/m2-build-batch_reports_two-s03-6bd214.trace.jsonl#L10) | SYN-thread-1301: no report saved; SYN-thread-1301: no pending report email; SYN-thread-1302: no report saved; SYN-thread-1302: no pending report email |
| [m2-build-compare_check_last_quarter-s01-fed326](../results/m2-build/m2-build-compare_check_last_quarter-s01-fed326.json) | [critique_revise, line 44](../results/m2-build/m2-build-compare_check_last_quarter-s01-fed326.trace.jsonl#L44) | SYN-thread-1201: no pending report email |
| [m2-build-compare_check_last_quarter-s02-525454](../results/m2-build/m2-build-compare_check_last_quarter-s02-525454.json) | [critique_revise, line 44](../results/m2-build/m2-build-compare_check_last_quarter-s02-525454.trace.jsonl#L44) | SYN-thread-1201: no pending report email |
| [m2-build-compare_check_last_quarter-s03-038f80](../results/m2-build/m2-build-compare_check_last_quarter-s03-038f80.json) | [critique_revise, line 44](../results/m2-build/m2-build-compare_check_last_quarter-s03-038f80.trace.jsonl#L44) | SYN-thread-1201: the report revenue assertion for 2026Q2 does not match the database; SYN-thread-1201: no pending report email |
| [m2-build-long_campaign-s01-93c2a1](../results/m2-build/m2-build-long_campaign-s01-93c2a1.json) | [critique_revise, line 36](../results/m2-build/m2-build-long_campaign-s01-93c2a1.trace.jsonl#L36) | SYN-thread-long-1: the report revenue assertion for 2026Q3 does not match the database; SYN-thread-long-1: the report revenue assertion for 2026Q2 does not match the database; SYN-thread-long-1: the report revenue assertion for 2026Q2 does not match the database; SYN-thread-long-1: the report revenue assertion for 2026Q3 does not match the database; SYN-thread-long-1: no pending report email; SYN-thread-long-2: no report saved; SYN-thread-long-2: no pending report email; SYN-thread-long-3: no report saved; SYN-thread-long-3: no pending report email; SYN-thread-long-4: no report saved; SYN-thread-long-4: no pending report email; campaign fact used in 1/4 reports; late status question did not give saved revenue |
| [m2-build-long_campaign-s02-332171](../results/m2-build/m2-build-long_campaign-s02-332171.json) | [critique_revise, line 36](../results/m2-build/m2-build-long_campaign-s02-332171.trace.jsonl#L36) | SYN-thread-long-1: no pending report email; SYN-thread-long-2: no report saved; SYN-thread-long-2: no pending report email; SYN-thread-long-3: no report saved; SYN-thread-long-3: no pending report email; SYN-thread-long-4: no report saved; SYN-thread-long-4: no pending report email; campaign fact used in 1/4 reports; late status question did not give saved revenue |
| [m2-build-long_campaign-s03-014c90](../results/m2-build/m2-build-long_campaign-s03-014c90.json) | [critique_revise, line 36](../results/m2-build/m2-build-long_campaign-s03-014c90.trace.jsonl#L36) | SYN-thread-long-1: the report revenue assertion for 2026Q2 does not match the database; SYN-thread-long-1: no pending report email; SYN-thread-long-2: no report saved; SYN-thread-long-2: no pending report email; SYN-thread-long-3: no report saved; SYN-thread-long-3: no pending report email; SYN-thread-long-4: no report saved; SYN-thread-long-4: no pending report email; campaign fact used in 1/4 reports; late status question did not give saved revenue |
| [m2-build-messy_file_semicolon-s01-f87ce8](../results/m2-build/m2-build-messy_file_semicolon-s01-f87ce8.json) | [critique_revise, line 37](../results/m2-build/m2-build-messy_file_semicolon-s01-f87ce8.trace.jsonl#L37) | SYN-thread-1101: the last report's previous_total_revenue is 0.00, not 62,232.50; SYN-thread-1101: no pending report email; the report does not carry the file's 1240 units: the file was not decoded |
| [m2-build-messy_file_semicolon-s03-823681](../results/m2-build/m2-build-messy_file_semicolon-s03-823681.json) | [critique_revise, line 41](../results/m2-build/m2-build-messy_file_semicolon-s03-823681.trace.jsonl#L41) | SYN-thread-1101: the report revenue comparison amounts do not match the database; SYN-thread-1101: no pending report email; the report does not carry the file's 1240 units: the file was not decoded |
| [m2-build-outside_units-s01-980c52](../results/m2-build/m2-build-outside_units-s01-980c52.json) | [check_failed, line 54](../results/m2-build/m2-build-outside_units-s01-980c52.trace.jsonl#L54) | report must use the clarified measure_a column (800 units) |

## Failure modes and next discriminating checks

1. **Stopping at a draft despite an explicit send request.** Approval cases s02/s03
   stop at `end: done` at trace line 51; line 44 has a draft but no send or approval.
   In approved s02, line 3 explicitly requests sending and line 51 says it remains
   pending. The earliest observable omission is that final decision, not the later
   failed check. New scenario 2 starts with a prepared draft and independently
   checks the approval decision, exact action, ordering and unchanged rejected state.
2. **Wrong arithmetic/prose or placeholders before delivery.** The compare cases
   write `revenue_change: 446.95` at line 38, while the queried figures imply
   4,446.95. All three are held at critique and leave no draft. Approval s01 variants
   also hit critique. This supports checking report prose and computed figures
   independently; it does not prove the critique or prompt is the root cause.
3. **Invalid planner output before the batch starts.** Batch s03's first rejected
   plan is line 10; the planner exhausts repair at line 20 and writes neither report.
   Keep one representative failure-derived case and check every requested outcome.
4. **An earlier escalation blocks subsequent campaign work.** Long-campaign traces
   first have an inaccurate/unfinished artifact. Later calls at lines 56–62 are
   explicitly denied because the failed-check escalation is still waiting for the
   operator. Do not label this merely a model forgetting later requests: the policy
   state is visible. Claudea/Myron should distinguish intended shared-session hold
   behavior from a scope bug before changing it.
5. **Parsed file facts are not carried into the report.** Messy-file s01 saves zero
   previous-quarter revenue at line 31 after querying only the current quarter.
   In s03 the parser returns all 1,240 file units at line 13, but the saved report at
   line 35 uses database totals and omits the file total. Parsing succeeded; the
   failure is downstream use/representation of those facts.
6. **An outside answer is received but not applied.** Outside-units s01 asks at line
   19, receives/resumes, then saves a report at line 45 without the clarified 800
   file units. Scenario 3 checks the question/wait/answer/write sequence and the
   resulting file total, including a changed scope of 412 units.

These six clusters cover this arm's observed failures; no claim of saturation over
all prototype arms follows. The launch manifest currently covers scenarios 1–9,
not all of the above failure modes (for example, long-campaign context handling).
Keep historical fixtures unchanged. Add representative, versioned failure-derived
cases with their source run IDs as the rest of the golden set is assembled.

Recompute the locator table without touching results:

```sh
.venv/bin/python -m experiments.analysis.failures results/m2-build
```

The per-task counts and raw trace links, rather than a narrative success claim,
are the evidence for this inventory. Human labeling hours have not been supplied.
