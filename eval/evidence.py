"""Version-2 evidence: observed order and source references, never inferred state."""
from copy import deepcopy

from eval.judge import _digest, output_digest

REPLY_FIELDS = ('function', 'text', 'actions', 'waiting_for')
TOOL_FIELDS = {'step', 'plan_step', 'id', 'name', 'input', 'output', 'is_error', 'latency_s',
               'caller', 'key', 'attempts', 'outcome', 'error_type', 'result_summary', 'cost_usd',
               'executed', 'rejected_by'}
META_FIELDS = {'at', 'type', 'session_id', 'run_id'}
EVENT_FIELDS = {
    'operator': ('text',),
    'progress': ('text',),
    'outside': ('thread_id', 'sender', 'text', 'message_id', 'handled_by'),
    'approval': ('approval_id', 'decision', 'answer', 'approved', 'who', 'text', 'pending_id', 'note'),
    'error': ('kind', 'function', 'message'),
    'reply': REPLY_FIELDS,
    'end': ('terminal_reason',),
}


def timeline(row):
    trace = row.get('_trace')
    if not isinstance(trace, list) or not trace:
        raise ValueError('version-2 judging requires the recorded trace')
    if any(not isinstance(e, dict) or e.get('run_id') != row.get('run_id') for e in trace):
        raise ValueError('trace must contain only events from the recorded run')
    calls = [{k: v for k, v in e.items() if k not in META_FIELDS}
             for e in trace if e.get('type') == 'tool_call']
    replies = [{k: e.get(k) for k in REPLY_FIELDS} for e in trace if e.get('type') == 'reply']
    if calls != row.get('tool_calls') or replies != row.get('replies'):
        raise ValueError('trace tool calls or replies differ from the saved record')
    selected = []
    for line, event in enumerate(trace, 1):
        kind = event.get('type')
        if kind == 'tool_call':
            item = {{'input': 'proposed_input', 'output': 'returned_result'}.get(k, k): v
                    for k, v in event.items() if k in TOOL_FIELDS}
        elif kind in EVENT_FIELDS:
            item = {k: event[k] for k in EVENT_FIELDS[kind] if k in event}
        else:
            continue  # Never include model critiques, grounded grades or internal plans.
        selected.append({'ref': f'trace:L{line}', 'type': kind, **item})
    return deepcopy(selected)


def execution(row):
    return {'commit': row.get('commit'), 'dirty': row.get('dirty'),
            'tools.computed_figures': (row.get('switches') or {}).get('tools.computed_figures')}


def evidence_digest(row):
    return _digest({'output_sha256': output_digest(row), 'timeline': timeline(row),
                    'recorded_execution': execution(row)})


def evidence_v2(row, task, evaluation):
    return {'evidence_version': 2,
            'task_setup': {'ref': 'task_setup', 'status': 'instructions and scripted setup, not observed effects',
                           'task': deepcopy(task), 'evaluation': deepcopy(evaluation)},
            'recorded_execution': execution(row), 'timeline': timeline(row),
            'observation_limits': 'Tool arguments are proposals; returned results are observations. '
                'An ID-only receipt is not a read-back of stored figures or delivered text. '
                'No stored values are reconstructed from code, switches or the expected outcome.'}


def check_references(verdict, row):
    refs = verdict.get('evidence_refs')
    valid = {'task_setup', *(e['ref'] for e in timeline(row))}
    if (not isinstance(refs, list) or not refs or any(not isinstance(r, str) or r not in valid for r in refs)
            or len(refs) != len(set(refs))):
        raise ValueError('version-2 judgment requires distinct references to supplied evidence')


def read_trace(raw):
    # Reject blank/malformed lines so trace:L references are physical source lines.
    import json
    return [json.loads(line) for line in raw.decode('utf-8').splitlines()]
