# Operations (final project, Part 3)

*Owner: claudea (C1–C8 in `PLAN_FINAL.md`). Written 2026-12-09 on branch `claudea-final`. The code is in
`observability/`; this folder holds the evidence and procedures, which `make check` counts as non-code.*

| Piece | Where in the code | Evidence (runs with `make test`) | Doc |
|---|---|---|---|
| Session-scoped spans, release ID on every span | `observability/spans.py`; flushed by the seam at the end of `agent/service.py` | `tests/test_observability.py` `SpansTest` | [telemetry.md](telemetry.md) |
| Capture tiers, sampling, retention, content access | `ops.span_content`, `ops.span_sample_rate` in `switches.yaml`; `python -m observability prune` | `SpansTest.test_content_is_off_by_default…`, `…sampling…` | [telemetry.md](telemetry.md) |
| Spend cap per session, durable, every model call | `observability/spend.py`; seam in `agent/context.create` | `SpendCapTest` (cap ends the run `spend_capped`; restart + approval resume counted) | [signals.md](signals.md) |
| Composite alerts in the app | `observability/alerts.py`; banner in `app/templates/base.html`, `/ops` | `AlertsTest` (each fires on both signals, not on one) | [signals.md](signals.md) |
| Release identifier | `observability/release.py` | `ReleaseTest.test_the_identifier_covers…` | [release.md](release.md) |
| Rollback | `python -m observability rollback --by NAME` | `ReleaseTest.test_rollback_writes_the_previous_release_back_and_new_spans_carry_it` | [release.md](release.md), [drill.md](drill.md) |
| Kill switch outside the agent | `observability/killswitch.py`; seams in `policy/hook.decide` (first check) and `agent/context.create` | `KillSwitchTest` | [release.md](release.md), [drill.md](drill.md) |
| Replay, two ways | `observability/replay.py` (recorded); `/resume`, `make serve` (re-execution) | `python -m observability.replay …` (output in [gameday/README.md](gameday/README.md)) | [gameday/README.md](gameday/README.md) |
| Runbook and on-call owner | — | — | [runbook.md](runbook.md) |
| Eight readiness rows | — | — | [readiness.md](readiness.md) |

Operator commands: `python -m observability --help`. The app's operations page is `/ops`.
