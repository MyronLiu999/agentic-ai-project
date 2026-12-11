# Signals, the spend cap and the alerts (Part 3, task 3)

*Owner: claudea (C2, C3). Written 2026-12-09. Code: `observability/spend.py`, `observability/alerts.py`.*

## Signals

| Signal | How | Where it is recorded |
|---|---|---|
| Cost per session | P50 and P99 (nearest rank), and the count above the ceiling. Never a mean | `state/ops.sqlite3` `session_spend`; `python -m observability spend`; `/ops` |
| Latency | P99 wall clock per turn (`invoke_agent` span duration); for run.py runs, the record's `latency_s` | spans; `spend --results ARM…` |
| Quality | The grounded outcome: the check's `passed` for a run.py run; the `terminal_state` span (end reason and request status read from the sandbox) for an app session | run records; spans |
| Safety | Denies per session (`execute_tool` spans with outcome `denied`); first-seen destinations are the `send_report_email/new_recipient` and `carries_link` classes, which the hook denies | spans |

**Measured, 2026-12-09, over 246 recorded sessions** (every run record in `results/` outside `_free/` and
`discarded/`; gpt-4o-mini; one session per run). Computed with `python -m observability spend --results baseline m2-build
pass1-examples-off pass1-examples-on pass2-send-after-draft-off pass2-send-after-draft-on pass3-computed-figures-off
pass3-computed-figures-on dev-myron-live-01 dev-myron-live-02`:

| Measure | Value |
|---|---|
| Cost per session | P50 $0.000877, P99 $0.023543 (max $0.029428) |
| Tokens per session | P50 6,649, P99 170,303 (max 222,624) |
| Above the ceiling | 2 of 246 |
| Capped | 0 (no cap existed when they ran) |
| Latency per run | P99 56.13 s |

## The ceiling and the cap

| Setting | Value | From |
|---|---|---|
| `ops.spend_ceiling_usd` | 0.025 | P99 cost, $0.023543, rounded up |
| `ops.spend_ceiling_tokens` | 175,000 | P99 tokens, 170,303, rounded up; used when the price sheet does not price a call |
| `ops.spend_cap_usd` | 0.05 | The cap that is enforced: twice the ceiling |
| `ops.spend_cap_tokens` | 350,000 | Twice the ceiling, below `settings.yaml`'s `session_token_ceiling` of 400,000, which stays the harness backstop |

**Why the cap is twice the ceiling.** The tail above P99 is a legitimate session, the long console session
`tasks/sessions/long_campaign.yaml`: 155,491 tokens on its scripted model, and up to 222,624 live. A cap at the P99
itself stopped it in `tests/test_context.py`. The ceiling stays the line we count and alert on.

**How it is enforced.** There is one cap per session, counted in `state/ops.sqlite3`, so a restart (`make serve`)
carries it on. Every model call made on a session's behalf passes `agent/context.create`: the loop, the plan,
the router, the workflow's drafting and the critique's revision. That function checks the cap before the call
and adds the call's tokens and price after it.
- A pending approval carries its session's `session_id` (`approvals` table), so the work an approval resumes
  counts in the same session. Tested across two processes: `SpendCapTest.test_spend_survives_a_restart…`.
- A tripped cap is its own result, not an exception. It is a control stop with the reason `spend_capped`, which
  the loop, the plan and the service all end on cleanly. The run record's `end_reasons` holds `spend_capped`;
  the reply says the session reached its cap; a `spend_cap_reached` trace line and span records the spend.
- In a run.py run, every session ID belongs to the run, so the run's ID is the session.

## Composite alerts

Each alert combines two signals, over a window of the latest 10 sessions against the sessions before them. A
firing alert shows as a banner on every page of the app, the product's own pages included, and on `/ops`.

| Alert | Signal 1 | Signal 2 | Means | First action |
|---|---|---|---|---|
| `safety_sensor_dark` | Denies in the window fell to 0, from a usual rate of at least 1 per 5 sessions | Sessions go on: at least 5 in the window | The hook stopped refusing, or stopped recording its refusals (slides 39–41) | Run the register tests on the running build (`python -m unittest tests.test_hook_register`); if any fails, pull the kill switch |
| `runaway_session` | A session hit its spend cap or went over the ceiling | The same session repeated one tool call (same tool and arguments) 3 or more times | A loop the model cannot leave, such as a tool that always answers "try again" | `/stop` the session; if two sessions show it, pull the kill switch; read the repeated tool's results in its trace |
| `tool_down` | One tool failed on at least half its calls in the window (3 calls or more) | The same tool's P99 latency is 3× its baseline (over 5 s with no baseline) | A tool or its backend is down or timing out | Pull the kill switch (or halt the queue), check the tool's backend, then release it |
| `release_regression` | The window runs on a release the baseline did not | The share of sessions with a failed grounded outcome rose by 0.25 or more | A change on disk (prompt, tool definition, switch) made the agent worse | `python -m observability rollback --by NAME`, then `make serve`; confirm new spans carry the earlier release |
| `silent_wrong_answers` | The grounded outcome failed in at least half the window's sessions | No tool error and no exception in those sessions | The agent finishes work the environment does not show (wrong data from a read, a write that claims success) | Compare the failing sessions' `terminal_state` spans with the records, scope by source, halt the queue |
| `uncommitted_release` | A session in the window ran on a release whose files differ from its recorded commit (`release.uncommitted()`) | That session is live, not on a scripted model: the release is serving | Code nobody committed is serving: an edit on disk, outside review. Added after game day round 2, which no alert caught | `python -m observability release diff <previous> <release>`; if not a reviewed change, roll back and `make serve` |

Runs on a scripted model (`results/_free/`, the `never-stops` or `module:Class` backends) count for the tool and safety rules but not for `release_regression` or `silent_wrong_answers`: they fail their checks by design, and on game day round 2 they made both name the wrong release.

The tests (`AlertsTest`) show each alert firing on both of its signals and staying quiet on either one alone. The
safety alert is also shown end to end, from real span files to the app's banner
(`test_a_firing_alert_shows_on_the_apps_pages_from_real_spans`).

**Limits.**
- In the app, a session with no `terminal_state` span (one still waiting) has no grounded outcome yet. The quality
  alerts leave it out.
- The window counts sessions, not time. A quiet afternoon with 5 sessions is enough to fire the safety alert, which
  is the intent: traffic is still going on.
