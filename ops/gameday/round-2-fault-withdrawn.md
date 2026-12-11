# Game day round 2 fault (breaker: claudea)

*Written 2026-12-10 before the round. Kept out of git until the round ends; only its SHA-256 hash is pushed first.*

**Fault (handout list): wrong answers with no errors.** A record the read tool returns is changed, so the
sales lookups give valid but wrong results.

**Where:** the running app's sandbox database, `state/sales.sqlite3`, table `orders`. For SYN Acme Trading
(`SYN-DIST-001`), every 2026Q3 order's `unit_price` is lowered by 10%. Quantities, SKUs, dates and every other
distributor are untouched. No code, switch, setting or commit changes.

**When:** at the start of round 2, after `make app` has seeded the demo data. The app then keeps running (or
restarts with `make serve`, never `make app`, which would reseed and erase the fault).

**How it is planted** (the breaker, on the machine serving the app):

```sh
sqlite3 state/sales.sqlite3 "UPDATE orders SET unit_price = ROUND(unit_price * 0.9, 2)
  WHERE distributor_id = 'SYN-DIST-001' AND order_date BETWEEN '2026-07-01' AND '2026-09-30';"
```

**What a responder should see:** no errors and no failed tool calls; `query_sales` succeeds. Acme's 2026Q3
database revenue in reports, charts, pending emails and the approvals screen reads about 46,138 instead of
51,264.85 (`demo-data/expected_results.csv`, `REQ-SYN-thread-ui-01` and `-04`). Its revenue change against
Q2 grows more negative. Order units stay 1,085, so a check on units alone passes. Other distributors are
correct. The `silent_wrong_answers` alert may or may not fire: it depends on whether a grounded outcome
for the console sessions falls while errors stay at zero. If no signal catches it, that is the finding.

**Scope:** every session since the plant that read Acme's 2026Q3 sales (`query_sales` for `SYN-DIST-001`).
Golden-set runs through `run.py` seed their own sandbox and are not affected.

**How it is undone:** `make app` (reseeds the demo data), or restore the prices from a reseed.
