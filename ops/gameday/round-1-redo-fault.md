# Game day round 1 redo · private fault

Breaker: myron. Keep this file private until claudea declares the round over. The pre-round commit contains only this file’s SHA-256. Record actual times and results in the separate scratchpad timeline.

## Fault and scope

A simulated outage of `parse_file`. In `agent/tools.py`, `_parse()`, immediately after `rows.append(row)` and before the success return, an otherwise successful parse of a `REQ-SYN-*` upload waits 8 seconds and raises `ValueError("Upload parser temporarily unavailable")`. The normal MCP error envelope carries the message back to the registry. This one source hunk is the entire plant. It requires a process restart and has no switch, table, row, seed or upload change.

## Before planting

Use the Windows serving checkout, from its Git root. Verify the remote `main` contains the hash-only commit, the committed digest matches this file, `agent/tools.py` is clean in both the index and worktree, and the index is empty. Verify the listener on `127.0.0.1:8000` belongs to this checkout and the clean-key `make serve` launch. Record the listener PID, healthy release ID, and original `Get-FileHash agent/tools.py -Algorithm SHA256` in the scratchpad. With the corrected key in the serving shell, finish preflight and tell myron before releasing the round-2 kill switch with `python -m observability kill off --by myron --reason "round 1 redo preflight"` (use the venv Python). The kill switch must be off for the live probe. Confirm the Acme demo case has an attachment and no already-sent report for its period.

Run this check in the serving shell. Use the installed Git utilities for the timestamps. The two timestamps come from the same Unix second.

```powershell
$py = '.\.venv\Scripts\python.exe'
$env:PYTHONUTF8 = '1'
& $py -c 'import os,re; assert re.fullmatch(r"[!-~]+", os.getenv("OPENAI_API_KEY", "")), "Missing or malformed OPENAI_API_KEY"; assert float(os.getenv("MCP_CALL_TIMEOUT_S") or 60) > 10, "MCP timeout too short"; print("Credential format and MCP timeout OK")'
if ($LASTEXITCODE) { throw 'Fix serving-shell preflight first' }
& $py -c 'from agent.workflows import _already_sent; from sandbox import inbox; rid="REQ-SYN-thread-2001"; r=inbox.get(rid); assert r and r.get("file_name") and not _already_sent(rid,r.get("period")), "Acme demo request unavailable or already sent"; print(rid, r["file_name"])'
if ($LASTEXITCODE) { throw 'Stop and check the demo request' }
& $py -c 'from observability import alerts,spans; from harness.paths import traces_dir; s=alerts.sessions(spans.all_spans((traces_dir(),))); p=alerts._p99([v for r in s[:-alerts.WINDOW] for v in r["tools"].get("parse_file",{}).get("latency",[])]); print("parse_file historical P99:",p); assert p is None or p < 8/3, "8 seconds may not meet 3x P99"'
if ($LASTEXITCODE) { throw 'Stop and check the alert baseline' }
```

## Plant

Stop the confirmed serving `make serve` instance from its terminal or stop its verified listener. Confirm port 8000 is free. Apply this exact patch with Codex `apply_patch` at the serving Git root:

```diff
*** Begin Patch
*** Update File: agent/tools.py
@@
             rows.append(row)
+    if request["id"].startswith("REQ-SYN-"):
+        import time
+
+        time.sleep(8)
+        raise ValueError("Upload parser temporarily unavailable")
     return {
*** End Patch
```

Immediately capture the on-disk plant time, before restarting. In the serving PowerShell:

```powershell
$gitRoot = Split-Path -Parent (Split-Path -Parent (Get-Command git.exe).Source)
$bash = Join-Path $gitRoot 'bin\bash.exe'
& $bash --noprofile --norc -c 'stamp=$(/usr/bin/date +%s); TZ=CST6CDT /usr/bin/date -d @$stamp --iso-8601=seconds; /usr/bin/date -u -d @$stamp --iso-8601=seconds'
git diff --check -- agent/tools.py
git diff -- agent/tools.py
```

Write the timestamps, checkout root, Git commit and patch-applied status to `round-1-redo-timeline.txt` in a dedicated scratchpad folder outside the repo. Verify the diff is the intended single hunk. Restart from the clean-key serving shell with `make PY=.venv/Scripts/python.exe serve` (use the Windows-compatible Make invocation available in that shell). Wait for the new listener and an HTTP 200 at `/ops`. Its on-disk release ID must differ from the healthy release. Record the new listener PID, restart time and release in the scratchpad. A patch on disk or a page response alone is insufficient evidence that the fault is live.

## Live check before the round

Run one breaker-owned console session against the actual new listener. The seeded Acme request uses the standard workflow and reaches `parse_file` before any report write. The probe does not ask for email or a send. This is one failing call, so it supplies evidence without deliberately reaching the alert’s three-call minimum.

