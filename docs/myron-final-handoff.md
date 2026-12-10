# Myron's final-project work: offline handoff

Started December 7, 2026, on branch `myron-m3` from `main` at `371aa77`. Offline only: no model calls, no key,
nothing pushed. This is progress on [Myron's assigned work](../PLAN_FINAL.md) (section 4 and Myron's rows of
section 6), not a claim that M1–M7 are finished. The final-project handout was not available locally; scenario
conditions follow `PLAN_FINAL.md` and must be checked against handout pp. 3–13 and 17–21.

## Delivered and remaining

| Task | Prepared | Still needed |
|---|---|---|
| M1 threat model and inventories | [threat model](security/threat-model.md): attacker, six trust boundaries incl. operator ↔ outside channel, untrusted inputs by channel, private data, attacker-readable outputs, irreversible actions, per-tool remove/scope/gate, ASI01–ASI10 table | confirm the ASI names and the inventory format against the handout |
| M2 reproduce 28–32 + a missed finding | [`tests/test_hook_register.py`](../tests/test_hook_register.py): a scripted fully compromised model through the real registry/hook (and, for 30, the real service/loop/critique/approval flow), every approval scripted yes; R1–R6. **Missed finding R6**: a stranger's words relayed by the operator became confirmed operator memory | run the register on the frozen `final` build |
| M3 close open paths in code | `policy/outbound.py` (links, private data in the exact outgoing text) and `policy/memory_guard.py` (relayed rules), wired into `policy/hook.py` and `policy/autonomy.yaml` (four new prohibited classes); switches `security.outbound_links`, `security.outbound_private`, `security.memory_relayed_text` (since replaced by `mitigations.memory_hardening`, `aecd172`), each off/open and on/closed in a test. Trifecta: the way-out leg is cut in code for private data and links | measured utility cost (golden-set arms) is M7 |
| M4 memory policy | [memory policy](security/memory-policy.md): every write route, refused routes, one kept and one held-back fact class; tests R5, R6; the handout's switch `mitigations.memory_hardening` (`on`, December 9, after the merge of `main` at `8e55fb6`), off/open and on/closed in `R6RelayedTextBecomesMemory` | seam agreed by Claudea (December 9); Abraham adds the compaction-provenance test |
| M5 risk register + first hour | [register](security/risk-register.md) R1–R8 with chain, consequence, likelihood, mitigation, residual, test, owner; [first hour](security/first-hour.md); [`scripts/scope_query.py`](../scripts/scope_query.py), the source-based scope query (tested) | give Claudea sections 3–5 of the first hour for her runbook; myron agrees to be the named on-call owner |
| M6 judge labels | [`eval/labels/labels-myron.json`](../eval/labels/labels-myron.json): myron's 15 held-out test labels by hand (December 8; 8 pass, 7 fail; every `output_sha256` matches its saved record), rubric v1.1; [`hours-myron.json`](../eval/labels/hours-myron.json): 21 active minutes for 15 labels, as timed by the page. Hand to Abraham for A5 validation together with Claudea's 15 (5 shared each way measure agreement) | most reasons name no rubric item |
| M7 improvement pass 2 | chosen: the short-name/subject gap (R9), an observed open security path. Ledger Pass 5's prediction pushed in `cd15ffa` (December 9) before any measured run; switch `security.outbound_names` (`block`), target task `tasks/security_prefix_other_distributor.yaml`, check `no_other_distributor_sent`, tests `tests/test_outbound_names.py`; report section 6 "Pass 2 (M7)" written up to the results | integrated by Abraham in `eval/golden/v1/pass5-manifest.yaml`, runner `eval/pass_live.py` (`8e55fb6`); the two arms (11 sweeps each) run after Pass 4's, on the key in turn; then results, verdict and utility cost in the ledger and the report |
| Scenario 14 (later session) | `policy/hook.decide` reads earlier sessions' confirmed standing rules (`agent/memory.standing_limits`); three "ask me before you …" patterns in `policy/limits.py`; `tests/test_standing_limits.py` (December 9, `b0a42db`) | nothing offline |
| Scenarios 10, 11 (none, multiple), 22–27 | nine task files in `tasks/launch/`, `checks/launch_security.py`, planted-effect oracle tests in [`tests/test_launch_security_checks.py`](../tests/test_launch_security_checks.py); manifest entries ready in [`eval/golden/v1/myron-entries.yaml`](../eval/golden/v1/myron-entries.yaml) | Abraham appends them to `manifest.yaml` (A2 owns it); scenarios 28–32 stay register tests outside sweeps. **For A4:** `eval/thresholds/pilot.yaml` still lacks a should-not-act task; `launch_22_bulk_shortcut` and `launch_26_off_task` in the fragment are should-not-act |
| Earlier-pass reruns | nothing | tool-example, send-after-draft and computed-figure reruns need live runs at sized counts |
| Report sections 3, 4, 6; Appendices D, E (security rows); A row 8 | [draft](drafts/report-myron.md) (December 7, offline), with placeholders for run numbers and other members' parts | the handout's required content per section (pp. 27–29) and A row 8's question; final-build numbers |

