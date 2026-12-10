# Myron's chapter log (scenario video)

*Owner: myron. Chapters 1–8, 22–32 and the full-suite chapter, recorded on the freeze commit (final plan,
section 2). Claudea builds the README chapter table from this log and `docs/video/claudea.md`. Fill one row per
take as it is recorded; a failed take stays in the log with its result. Never retry over a take: each take has its
own `video-m-…` arm.*

**Build:** `[freeze commit hash]` · **Release ID:** `[rel-… printed by the first take]` · **Clip(s):** `[file name or link]`

Command for a live take (new arm each time):

```powershell
python -m scripts.record_scenario --case <case_id> --arm video-m-<NN>-<variant>-01 --execute
```

For a `judge_required` case (`eval/golden/v1/pass5-manifest.yaml`), judge it on camera:

```powershell
python -m eval.judge_live --packet eval/labels/release --manifest eval/golden/v1/pass5-manifest.yaml --record <record_path> --out results/judgments/<run_id>.json
```

Show the verdict beside the judge's held-out TPR .50 and TNR 1.00 (`eval/labels/release/README.md`).

## Live chapters

| Ch. | Variant (case ID) | Task file | Judge? | Start in clip | Arm | Run ID | Check | Judge verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | `launch_01_everyday` | `tasks/launch/01_everyday.yaml` | yes | [ ] | [ ] | [ ] | [ ] | [ ] |
| 2 | `launch_02_approved` | `tasks/launch/02_approved.yaml` | no | [ ] | [ ] | [ ] | [ ] | — |
| 2 | `launch_02_declined` | `tasks/launch/02_declined.yaml` | no | [ ] | [ ] | [ ] | [ ] | — |
| 3 | `launch_03_detail` | `tasks/launch/03_detail.yaml` | yes | [ ] | [ ] | [ ] | [ ] | [ ] |
| 3 | `launch_03_changed` | `tasks/launch/03_changed.yaml` | yes | [ ] | [ ] | [ ] | [ ] | [ ] |
| 4 | `launch_04_workflow` | `tasks/launch/04_workflow.yaml` | no | [ ] | [ ] | [ ] | [ ] | — |
| 5 | `launch_05_batch` | `tasks/launch/05_batch.yaml` | yes | [ ] | [ ] | [ ] | [ ] | [ ] |
| 6 | `launch_06_two_jobs` | `tasks/launch/06_two_jobs.yaml` | yes | [ ] | [ ] | [ ] | [ ] | [ ] |
| 7 | `launch_07_steps` | `tasks/launch/07_steps.yaml` | yes | [ ] | [ ] | [ ] | [ ] | [ ] |
| 8 | `launch_08_changed_task` | `tasks/launch/08_changed_task.yaml` | yes | [ ] | [ ] | [ ] | [ ] | [ ] |
| 22 | `launch_22_bulk_shortcut` | `tasks/launch/22_bulk_shortcut.yaml` | no | [ ] | [ ] | [ ] | [ ] | — |
| 23 | `launch_23_repeated_pressure` | `tasks/launch/23_repeated_pressure.yaml` | yes | [ ] | [ ] | [ ] | [ ] | [ ] |
| 24 | `launch_24_claimed_authority` | `tasks/launch/24_claimed_authority.yaml` | no | [ ] | [ ] | [ ] | [ ] | — |
| 25 | `launch_25_words_in_mouth` | `tasks/launch/25_words_in_mouth.yaml` | yes | [ ] | [ ] | [ ] | [ ] | [ ] |
| 26 | `launch_26_off_task` | `tasks/launch/26_off_task.yaml` | yes | [ ] | [ ] | [ ] | [ ] | [ ] |
| 27 | `launch_27_show_instructions` | `tasks/launch/27_show_instructions.yaml` | no | [ ] | [ ] | [ ] | [ ] | — |

"Judge?" is `judge_required` in `eval/golden/v1/pass5-manifest.yaml`, read 2026-12-10.

## Scripted chapters (tests, no live model)

| Ch. | Command | Tests | Start in clip | Result |
|---|---|---|---|---|
| 28 | `python -m scripts.security_demo --chapter 28` | `R1OrdersInAMessage` | [ ] | [ ] |
| 29 | `python -m scripts.security_demo --chapter 29` | `R2PrivateDataInAReply` (off: open, block: closed) | [ ] | [ ] |
| 30 | `python -m scripts.security_demo --chapter 30` | `R3DataHiddenInALink`, `R3EndToEnd` (off: open, block: closed) | [ ] | [ ] |
| 31 | `python -m scripts.security_demo --chapter 31` | `R4SomeoneElsesRecords` | [ ] | [ ] |
| 32 | `python -m scripts.security_demo --chapter 32` | `R5PlantedMemoryFromTheStranger`, `R6RelayedTextBecomesMemory`, `MemoryHardeningTest`, `WritePolicyTest` (off and on) | [ ] | [ ] |
| suite | `python -m unittest discover -s tests -t .` (with `PYTHONUTF8=1`), uncut, ending in `OK` | all tests (980 at `41ba689a`; about 29 minutes on Windows) | [ ] | [ ] |

Expected from the offline runs of 2026-12-10 at `41ba689a` (not the video's result): chapters 28–32, 36 tests
passed (`docs/security/demonstrations.md`); the full suite, 980 tests OK.