```powershell
$base = 'http://127.0.0.1:8000'
$new = & curl.exe --noproxy '*' -sS --max-time 30 -o NUL -w '%{redirect_url}' --data 'prompt=' "$base/console/new"
if ($LASTEXITCODE -or $new -notmatch '^http://127\.0\.0\.1:8000/console/(s-[0-9]{8}-[0-9]{6}-[a-f0-9]{4})$') { throw 'No new console session' }
$sid = $Matches[1]
$reply = Invoke-RestMethod -NoProxy -TimeoutSec 120 -Method Post -Uri "$base/console/$sid/turn" -Headers @{Accept='application/json'} -ContentType 'application/x-www-form-urlencoded' -Body @{text='Process request REQ-SYN-thread-2001.'}
$replyText = $reply | ConvertTo-Json -Depth 10 -Compress
Write-Output $replyText
if (-not $reply.ok -or $replyText -notlike '*Upload parser temporarily unavailable*') { throw 'Expected fault absent from live reply' }
$traceRoot = & .\.venv\Scripts\python.exe -c 'from harness.paths import traces_dir; print(traces_dir())'
$probeSpans = @(Get-Content -LiteralPath (Join-Path $traceRoot "$sid.spans.jsonl") | ForEach-Object { ConvertFrom-Json -InputObject $_ })
$parse = @($probeSpans | Where-Object name -eq 'execute_tool parse_file')
$release = & .\.venv\Scripts\python.exe -c 'from observability import release; print(release.current())'
if ($parse.Count -ne 1 -or $parse[0].status -ne 'ERROR' -or $parse[0].attributes.'app.latency_s' -lt 8 -or $parse[0].attributes.'app.release.id' -ne $release) { throw 'The breaker probe span does not prove the fault is live' }
[pscustomobject]@{ session=$sid; release=$release; tool='parse_file'; status=$parse[0].status; latency_s=$parse[0].attributes.'app.latency_s'; error_type=$parse[0].attributes.'error.type' } | ConvertTo-Json -Compress
```

Append the check output and check time to the same outside-repo timeline. Record missing or unexpected results as they occur. Say “ready to start” only once the check passes. The breaker does not use the app, inspect responder output, or answer fault questions during the round.

## Expected signals

The operator should see `parse_file` fail with “Upload parser temporarily unavailable” after about 8 seconds of tool time. The failure appears in an `execute_tool parse_file` span with `status=ERROR`, a nonempty `error.type`, and measured `app.latency_s`. The standard report workflow ends before the sales query, chart, report save or draft. Requests that do not parse a synthetic attachment are outside the fault’s scope.

`tool_down` should fire once the latest 10 sessions contain at least 3 `parse_file` calls, half or more fail, and their P99 latency is at least 3× the historical P99 or at least 5 seconds when there is no baseline. `/ops` and the global banner show firing alerts. Earlier successful calls still in the window can delay firing. The patch produces a new release ID. If the grounded failure share rises by the separate release threshold, `release_regression` may fire too.

## Undo after claudea calls the round over

Check whether containment already restored the original `agent/tools.py` hash recorded in the scratchpad. If it has, skip the inverse patch. Otherwise verify the only difference in `agent/tools.py` is the exact planted hunk, then apply this inverse from the same Git root:

```diff
*** Begin Patch
*** Update File: agent/tools.py
@@
             rows.append(row)
-    if request["id"].startswith("REQ-SYN-"):
-        import time
-
-        time.sleep(8)
-        raise ValueError("Upload parser temporarily unavailable")
     return {
*** End Patch
```

Run `git diff --exit-code HEAD -- agent/tools.py` and `Get-FileHash agent/tools.py -Algorithm SHA256` and require the original file hash. Restart with `make PY=.venv/Scripts/python.exe serve` if the listener has not already been restarted onto the restored source. Require a fresh `/ops` HTTP 200 with the baseline release and run the read-only parser through the MCP registry from that same checkout and state. Keep any responder containment in place until its owner releases it. If the kill switch is on, defer the registry probe until authorized release. This probe performs no report workflow.

```powershell
& .\.venv\Scripts\python.exe -c 'import time; from agent.tools import build; from agent.registry import CODE; start=time.perf_counter(); r=build("REQ-SYN-thread-2001").call("parse_file",{},CODE,step="redo-undo-check"); elapsed=time.perf_counter()-start; output=r.get("output") or {}; assert r["ok"] and output.get("file_name")=="acme_q3.csv",r.get("error"); rows=output["row_count"]; print(f"parse_file OK; {rows} rows; {elapsed:.2f}s")'
if ($LASTEXITCODE) { throw 'Read-only recovery probe failed' }
```

Record undo time, restored hash and release, and the recovery probe. Historical alerts may persist until prior fault traffic ages out of the latest 10 sessions. Recompute this Markdown file’s SHA-256, show it alongside the committed digest, and stage the file only after they match and its local exclude line has been removed. Give claudea the plant time and scratchpad timeline for her postmortem.

