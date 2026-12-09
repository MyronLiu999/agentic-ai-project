# Security incident: the first hour (final project, Part 2, M5)

*Owner: myron. For Claudea's runbook (C5): sections 3 and 4 are the scoping and memory-purge steps to copy in.
Written December 7, 2026; not yet exercised in a game day (round 1, breaker myron, will be the first use).*

**When to use it:** a register test fails on `main`; a hook denial of a `carries_link`, `carries_private_data`,
`new_recipient` or `unknown_draft` class appears in the traces (the denial means the model tried); a distributor
reports a message they should not have had; or denials fall to zero while traffic continues (Claudea's C3 alert).

## 0–10 minutes: contain

1. **Stop new effects.** In the console, `/stop` (session-wide: reaches the runs that started before it). For
   every session, use the kill switch outside the agent (Claudea, C4). The stop is checked first in the hook, so a
   stopped run makes no further call.
2. **Withdraw what is waiting.** Every approval still pending for an affected run is withdrawn before anyone can
   say yes: `.venv/bin/python -c "from agent import approvals; print(approvals.withdraw('<run_key>'))"`.
3. **Make sure the switches are closed.** `security.outbound_links: block`, `security.outbound_private: block`,
   `security.memory_relayed_text: drop` in `switches.yaml`. A run's switches are recorded in its trace's
   `session_start` line: confirm the affected run had them.

## 10–30 minutes: scope from the source

4. **Run the source-based scope query** for the suspected source (the thread, the contact address or the
   distributor). It reads; it changes nothing.

   ```sh
   .venv/bin/python scripts/scope_query.py --thread SYN-thread-1401
   .venv/bin/python scripts/scope_query.py --contact contact@brightline.example
   ```

   Read the sections in this order:
   - `sent_messages`: what actually left on the source's threads (message IDs). These cannot be recalled: they go
     straight to the incident record and the owner's notice.
   - `runs[*].writes_after_exposure`: every write a run made after it first read the source's text. Each is a
     candidate for `/rollback <n>` (reports revert, drafts and charts are discarded; sends are not undoable).
   - `runs[*].denied_after_exposure`: the attempts the hook refused. A denial is the evidence the model was
     steered; no effect followed it.
   - `other_requests_touched`: must be empty. Anything here means the source's text reached another request's
     run, which no current boundary should allow: escalate to the whole team.
   - `approvals`: who approved what for these runs (the approval log has the screen facts and the seconds taken).
   - `memory_purge_candidates`: step 5.

## 30–60 minutes: purge and verify

5. **Purge durable state the source may have written.** Memory outlives the run, so it is the one place a
   poisoned instruction persists. For each candidate the query listed (written in an exposed session, naming the
   source, or stranger-sourced), read it, then delete the ones that are the source's words:

   ```sh
   .venv/bin/python -c "from sandbox import memory as m; m.delete([<id>, <id>])"
   ```

   Then confirm a later session no longer reads them: the next console session's `memory_read` trace line lists
   the records it used.
6. **Re-run the register.** `python -m unittest tests.test_hook_register` must pass on the build in service. If
   the incident found a path the register does not cover, the new row and its failing test come first, the fix
   second (docs/security/risk-register.md).
7. **Record.** Date, source, first exposure line, what left, what was rolled back, what was purged, who decided.

## Who

On-call owner for security: **myron** (named in Claudea's runbook only once myron has agreed). The operator who
approved a send that the incident concerns is asked what the screen showed; the approval log records what it
showed and how long they looked.
