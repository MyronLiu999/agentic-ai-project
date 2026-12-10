"""Plan Pass 4/5 offline; --execute runs their fixed arms through the shared $5 ledger."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys

import yaml

from eval.__main__ import _binding
from eval.judge_live import Budget
from eval.live_backend import BudgetedBackend, admitted_pilot
from eval.manifest import load_manifest
from eval.pilot_live import BACKEND, CAP_REASONS
from harness import ROOT, records, runner, runtime, switches, tasks
from harness.paths import STATE_ENV
from harness.settings import load_settings

SIZING = 'eval/thresholds/sizing-36.json'
STOP_REASONS = CAP_REASONS | {'spend_capped', 'killed'}


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_plan(name, root=ROOT):
    """Read the existing protocol; do not create results, state or a budget."""
    root = Path(root)
    if name not in ('pass4', 'pass5'):
        raise ValueError('choose pass4 or pass5')
    sizing = json.loads((root / SIZING).read_text())
    protocol = sizing['planned_passes'][name]
    manifest = load_manifest(root / protocol['manifest_path'], root)
    threshold = yaml.safe_load((root / protocol['thresholds']).read_text())
    if load_settings(root / 'settings.yaml').model != 'gpt-4o-mini':
        raise ValueError('the published Pass 4/5 protocol requires gpt-4o-mini')
    count, sweeps = len(manifest['tasks']), protocol['sweeps_per_arm']
    if (protocol['manifest_sha256'] != manifest['sha256'] or protocol['tasks'] != count
            or protocol['k'] != 3 or sweeps != 11 or protocol['runs_per_arm'] != count * sweeps
            or protocol['runs_both_arms'] != count * sweeps * 2
            or threshold['k'] != protocol['k'] or threshold['manifest_sha256'] != manifest['sha256']
            or threshold['task_sha256'] != manifest['task_sha256']):
        raise ValueError('protocol, thresholds and current dataset bindings disagree')
    if set(protocol['arms']) != {'off', 'on'} or len(protocol['switch_values']) != 2:
        raise ValueError('protocol requires exactly two switch arms')
    available = switches.load(root / 'switches.yaml')
    arms = {}
    for side, value in zip(('off', 'on'), protocol['switch_values']):
        path = Path(protocol['arms'][side])
        if len(path.parts) != 2 or path.parts[0] != 'results' or not records.ARM_NAME.fullmatch(path.name):
            raise ValueError('protocol arm must be directly inside results/')
        overrides = [f'{protocol["varied_switch"]}={value}']
        arms[side] = {'name': path.name, 'overrides': overrides,
                      'switches': switches.apply(available, overrides)}
    if (arms['off']['name'] == arms['on']['name'] or
            {key for key in arms['off']['switches']
             if arms['off']['switches'][key] != arms['on']['switches'][key]} != {protocol['varied_switch']}):
        raise ValueError('arms must differ in exactly the declared switch')
    inputs = [SIZING, 'experiments/LEDGER.md', protocol['thresholds'], protocol['manifest_path'],
              'settings.yaml', 'switches.yaml', 'pricing.yaml', *manifest['task_sha256']]
    return {'pass': name, 'protocol': protocol, 'arms': arms,
            'budget_floor_usd': sizing['budget_snapshot']['accounted_usd'],
            'tasks': [{'id': e['id'], 'file': e['file']} for e in manifest['tasks']],
            'binding': _binding(manifest, manifest['tasks'], protocol['k'], synthetic=False),
            'settings': load_settings(root / 'settings.yaml').digest(),
            'inputs_sha256': {file: _sha(root / file) for file in inputs}}


def committed_inputs(root, commit, inputs):
    """Bind raw inputs, including paths ignored by the dirty-code check.

    Publication remains external evidence, as in eval.gate; a clean implementation
    commit need not be pushed merely to run already-published predictions.
    """
    for file, digest in inputs.items():
        saved = subprocess.run(['git', '-C', str(root), 'show', f'{commit}:{file}'],
                               capture_output=True, check=False, timeout=30)
        if saved.returncode or hashlib.sha256(saved.stdout).hexdigest() != digest:
            raise ValueError('commit the unchanged protocol and all measurement inputs first')


def _schedule(plan):
    return [(side, sweep, task) for sweep in range(1, plan['protocol']['sweeps_per_arm'] + 1)
            for side in plan['arms'] for task in plan['tasks']]


def _budget_state(budget, previous=None, minimum=0):
    """Remember settled history, so an older backup cannot restore spending headroom."""
    with closing(sqlite3.connect(budget.path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT id,amount,pending,request_key FROM calls ORDER BY id').fetchall()
    digest = lambda items: hashlib.sha256(json.dumps(items, separators=(',', ':')).encode()).hexdigest()
    accounted = sum(row[1] for row in rows) / 1_000_000
    if any(row[2] for row in rows) or accounted < minimum:
        raise ValueError('pending charge or budget history older than the documented spending; reconcile first')
    if previous and digest([row for row in rows if row[0] <= previous['last_id']]) != previous['sha256']:
        raise ValueError('shared budget history changed or rolled back; restore the settled charges')
    return {'last_id': rows[-1][0] if rows else 0, 'sha256': digest(rows), 'accounted_usd': accounted}


def _save(path, value):
    temporary = path.with_suffix('.tmp')
    with temporary.open('w', encoding='utf-8') as file:
        file.write(json.dumps(value, indent=2, allow_nan=False) + '\n')
        file.flush()
        os.fsync(file.fileno())
    temporary.replace(path)


@contextmanager
def _exclusive(root):
    # A hard-killed process leaves this directory for human review. Never steal it.
    lock = root / '.a5-budget/pass-runner.lock'
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError('another runner or a stale pass-runner.lock needs review') from None
    try:
        yield
    finally:
        lock.rmdir()


def _check_inputs(root, receipt):
    if records.source(root) != receipt['source'] or any(
            _sha(root / file) != digest for file, digest in receipt['plan']['inputs_sha256'].items()):
        raise ValueError('source or frozen inputs changed; preserve partial results')


def _check_record(root, receipt, position, run_id):
    plan = receipt['plan']
    side, sweep, task = _schedule(plan)[position]
    arm = plan['arms'][side]
    if not isinstance(run_id, str) or not records.ARM_NAME.fullmatch(run_id):
        raise ValueError('invalid saved run identity')
    folder = root / 'results' / arm['name']
    path, trace = folder / f'{run_id}.json', folder / f'{run_id}.trace.jsonl'
    row = json.loads(path.read_text())
    reviewed = receipt.get('retained_failures', {}).get(run_id)
    if reviewed and (reviewed.get('record_sha256') != _sha(path) or not reviewed.get('reason')
                     or not STOP_REASONS.intersection(row.get('end_reasons', []))):
        raise ValueError('a reviewed interruption must retain its exact record, stop reason and review reason')
    expected = dict(run_id=run_id, arm=arm['name'], task=task['id'], task_file=task['file'], sweep=sweep,
                    backend=BACKEND, free=False, settings=plan['settings'], switches=arm['switches'],
                    overrides=arm['overrides'], **receipt['source'])
    if (any(row.get(key) != value for key, value in expected.items())
            or row.get('outcome') != 'completed' or not row.get('finished')
            or (STOP_REASONS.intersection(row.get('end_reasons', [])) and not reviewed) or row.get('unpriced_calls') != 0
            or type(row.get('passed')) is not bool or row.get('check', {}).get('passed') is not row['passed']
            or (row.get('model') not in BudgetedBackend.models[plan.get('requested_model', 'gpt-4o-mini')]
                and not (row.get('model') is None and row.get('model_calls') == 0))):
        raise ValueError('unfinished/capped run or mismatched record; preserve it for review, never retry automatically')
    lines = [json.loads(line) for line in trace.read_text().splitlines() if line.strip()]
    if (not lines or lines[0].get('type') != 'run_start' or lines[-1].get('type') != 'run_end'
            or any(line.get('run_id') != run_id for line in lines)
            or lines[-1].get('outcome') != row['outcome'] or lines[-1].get('passed') is not row['passed']):
        raise ValueError('run trace is incomplete or inconsistent; preserve it for review')
    spans = folder / f'{run_id}.spans.jsonl'
    state = Path('state/evaluation') / arm['name'] / f'attempt-{position + 1:04d}'
    if not (root / state).is_dir():
        raise ValueError('saved sandbox evidence is missing; restore it before continuing')
    return {'run_id': run_id, 'record_sha256': _sha(path), 'trace_sha256': _sha(trace),
            'spans_sha256': _sha(spans) if spans.exists() else None, 'state_path': str(state)}


def _verify_progress(root, receipt):
    plan, completed = receipt['plan'], receipt['completed']
    if receipt.get('version') != 1 or receipt.get('active') is not None:
        raise ValueError('unresolved attempt in runner receipt; inspect records and charges before continuing')
    schedule = _schedule(plan)
    if not isinstance(completed, list) or len(completed) > len(schedule):
        raise ValueError('invalid completed prefix')
    expected = {side: {'evaluation.json'} for side in plan['arms']}
    for position, saved in enumerate(completed):
        if _check_record(root, receipt, position, saved['run_id']) != saved:
            raise ValueError('saved record or trace changed; preserve evidence for review')
        side = schedule[position][0]
        expected[side].update({f'{saved["run_id"]}.json', f'{saved["run_id"]}.trace.jsonl'})
        if saved['spans_sha256'] is not None:
            expected[side].add(f'{saved["run_id"]}.spans.jsonl')
    for side, arm in plan['arms'].items():
        folder = root / 'results' / arm['name']
        if ({path.name for path in folder.iterdir()} != expected[side]
                or json.loads((folder / 'evaluation.json').read_text()) != plan['binding']):
            raise ValueError('unexpected/missing records, orphan trace or changed dataset binding; review before continuing')


def _pass4_complete(root, budget):
    path = root / 'results/pass4-runner.json'
    if not path.exists():
        raise ValueError('Pass 4 must finish both arms before Pass 5 starts')
    receipt = json.loads(path.read_text())
    current = load_plan('pass4', root)
    if (receipt['plan']['pass'] != 'pass4' or receipt['plan']['protocol'] != current['protocol']
            or receipt['plan']['binding'] != current['binding']):
        raise ValueError('Pass 4 completion does not match the existing protocol')
    _verify_progress(root, receipt)
    _budget_state(budget, receipt['budget_checkpoint'])
    if len(receipt['completed']) != current['protocol']['runs_both_arms']:
        raise ValueError('Pass 4 must finish both arms before Pass 5 starts')


def run_pass(name, root=ROOT, *, retain_failed_run=None, review_reason=None):
    return run_plan(load_plan(name, root), root, retain_failed_run=retain_failed_run, review_reason=review_reason)


def run_plan(plan, root=ROOT, *, retain_failed_run=None, review_reason=None):
    root = Path(root)
    name = plan['pass']
    source = records.source(root)
    if not source.get('commit') or source.get('dirty') is not False:
        raise ValueError('live measurement requires a clean committed build')
    committed_inputs(root, source['commit'], plan['inputs_sha256'])
    budget = Budget()  # Always the original ledger, never a new allowance.
    checkpoint = _budget_state(budget, minimum=plan['budget_floor_usd'])
    with _exclusive(root):
        if name == 'pass5':
            _pass4_complete(root, budget)
        path = root / 'results' / f'{name}-runner.json'
        if path.with_suffix('.tmp').exists():
            raise ValueError('interrupted receipt write needs review')
        if path.exists():
            receipt = json.loads(path.read_text())
            if receipt.get('plan') != plan or receipt.get('source') != source:
                raise ValueError('saved pass has different inputs or source; preserve it')
            _budget_state(budget, receipt['budget_checkpoint'], plan['budget_floor_usd'])
            if retain_failed_run:
                if not receipt.get('active') or not isinstance(review_reason, str) or not review_reason.strip():
                    raise ValueError('retaining an interrupted failure needs an active attempt and an explicit review reason')
                position = len(receipt['completed'])
                side, sweep, entry = _schedule(plan)[position]
                arm = plan['arms'][side]['name']
                if receipt['active'] != {'arm': arm, 'sweep': sweep, 'task': entry['id']}:
                    raise ValueError('active attempt does not match the next scheduled run')
                if not records.ARM_NAME.fullmatch(retain_failed_run):
                    raise ValueError('invalid reviewed run ID')
                record = root / 'results' / arm / f'{retain_failed_run}.json'
                receipt.setdefault('retained_failures', {})[retain_failed_run] = {
                    'reason': review_reason, 'record_sha256': _sha(record),
                    'cost_and_usage_complete': False}
                saved = _check_record(root, receipt, position, retain_failed_run)
                receipt['completed'].append(saved)
                receipt['active'] = None
                receipt['budget_checkpoint'] = _budget_state(budget, receipt['budget_checkpoint'])
                _verify_progress(root, receipt)
                _save(path, receipt)
            _verify_progress(root, receipt)
        else:
            if retain_failed_run:
                raise ValueError('there is no interrupted measurement to review')
            if any((root / 'results' / arm['name']).exists() for arm in plan['arms'].values()):
                raise ValueError('unbound/existing arms need review; never attach bindings retrospectively')
            receipt = {'version': 1, 'plan': plan, 'source': source, 'completed': [], 'active': None,
                       'budget_checkpoint': checkpoint}
            for arm in plan['arms'].values():
                folder = root / 'results' / arm['name']
                folder.mkdir(parents=True)
                _save(folder / 'evaluation.json', plan['binding'])
            _save(path, receipt)
        _continue(root, path, receipt, budget)
    return {'pass': name, 'completed_runs': len(receipt['completed']),
            'planned_runs': len(_schedule(plan)), 'score_basis': 'grounded_checks_only',
            'budget': budget.summary()}


def load_measurement_plan(protocol_path, arm, root=ROOT):
    """Reuse the same collector for a preregistered model arm or final sweep."""
    root = Path(root).resolve()
    path = Path(protocol_path).resolve()
    if not path.is_relative_to(root / 'eval/thresholds'):
        raise ValueError('measurement protocol must be under eval/thresholds')
    spec = yaml.safe_load(path.read_text())
    selected = spec['arms'][arm]
    manifest = load_manifest(root / spec['manifest_path'], root)
    threshold = yaml.safe_load((root / spec['thresholds']).read_text())
    settings = load_settings(root / 'settings.yaml')
    if (spec.get('version') != 1 or spec.get('k') != 3
            or type(spec.get('sweeps_per_arm')) is not int or spec['sweeps_per_arm'] < 3
            or spec['manifest_sha256'] != manifest['sha256'] or spec['task_sha256'] != manifest['task_sha256']
            or threshold['manifest_sha256'] != manifest['sha256'] or threshold['task_sha256'] != manifest['task_sha256']
            or threshold['k'] != spec['k'] or settings.model != selected['model']
            or settings.model not in BudgetedBackend.models
            or not records.ARM_NAME.fullmatch(selected['name']) or selected['name'] in ('pass4', 'pass5')):
        raise ValueError('measurement model, counts, thresholds or dataset differ from the protocol')
    overrides = selected.get('overrides', [])
    configured = switches.apply(switches.load(root / 'switches.yaml'), overrides)
    inputs = [str(path.relative_to(root)), spec['prediction'], spec['thresholds'], spec['manifest_path'],
              'settings.yaml', 'switches.yaml', 'pricing.yaml', *manifest['task_sha256']]
    if any(not (root / f).resolve().is_relative_to(root) for f in inputs):
        raise ValueError('measurement inputs must stay in this repository')
    return {'pass': selected['name'], 'protocol': spec,
            'arms': {arm: {'name': selected['name'], 'overrides': overrides, 'switches': configured}},
            'requested_model': settings.model, 'budget_floor_usd': spec['minimum_accounted_usd'],
            'tasks': [{'id': e['id'], 'file': e['file']} for e in manifest['tasks']],
            'binding': _binding(manifest, manifest['tasks'], spec['k'], synthetic=False),
            'settings': settings.digest(), 'inputs_sha256': {f: _sha(root / f) for f in inputs}}


def _continue(root, path, receipt, budget):
    plan = receipt['plan']
    previous = os.environ.get(STATE_ENV)
    try:
        for position, (side, sweep, entry) in enumerate(_schedule(plan)):
            if position < len(receipt['completed']):
                continue
            _check_inputs(root, receipt)
            arm = plan['arms'][side]
            _budget_state(budget, receipt['budget_checkpoint'], plan['budget_floor_usd'])
            with admitted_pilot(budget, arm['name'], root / 'pricing.yaml', plan['inputs_sha256']['pricing.yaml']):
                backend = BudgetedBackend(load_settings(root / 'settings.yaml'))  # No transport yet.
                summary = budget.summary()
                reserve = backend.charge(backend.context, backend.settings.max_tokens) / 1_000_000
                if summary['pending_usd'] or summary['remaining_usd'] < reserve:
                    raise ValueError('shared budget cannot reserve the next call; preserve partial results')
                task = tasks.load(root / entry['file'], root)
                runtime.configure(backend=BACKEND, overrides=arm['overrides'], root=root)
                state = root / 'state/evaluation' / arm['name'] / f'attempt-{position + 1:04d}'
                if state.exists():
                    raise ValueError('attempt sandbox already exists; preserve its evidence for review')
                state.mkdir(parents=True)
                os.environ[STATE_ENV] = str(state)
                receipt['active'] = {'arm': arm['name'], 'sweep': sweep, 'task': entry['id']}
                _save(path, receipt)  # Crash after here must never silently repeat a paid attempt.
                row = runner.run_one(task, sweep, arm['name'], backend=BACKEND, switch_settings=arm['switches'],
                                     overrides=arm['overrides'], root=root, folder=root / 'results' / arm['name'])
                if budget.summary()['pending_usd']:
                    raise ValueError('uncertain shared charge; preserve the unresolved attempt')
                _check_inputs(root, receipt)
                saved = _check_record(root, receipt, position, row['run_id'])
                receipt['budget_checkpoint'] = _budget_state(budget, receipt['budget_checkpoint'])
                receipt['completed'].append(saved)
                receipt['active'] = None
                _save(path, receipt)
                print(f"{row['run_id']}: {row['outcome']}, grounded_pass={row['passed']}", file=sys.stderr, flush=True)
    finally:
        if previous is None:
            os.environ.pop(STATE_ENV, None)
        else:
            os.environ[STATE_ENV] = previous


def main(argv=None, *, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--pass', dest='name', choices=('pass4', 'pass5'))
    target.add_argument('--protocol', type=Path, help='committed protocol for a model arm or final sweeps')
    parser.add_argument('--arm', help='named arm inside --protocol')
    parser.add_argument('--execute', action='store_true', help='make paid calls; omission only displays the offline plan')
    parser.add_argument('--retain-failed-run', help='after review and charge reconciliation, retain this interrupted attempt and its grounded result without retrying it')
    parser.add_argument('--review-reason', help='document the failed attempt and any unknown cost/usage')
    args = parser.parse_args(argv)
    try:
        if (args.retain_failed_run or args.review_reason) and not args.execute:
            raise ValueError('failure review requires --execute')
        if args.protocol and not args.arm:
            raise ValueError('--protocol needs --arm')
        plan = load_measurement_plan(args.protocol, args.arm, root) if args.protocol else load_plan(args.name, root)
        result = run_plan(plan, root, retain_failed_run=args.retain_failed_run,
                          review_reason=args.review_reason) if args.execute else plan
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError, runner.RunError) as exc:
        print(f'pass-live: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
