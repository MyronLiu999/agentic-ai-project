"""Run the fixed grounded-only A4 pilot through the shared $5 budget ledger."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import subprocess

import yaml

from eval.__main__ import _binding, _select, report_arm
from eval.judge_live import Budget
from eval.live_backend import BudgetedBackend, admitted_pilot
from eval.manifest import load_manifest
from harness import ROOT, records, runner, runtime
from harness.paths import STATE_ENV, state_dir
from harness.settings import load_settings

BACKEND = 'eval.live_backend:BudgetedBackend'
CAP_REASONS = {'agent_budget', 'step_limit', 'wall_clock', 'replan_bound', 'token_budget'}


def committed_protocol(root, commit):
    for name in ('pilot.yaml', 'acceptance.yaml'):
        path = 'eval/thresholds/' + name
        saved = subprocess.run(['git', '-C', str(root), 'show', f'{commit}:{path}'],
                               capture_output=True, check=False, timeout=30)
        if saved.returncode or saved.stdout != (root/path).read_bytes():
            raise ValueError('commit the unchanged pilot protocol and acceptance placeholders before measurement')


def run_pilot(arm, root=ROOT):
    root = Path(root)
    source = records.source(root)
    if not source.get('commit') or source.get('dirty') is not False:
        raise ValueError('commit the pilot code and protocol before live measurement')
    committed_protocol(root, source['commit'])
    protocol = yaml.safe_load((root/'eval/thresholds/pilot.yaml').read_text())
    manifest = load_manifest(root/'eval/golden/v1/manifest.yaml', root)
    entries = _select(manifest['tasks'], protocol['task_ids'])
    if (protocol.get('status') != 'prepared_for_live_pilot'
            or protocol.get('authorization') != 'shared_five_dollar_total'
            or protocol.get('score_basis') != 'grounded_checks_only'
            or protocol.get('sweeps') != 3 or protocol.get('k') != 3 or len(entries) != 5
            or not any(e['stratum']=='should-not-act' for e in entries)
            or not any(e['provenance']=='launch' for e in entries)
            or protocol.get('manifest_sha256') != manifest['sha256']):
        raise ValueError('pilot requires its fixed five tasks, manifest, three sweeps and k=3')
    for file in ('settings.yaml', 'switches.yaml', 'pricing.yaml'):
        if hashlib.sha256((root/file).read_bytes()).hexdigest() != protocol.get('configuration_sha256', {}).get(file):
            raise ValueError('pilot configuration changed since its protocol was fixed')
    budget = Budget()
    backend = BudgetedBackend(load_settings(root/'settings.yaml'), budget=budget)  # no provider call
    reservation = backend.charge(backend.context, backend.settings.max_tokens) / 1_000_000
    if budget.summary()['pending_usd']:
        raise ValueError('reconcile pending shared charges before starting the pilot')
    folder = records.arm_dir(arm, free=False)
    if folder.exists():
        raise ValueError('pilot arm already exists; preserve it and review before any retry')
    task_list, switches, _ = runner.prepare([e['file'] for e in entries], arm, [], BACKEND, root)
    folder.mkdir(parents=True)
    (folder/'evaluation.json').write_text(json.dumps(_binding(manifest, entries, 3, synthetic=False), indent=2)+'\n')
    runtime.configure(backend=BACKEND, overrides=[], root=root)
    previous = os.environ.get(STATE_ENV)
    os.environ[STATE_ENV] = str(state_dir()/'evaluation'/arm)
    admission = admitted_pilot(budget, arm, root/'pricing.yaml', protocol['configuration_sha256']['pricing.yaml'])
    try:
        with admission:
            _run_sweeps(task_list, arm, root, source, budget, reservation, switches, folder)
    finally:
        if previous is None:
            os.environ.pop(STATE_ENV, None)
        else:
            os.environ[STATE_ENV] = previous
    return {'report': report_arm(folder, manifest, 3), 'budget': budget.summary()}


def _run_sweeps(task_list, arm, root, source, budget, reservation, switches, folder):
    for sweep in range(1, 4):
        for task in task_list:
            if records.source(root) != source:
                raise ValueError('source changed during the pilot; preserve partial results')
            committed_protocol(root, source['commit'])
            if budget.summary()['remaining_usd'] < reservation:
                raise ValueError('shared budget cannot reserve another pilot call; preserve partial results')
            row = runner.run_one(task, sweep, arm, backend=BACKEND, switch_settings=switches,
                                 overrides=[], root=root, folder=folder)
            print(f"{row['run_id']}: {row['outcome']}, grounded_pass={row['passed']}", file=sys.stderr, flush=True)
            if (budget.summary()['pending_usd'] or CAP_REASONS.intersection(row.get('end_reasons', []))
                    or row['outcome'] != 'completed'):
                raise ValueError('pilot stopped on an unfinished/capped run or uncertain charge; no automatic retry')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arm', default='a4-pilot-20261208')
    args = parser.parse_args(argv)
    try:
        print(json.dumps(run_pilot(args.arm), indent=2))
        return 0
    except (ValueError, OSError, KeyError, runner.RunError) as exc:
        print(f'pilot-live: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
