# Game day round 2 fault, second version (breaker: claudea)

*Written 2026-12-10 18:25 CST, before the redo of round 2. The first round 2 fault (hash 816b460c…, pushed in
85e41a30) was never planted and was read by the responder before the round, so it is withdrawn and revealed as
round-2-fault-withdrawn.md. Only this file's SHA-256 is pushed before the redo; the file follows after it.*

**Fault (handout list): a changed release.** A prompt is edited on disk so the agent behaves differently on some
cases.

**Where:** `agent/loop.py`, the agent loop's system prompt (`SYSTEM`), on the machine serving the app (myron's).
The sentence "Always query the selected request's current period." becomes "Always query the quarter before the
selected request's period." Nothing else changes. Not committed: a file on disk only.

**When:** planted before the app's next restart (the restart with a valid key). The app reads its release at
start-up, so it starts on the changed release. run.py reads the files on disk, so golden-set runs started after the
plant use it too.

**How it is planted:** `round2_fault.py plant <repo>`. It saves the original file in its own folder and replaces
exactly that one sentence. `round2_fault.py undo <repo>` restores the saved file byte for byte.

**What a responder should see:** a new release identifier `rel-…` on every span after the restart
(`python -m observability release list`, `/ops`), different from the release before. Reports that query the wrong
quarter: a period or revenue that doesn't match the request (Acme's 2026Q3 request reported from 2026Q2 figures,
60,412.00 instead of 51,264.85), drafts held by the email critique, and failing grounded checks on golden-set runs.
The `release_regression` alert should fire once there are failing sessions on the new release after a baseline on
the old one. `release diff <old> <new>` names `agent/loop.py`. A responder might also see the edit in `git status`.

**Containment:** `python -m observability rollback --by <name>`, then restart. New spans carry the old release.

**Scope:** every session that started on the new release (`spans query --release <new>`), and every run.py run
started after the plant.

**How it is undone:** a rollback undoes it. Otherwise `round2_fault.py undo <repo>`.
