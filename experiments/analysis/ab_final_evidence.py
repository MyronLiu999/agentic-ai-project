"""Recompute Ab's submission facts from saved evidence only; no model calls."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import mean

from experiments.analysis.failures import collect

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'experiments/evidence/ab-final-preparation'


def main():
    OUT.mkdir(exist_ok=True)
    summary_path = ROOT / 'experiments/evidence/release-stop-20261210/summary.json'
    summary = json.loads(summary_path.read_text())
    result = {'version': 1, 'paid_calls': 0, 'original_plan_sweeps_per_arm': 175,
              'summary_sha256': hashlib.sha256(summary_path.read_bytes()).hexdigest(), 'arms': {}}
    for side, saved in summary['arms'].items():
        folder = ROOT / 'results' / saved['arm']
        rows = [json.loads(p.read_text()) for p in sorted(folder.glob('*.json')) if p.name != 'evaluation.json']
        assert len(rows) == saved['completed_runs']
        incomplete = set(saved['usage_incomplete_completed_runs'])
        sweeps = []
        for n in range(1, saved['full_sweeps'] + 1):
            group = [r for r in rows if r['sweep'] == n]
            assert len(group) == 36
            sweeps.append({'sweep': n, 'observed_cost_usd': sum(r['cost_usd'] for r in group),
                           'full_cost_known': not any(r['run_id'] in incomplete for r in group)})
        failures = collect(folder, repo_root=ROOT)
        assert len(failures['failures']) == saved['grounded_fail'] and not failures['issues']
        for row in failures['failures']:
            for key in ('record', 'trace'):
                row[key] = str(Path(row[key]).relative_to(ROOT))
        (OUT / f'{side}-first-observed-signals.json').write_text(json.dumps(failures, indent=2) + '\n')
        result['arms'][side] = {'completed_runs': len(rows), 'full_sweeps': len(sweeps),
            'completed_cost_subtotal_usd': sum(r['cost_usd'] for r in rows),
            'complete_sweep_observed_cost_usd': {'mean': mean(s['observed_cost_usd'] for s in sweeps),
                'min': min(s['observed_cost_usd'] for s in sweeps), 'max': max(s['observed_cost_usd'] for s in sweeps),
                'sweeps_with_unknown_full_cost': sum(not s['full_cost_known'] for s in sweeps)},
            'sweeps': sweeps, 'first_observed_signal_counts': dict(Counter(
                r['first_failure']['kind'] for r in failures['failures'])),
            'failure_records_with_trace_issues': sum(bool(r['evidence_issues']) for r in failures['failures'])}
    result['interpretation'] = ('First observed signals are trace locators, not proven causal first mistakes or last-good steps. '
        'Use the pilot and historical failure audits for those reviewed boundaries. Costs are recorded subtotals; '
        'incomplete usage, unjudged scores, interrupted attempts and the stopped design remain explicit.')
    (OUT / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: {n: v for n, v in arm.items() if n != 'sweeps'} for k, arm in result['arms'].items()}, indent=2))


if __name__ == '__main__':
    main()
