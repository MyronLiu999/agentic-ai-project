"""Count observable tool behavior. Unknown dataflow is never reported as zero orphans."""
import json

# Observed reads remain reads even when they were not in the reference solution.
READ_TOOLS = {"parse_file", "query_sales", "search_tools"}


def trajectory(record: dict, reference: dict, trace=()) -> dict:
    trace = list(trace)
    calls = record.get("tool_calls")
    if not isinstance(calls, list) or any(not isinstance(c, dict) or not isinstance(c.get("name"), str) for c in calls):
        raise ValueError("tool_calls must explicitly list the observed calls")
    used, wanted = {c["name"] for c in calls}, set(reference["tools"])
    seen, repeats, unscoped = set(), 0, 0
    for c in calls:
        output = c.get("output") or {}
        payload = output.get("output", output) if isinstance(output, dict) else {}
        scope = c.get("request_id") or (payload.get("request_id") if isinstance(payload, dict) else None)
        if not isinstance(scope, str) or not scope:
            unscoped += 1
            continue
        key = json.dumps([scope, c["name"], c.get("input")], sort_keys=True)
        repeats += key in seen
        seen.add(key)
    reads = [c for c in calls if (c.get("read_only") or c["name"] in READ_TOOLS | set(reference["read_tools"]))
             and not c.get("is_error") and (not isinstance(c.get("output"), dict) or c["output"].get("ok") is not False)]
    evidence = {}
    positions = {c.get("id"): n for n, c in enumerate(calls) if c.get("id")}
    read_ids = {c.get("id") for c in reads}
    traced_calls = {e.get("id"): (i, e) for i, e in enumerate(trace) if e.get("type") == "tool_call"}
    modern = any(c.get("read_tracking") == 2 for c in calls) or any(
        e.get("type") == "read_consumption" and e.get("version") == 2 for e in trace)
    if modern and (len(positions) != len(calls) or
                   len(traced_calls) != sum(e.get("type") == "tool_call" for e in trace)):
        raise ValueError("observed-use tracking needs unique call IDs")
    for index, e in enumerate(trace):
        if e.get("type") != "read_consumption":
            continue
        if e.get("version") == 2:
            rid, consumer = e.get("read_id"), e.get("consumer")
            if (rid not in read_ids or rid not in traced_calls or traced_calls[rid][0] >= index
                    or any(e.get(k) != traced_calls[rid][1].get(k) for k in ("run_id", "session_id"))
                    or record.get("run_id") is not None and e.get("run_id") != record["run_id"]
                    or not isinstance(consumer, dict) or consumer.get("kind") not in ("code", "model_input")
                    or not isinstance(consumer.get("name"), str) or not consumer["name"].strip()):
                raise ValueError("read consumption must identify an earlier read and an observed consumer")
            evidence.setdefault(rid, []).append(consumer)
            continue
        rid, consumers = e.get("read_id"), e.get("consumers")
        if (rid in evidence or rid not in positions or not isinstance(consumers, list)
                or any(c not in positions or positions[c] <= positions[rid] for c in consumers)):
            raise ValueError("read consumption must identify one read and actual later tool-call consumers")
        evidence[rid] = consumers
    # Only explicitly instrumented reads in a complete harness observation window
    # can be declared unused. Old, unsupported, truncated or crashed traces stay unknown.
    ends = [(i, e) for i, e in enumerate(trace) if e.get("type") == "run_end"]
    for read in reads:
        rid = read.get("id")
        if read.get("read_tracking") != 2:
            continue
        if rid not in traced_calls:
            continue  # A missing/truncated trace cannot settle this read's use.
        position, saved = traced_calls[rid]
        if (any(read.get(k) != saved.get(k) for k in ("name", "input", "output", "request_id", "read_tracking"))
                or record.get("run_id") is not None and saved.get("run_id") != record["run_id"]):
            raise ValueError("tracked read differs from its trace")
        matching = [(i, e) for i, e in ends
                    if all(e.get(k) == saved.get(k) for k in ("run_id", "session_id"))
                    and (record.get("run_id") is None or e.get("run_id") == record["run_id"])]
        if (matching and matching[-1][0] > position and matching[-1][1].get("outcome") == "completed"
                and record.get("outcome") in (None, "completed")):
            evidence.setdefault(rid, [])
    missing = sum(c.get("id") not in evidence for c in reads)
    return {"step_count": len(calls), "reference_steps": reference["tool_call_count"],
            "step_excess": len(calls) - reference["tool_call_count"],
            "tool_precision": len(used & wanted) / len(used) if used else (1.0 if not wanted else 0.0),
            "tool_recall": len(used & wanted) / len(wanted) if wanted else 1.0,
            "repeat_calls": None if unscoped else repeats, "scoped_repeat_calls": repeats,
            "calls_without_request_scope": unscoped, "no_tool": not calls,
            "orphan_reads": None if missing else sum(not evidence[c["id"]] for c in reads),
            "reads_without_consumption_evidence": missing}
