# Fresh-checkout rehearsal (claudea, C8), 2026-12-09

A rehearsal of the final fresh-checkout check, not the check on the `final` tag. Run by claudea's Claude Code
session, offline (no key, no model call).

| Step | Command | Result |
|---|---|---|
| Clone | `git clone --branch claudea-final https://github.com/MyronLiu999/agentic-ai-project.git` | `74a747c` |
| Install | `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` (Python 3.15.2) | exit 0 |
| Seed | `.venv/bin/python -m harness.seed` | exit 0 |
| Tests | `make test` | 848 tests, OK |
| Checks | `make check` | all four checks pass |
| Serve | `.venv/bin/python -m uvicorn app.main:app --port 8798` | `/`, `/console`, `/queue`, `/threads`, `/approvals`, `/traces`, `/ops` all HTTP 200 |

Repeat on the commit tagged `final`, after the final runs, and record it here.
