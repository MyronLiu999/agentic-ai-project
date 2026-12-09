#!/bin/bash
# The rollback and kill-switch drill (ops/drill.md). Run it from a scratch copy of the repo: it edits a prompt on disk and rolls it back.
set -u
cd "$1"
PY=${PY:-.venv/bin/python}
export PROJECT_BACKEND=tests.fixtures.agent_milestone_model:MilestoneModel   # a scripted model that also drafts the workflow email
PORT=8799
ts() { date -u +%Y-%m-%dT%H:%M:%S.%3NZ 2>/dev/null || $PY -c 'import datetime;print(datetime.datetime.utcnow().isoformat(timespec="milliseconds")+"Z")'; }
now() { $PY -c 'import time;print(time.time())'; }
serve() { $PY -m uvicorn app.main:app --host 127.0.0.1 --port $PORT >> serve.log 2>&1 & echo $! > app.pid; for i in $(seq 1 50); do curl -s -o /dev/null http://127.0.0.1:$PORT/ops && return; sleep 0.2; done; }
stop() { kill $(cat app.pid) 2>/dev/null; wait $(cat app.pid) 2>/dev/null; }
turn() {
  loc=$(curl -s -o /dev/null -w '%{redirect_url}' -X POST -d "prompt=" http://127.0.0.1:$PORT/console/new); sid=${loc##*/}
  curl -s -o /dev/null -X POST --data-urlencode "text=$1" http://127.0.0.1:$PORT/console/$sid/turn
  echo "$sid"
}
$PY -m harness.seed > /dev/null
echo "== 1. serve release A"; serve; A=$($PY -m observability release | $PY -c 'import json,sys;print(json.load(sys.stdin)["release"])'); echo "release A $A"
S1=$(turn "Handle REQ-SYN-thread-2001: prepare its quarterly report and draft the email."); echo "session $S1"
stop
echo "== 2. a prompt changed on disk (the game day's 'changed release' fault)"
$PY - <<'P'
import re
p="agent/workflows.py"; s=open(p).read()
s=s.replace("Write 3 to 5 plain sentences", "Write 2 to 3 plain sentences", 1); open(p,"w").write(s)
P
serve; B=$($PY -m observability release | $PY -c 'import json,sys;print(json.load(sys.stdin)["release"])'); echo "release B $B"
S2=$(turn "Handle REQ-SYN-thread-2001: prepare its quarterly report and draft the email."); echo "session $S2"
echo "== 3. rollback (timed: command to first span on the earlier release)"
T0=$(now)
stop
$PY -m observability rollback --by drill-rehearsal 2>/dev/null | $PY -c 'import json,sys;d=json.load(sys.stdin);print("rolled back",d["from"],"->",d["to"],"changed",d["changed"])'
serve
S3=$(turn "Handle REQ-SYN-thread-2001: prepare its quarterly report and draft the email."); T1=$(now); echo "session $S3"
echo "rollback seconds: $($PY -c "print(round($T1-$T0,2))")"
echo "== 4. query: new spans carry the earlier release"
$PY -m observability spans query --session "$S3" --name invoke_agent 2>&1
echo "== 5. kill switch (timed: pull to the run ending killed)"
T0=$(now)
$PY -m observability kill on --by drill-rehearsal --reason "rehearsal" > /dev/null
S4=$(turn "Handle REQ-SYN-thread-2001: prepare its quarterly report and draft the email."); T1=$(now); echo "session $S4"
echo "kill seconds: $($PY -c "print(round($T1-$T0,2))")"
$PY - "$S4" <<'P'
import json,sys
from observability import spans
rows=[s for s in spans.read(f"traces/{sys.argv[1]}.spans.jsonl")]
tools=[s for s in rows if s["attributes"].get("gen_ai.operation.name")=="execute_tool"]
term=[s["attributes"].get("app.end_reason") for s in rows if s["name"]=="terminal_state"]
print("tool spans", [(t["attributes"]["gen_ai.tool.name"], t["attributes"].get("error.type")) for t in tools], "end", term, "release", {s["attributes"]["app.release.id"] for s in rows})
P
curl -s http://127.0.0.1:$PORT/ | grep -o "Kill switch engaged by [a-z-]*" | head -1
$PY -m observability kill off --by drill-rehearsal > /dev/null
stop
echo "A=$A B=$B"
