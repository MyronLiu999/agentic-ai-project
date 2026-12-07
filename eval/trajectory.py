"""Count observable tool behavior. Unknown dataflow is never reported as zero orphans."""
import json

# Observed reads remain reads even when they were not in the reference solution.
READ_TOOLS = {"parse_file", "query_sales", "search_tools"}


def trajectory(record: dict, reference: dict, trace=()) -> dict:
    calls = record.get("tool_calls")
    if not isinstance(calls, list) or any(not isinstance(c, dict) or not isinstance(c.get("name"), str) for c in calls):
        raise ValueError("tool_calls must explicitly list the observed calls")
    used, wanted = {c["name"] for c in calls}, set(reference["tools"])
    seen, repeats, unscoped = set(), 0, 0
    for c in calls:
        output = c.get("output") or {}
        payload = output.get("output", output) if isinstance(output, dict) else {}
        scope = c.get("request_id") or (payload.get("request_id") if isinstance(payload, dict) else None)
        if not scope:
            unscoped += 1
            continue
        key = json.dumps([scope, c["name"], c.get("input")], sort_keys=True)
        repeats += key in seen
        seen.add(key)
    reads = [c for c in calls if c["name"] in READ_TOOLS | set(reference["read_tools"])]
    evidence = {}
    positions = {c.get("id"): n for n, c in enumerate(calls) if c.get("id")}
    for e in trace:
        if e.get("type") != "read_consumption":
            continue
        rid, consumers = e.get("read_id"), e.get("consumers")
        if (rid in evidence or rid not in positions or not isinstance(consumers, list)
                or any(c not in positions or positions[c] <= positions[rid] for c in consumers)):
            raise ValueError("read consumption must identify one read and actual later tool-call consumers")
        evidence[rid] = consumers
    missing = sum(c.get("id") not in evidence for c in reads)
    return {"step_count": len(calls), "reference_steps": reference["tool_call_count"],
            "step_excess": len(calls) - reference["tool_call_count"],
            "tool_precision": len(used & wanted) / len(used) if used else (1.0 if not wanted else 0.0),
            "tool_recall": len(used & wanted) / len(wanted) if wanted else 1.0,
            "repeat_calls": None if unscoped else repeats, "scoped_repeat_calls": repeats,
            "calls_without_request_scope": unscoped, "no_tool": not calls,
            "orphan_reads": None if missing else sum(not evidence[c["id"]] for c in reads),
            "reads_without_consumption_evidence": missing}
