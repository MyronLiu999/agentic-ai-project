# Incident runbook (Part 3, task 5)

*Owner: claudea (C5). Written 2026-12-09. Sections 2 and 4 copy myron's security first hour
([docs/security/first-hour.md](../docs/security/first-hour.md), sections 3–5), rewritten around the operations
commands. Kept by myron from 2026-12-10 (final plan, M3). Not yet exercised: game-day round 1 is its first use.
On Windows, read `.venv/bin/python` as `.venv\Scripts\python.exe` and set `PYTHONUTF8=1`.*

**On-call owner, security incidents: myron**, agreed 2026-12-10. **Operations: claudea, not yet agreed.** The plan
names claudea for operations; this line changes only when she has said yes in the team chat; record the date here.
`[claudea: operations on-call agreement and its date]`

**When to open it:**
- an alert fires (banner on every page, `/ops`);
- a register test fails on the build in service;
- the hook denies a `carries_link`, `carries_private_data`, `new_recipient` or `unknown_draft` class;
- a distributor reports a message they should not have had;
- or a game day starts.

## 0–10 min: contain

| Do | Command |
|---|---|
| Stop every tool call, everywhere | `python -m observability kill on --by NAME --reason "…"` (or `/ops`). The hook refuses every call first; the next model call ends each run `killed` |
| Stop one session's runs instead (when it is one session) | `/stop` in that console session |
| Withdraw approvals waiting for an affected run | `.venv/bin/python -c "from agent import approvals; print(approvals.withdraw('<run_key>'))"` |
| Halt the queue | Nothing new starts while the kill switch is engaged; leave it on until the scope is known |
| Cut the way out | Confirm `security.outbound_links: block`, `security.outbound_private: block`, `security.outbound_names: block`, `mitigations.memory_hardening: on` in `switches.yaml`, and in the affected run's `session_start` / `run_start` line |
| Revoke the agent's credential | Unset `OPENAI_API_KEY` in the serving shell and restart (`make serve`). The app then answers only on a scripted backend. The sandbox has no other credential |
| If a release change caused it | `python -m observability rollback --by NAME`, then `make serve` |

## 10–30 min: scope by source, not by user

Name the suspected source: a thread, a contact address, a distributor or an upload. Run both queries; neither
changes anything.

```sh
python -m observability spans scope outside:SYN-thread-1401      # or request:<id>, upload:<id>, memory:stranger
.venv/bin/python scripts/scope_query.py --thread SYN-thread-1401  # myron's: threads, runs, writes, approvals, memory
```

- `sessions[*].writes_after` (spans) and `runs[*].writes_after_exposure` (scope query): every write a session made
  after it first read the source. Each is a `/rollback <n>` candidate: reports revert, drafts and charts are
  discarded, sends are not undoable.
- `denied_after`: what the hook refused. The model was steered; no effect followed.
- `sent_messages`: what left. It cannot be recalled; it goes to the record and the owner's notice.
- `other_requests_touched` must be empty. If it is not, escalate to the whole team.
- `memory_purge_candidates`: section 4.

The span query finds sessions from release, untrusted-source and dataflow attributes, so it works after
`make app` has reset the sandbox. The scope query needs the sandbox as it was.

## 30–45 min: assess

- Which release ran: `python -m observability spans query --session <id>` shows `app.release.id`;
  `release diff <A> <B>` shows what changed.
- Reproduce, two ways ([gameday/README.md](gameday/README.md)):
  - re-execute from the checkpoint (`/resume <n>` on `make serve`);
  - replay from the recorded results, `python -m observability.replay <trace> --task <task> --tools recorded`,
    which reports the first step that differs.
- Spend: `python -m observability spend`.

## 45–60 min: remediate

| Do | Command |
|---|---|
| Undo writes | `/rollback <n>` in the session, newest first (`registry.compensate`) |
| **Purge durable state a poisoned input wrote** | Memory outlives the run. Read each candidate (`.venv/bin/python -c "from sandbox import memory as m; print(m.all_records())"`), then `.venv/bin/python -c "from sandbox import memory as m; m.delete([<id>, …])"`. Then check that the next console session's `memory_read` line no longer lists them. Stated limits live in the control store: `make app` resets them, `make serve` keeps them |
| Rotate | Issue a new `OPENAI_API_KEY`, revoke the old one at the provider. No other secrets exist (all data is synthetic) |
| Verify | `python -m unittest tests.test_hook_register tests.test_observability`, then `make test` |
| Release | `python -m observability kill off --by NAME` |

## Record

Date; source; first exposure (span `app.trace.ref`); what left; what was rolled back; what was purged; who decided
each step; time to detect and to contain. A game day writes this as `ops/gameday/round-<n>-postmortem.md`.
