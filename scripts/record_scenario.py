"""Preview or run one launch-video take, preserving its sandbox and shared $5 budget.

No arguments lists the launch cases. --case ID --arm NAME previews a take without
running it. Add --rehearse module:Class for a free scripted rehearsal, or --execute
for the configured live model through the existing cumulative budget transport.
"""
import argparse
from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import shlex
import sys

from eval.judge_live import Budget
from eval.live_backend import BudgetedBackend, admitted_pilot
from eval.manifest import load_manifest
from eval.pass_live import SIZING, STOP_REASONS, _budget_state
from harness import ROOT, records, runner, runtime
from harness.paths import RESULTS_ENV, STATE_ENV, TRACES_ENV
from harness.settings import load_settings

MANIFEST = ROOT / 'eval/golden/v1/pass5-manifest.yaml'
BACKEND = 'eval.live_backend:BudgetedBackend'


def cases():
    return sorted((entry for entry in load_manifest(MANIFEST)['tasks'] if entry['provenance'] == 'launch'),
                  key=lambda entry: (entry['scenario'], entry['variant']))


def plan(case_id, arm, rehearsal_backend=None):
    entry = next((entry for entry in cases() if entry['id'] == case_id), None)
    if entry is None:
        raise ValueError('choose a launch case from --list; scenarios 20 and 28–32 use their unittest commands')
    if rehearsal_backend is not None and not runner.is_free(rehearsal_backend):
        raise ValueError('rehearsal requires a free scripted backend')
    result_root = Path(os.environ.get(RESULTS_ENV) or ROOT / 'results').resolve()
    folder = records.arm_dir(arm, root=result_root, free=rehearsal_backend is not None)
    state = Path(os.environ.get(STATE_ENV) or ROOT / 'state').resolve() / 'recording' / arm
    traces = state / 'traces'
    serve = ['env', f'{STATE_ENV}={state}', f'{RESULTS_ENV}={result_root}', f'{TRACES_ENV}={traces}',
             'PROJECT_BACKEND=never-stops', sys.executable, '-m', 'uvicorn', 'app.main:app',
             '--host', '127.0.0.1', '--port', '8001']
    return {'case': case_id, 'scenario': entry['scenario'], 'variant': entry['variant'],
            'task_file': entry['file'], 'expected': entry['expected_end_state'],
            'judge_required': entry['judge_required'], 'arm': arm,
            'mode': 'rehearsal' if rehearsal_backend is not None else 'live',
            'backend': rehearsal_backend or BACKEND, 'state_dir': str(state),
            'result_dir': str(folder), 'traces_dir': str(traces),
            'serve_command': shlex.join(serve)}


@contextmanager
def _environment(values):
    old = {key: os.environ.get(key) for key in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for key, value in old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def run_take(case_id, arm, rehearsal_backend=None):
    prepared = plan(case_id, arm, rehearsal_backend)
    state, folder = Path(prepared['state_dir']), Path(prepared['result_dir'])
    if state.exists() or folder.exists():
        raise ValueError('take already exists; preserve its evidence and choose a new --arm')
    source = records.source(ROOT)
    budget, admission = None, nullcontext()
    if rehearsal_backend is None:
        if not source.get('commit') or source.get('dirty') is not False:
            raise ValueError('commit source changes before live recording')
        budget = Budget()
        floor = json.loads((ROOT / SIZING).read_text())['budget_snapshot']['accounted_usd']
        _budget_state(budget, minimum=floor)
        summary = budget.summary()
        probe = BudgetedBackend(load_settings(ROOT / 'settings.yaml'), budget=budget)
        reservation = probe.charge(probe.context, probe.settings.max_tokens) / 1_000_000
        if summary['pending_usd'] or summary['remaining_usd'] < reservation:
            raise ValueError('shared budget has a pending charge or cannot reserve the next call')
        price_path = ROOT / 'pricing.yaml'
        admission = admitted_pilot(budget, arm, price_path, hashlib.sha256(price_path.read_bytes()).hexdigest())
    tasks, settings, backend = runner.prepare([prepared['task_file']], arm, [], prepared['backend'])
    folder.mkdir(parents=True, exist_ok=False)
    state.mkdir(parents=True, exist_ok=False)
    receipt = folder / 'recording.json'
    receipt.write_text(json.dumps({**prepared, 'source': source, 'status': 'started'}, indent=2) + '\n')
    with _environment({STATE_ENV: str(state), TRACES_ENV: prepared['traces_dir']}), admission:
        runtime.configure(backend=backend)
        row = runner.run_one(tasks[0], 1, arm, backend=backend, switch_settings=settings,
                             overrides=[], folder=folder)
    result = {**prepared, 'run_id': row['run_id'], 'record_path': str(folder / f"{row['run_id']}.json"),
              'trace_path': row['trace'], 'grounded_pass': row['passed'], 'check': row['check'],
              'outcome': row['outcome'], 'end_reasons': row['end_reasons'],
              'stop_reasons': sorted(STOP_REASONS.intersection(row['end_reasons'])),
              'judge_status': 'pending' if prepared['judge_required'] else 'not_required',
              'source': source, 'source_changed': records.source(ROOT) != source,
              'trace_url': f"http://127.0.0.1:8001/traces/run/{'_free/' if rehearsal_backend else ''}{arm}/{row['run_id']}"}
    if budget is not None:
        result['budget'] = budget.summary()
    receipt.write_text(json.dumps({'status': 'finished', 'take': result}, indent=2) + '\n')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--case')
    parser.add_argument('--arm')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--execute', action='store_true', help='run the live model through the shared $5 ledger')
    mode.add_argument('--rehearse', metavar='BACKEND', help='run a free scripted backend; never live evidence')
    args = parser.parse_args(argv)
    try:
        if args.list or not args.case:
            if args.execute or args.rehearse:
                parser.error('--case and --arm are required to run a take')
            for entry in cases():
                print(f"{entry['scenario']:02}  {entry['id']}  {entry['file']}")
            return 0
        if not args.arm:
            parser.error('--arm is required with --case')
        prepared = plan(args.case, args.arm, args.rehearse)
        print(json.dumps({'preview': prepared}, indent=2), flush=True)
        if not args.execute and args.rehearse is None:
            return 0
        result = run_take(args.case, args.arm, args.rehearse)
        print(json.dumps(result, indent=2), flush=True)
        complete = (result['grounded_pass'] and result['outcome'] == 'completed' and not result['source_changed']
                    and not STOP_REASONS.intersection(result['end_reasons']))
        return 0 if complete else 1
    except (ValueError, OSError, runner.RunError) as exc:
        print(f'record-scenario: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
