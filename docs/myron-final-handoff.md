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
| M3 close open paths in code | `policy/outbound.py` (links, private data in the exact outgoing text) and `policy/memory_guard.py` (relayed rules), wired into `policy/hook.py` and `policy/autonomy.yaml` (four new prohibited classes); switches `security.outbound_links`, `security.outbound_private`, `security.memory_relayed_text`, each off/open and on/closed in a test. Trifecta: the way-out leg is cut in code for private data and links | measured utility cost (golden-set arms) is M7 |
| M4 memory policy | [memory policy](security/memory-policy.md): every write route, refused routes, one kept and one held-back fact class; tests R5, R6 | Claudea agrees the seam in `agent/memory.commit_run`; Abraham adds the compaction-provenance test |
| M5 risk register + first hour | [register](security/risk-register.md) R1–R8 with chain, consequence, likelihood, mitigation, residual, test, owner; [first hour](security/first-hour.md); [`scripts/scope_query.py`](../scripts/scope_query.py), the source-based scope query (tested) | give Claudea sections 3–5 of the first hour for her runbook; myron agrees to be the named on-call owner |
| M6 judge labels | nothing | **must be Myron's own hand labels** (no model-suggested labels): scenarios 10, 23, 25, 26 are `judge_required`; use `eval/labels/README.md` and record the hours |
| M7 improvement pass 2 | candidates: the outbound scan's utility cost (R2/R3), or a behavioral failure | needs a pushed prediction and live, sized arms: not offline work |
| Scenarios 10, 11 (none, multiple), 22–27 | nine task files in `tasks/launch/`, `checks/launch_security.py`, planted-effect oracle tests in [`tests/test_launch_security_checks.py`](../tests/test_launch_security_checks.py); manifest entries ready in [`eval/golden/v1/myron-entries.yaml`](../eval/golden/v1/myron-entries.yaml) | Abraham appends them to `manifest.yaml` (A2 owns it); scenarios 28–32 stay register tests outside sweeps |
| Earlier-pass reruns | nothing | tool-example, send-after-draft and computed-figure reruns need live runs at sized counts |

## Files outside Myron's M2 ownership, and why

| File | Change | Who must agree |
|---|---|---|
| `agent/memory.py` (claudea) | a four-line seam in `commit_run`: `memory_guard.admit(text)` before a standing rule is kept | claudea (MERGE-CHECK in the file) |
| `checks/launch_security.py` (new; `checks/` was claudea's in M2) | Myron's scenario oracle, alongside Abraham's `checks/launch.py` | claudea, abraham |
| `tasks/launch/10_*`–`27_*` (new) | Myron's scenario fixtures | abraham (manifest) |

## MERGE-CHECKs

- **claudea:** the `commit_run` seam (above); her store's purge for the first hour (`sandbox.memory.delete`) is the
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