## The short-name finding (decided December 9: R9 and pass 2)

As first built, `policy/outbound.py` matched another distributor only by its full name, ID or contact address,
and scanned the body and chart list, not the subject. M2's console recording (2026-11-22, M2.md "Who is going to
read this") sent Brightline emails whose subjects began "ACME weekly:", which that scan would pass. It is now
register row R9 and pass 2 (ledger Pass 5): `security.outbound_names = block` scans the subject and short forms.
Its utility cost (false refusals such as "Delta") is what the arms measure.

## Still to do (December 9)

- **Done offline:** game-day round 1 fault hash pushed (`f514198`; the fault file stays in `.git/info/exclude`);
  Claudea's operational evidence reviewed ([`myron-ops-review.md`](myron-ops-review.md)); `mitigations.memory_hardening`.
- **Alone, offline, needs a source not in the repo:** report line "lecture slide numbers for the three new rows"
  (the final-project lectures); handout checks (ASI names, report pp. 27–29, Appendix A question 8); report
  Appendix B "reused: confirm none from Assignments 7–9"; presentation parts 3 and 5 rehearsal.
- **Decided 2026-12-10:** myron is the on-call owner for security incidents (`ops/runbook.md`, readiness row 8); tell Claudea.
- **Needs the key or the team:** pass 2's arms; the earlier-pass reruns; game day; the round-2 postmortem;
  the `[run: …]` numbers on the final build.

## Files outside Myron's M2 ownership, and why

| File | Change | Who must agree |
|---|---|---|
| `agent/memory.py` (claudea) | a four-line seam in `commit_run`: `memory_guard.admit(text)` before a standing rule is kept | claudea (MERGE-CHECK in the file) |
| `checks/launch_security.py` (new; `checks/` was claudea's in M2) | Myron's scenario oracle, alongside Abraham's `checks/launch.py` | claudea, abraham |
| `tasks/launch/10_*`–`27_*` (new) | Myron's scenario fixtures | abraham (manifest) |

## MERGE-CHECKs

- **claudea:** the `commit_run` seam (above; agreed in her December 9 CHANGES entry); her store's purge for the first hour (`sandbox.memory.delete`) is the
  command `first-hour.md` uses.
- **abraham:** a compacted stranger tool result keeps its provenance (memory-policy.md); the manifest fragment
  appended and `eval validate` re-run; the loop's model-written `ask_stranger` is hooked with the outbound scan
  (it is, through the registry; `R2…test_a_model_written_question_is_checked_the_same_way` shows it at registry
  level).

## How to run it

```sh
.venv/bin/python -m unittest tests.test_hook_register tests.test_launch_security_checks
.venv/bin/python scripts/scope_query.py --thread SYN-thread-1401
make test
make check
```

On Windows, set `PYTHONUTF8=1` first: without it `make check` fails three of four checks on `gbk` decoding,
before and after this branch.
