"""Plot saved passes, pilot and stopped comparison separately; never run a model.

Requires matplotlib in the invoking Python environment. From the repo root:
    python -m experiments.analysis.final_accuracy_cost
"""
import json
from collections import defaultdict
from pathlib import Path

from eval.metrics import interval, pass_rates

ROOT = Path(__file__).resolve().parents[2]
PANELS = [
    ('Historical pass 1 · 6 tasks', [('off', 'pass1-examples-off'), ('on', 'pass1-examples-on')]),
    ('Historical pass 2 · 12 tasks', [('off', 'pass2-send-after-draft-off'), ('on', 'pass2-send-after-draft-on')]),
    ('Historical pass 3 · 12 tasks', [('off', 'pass3-computed-figures-off'), ('on', 'pass3-computed-figures-on')]),
    ('A4 pilot · 5 tasks (no comparison)', [('current', 'a4-pilot-20261208')]),
]


def summarize(arm):
    folder = ROOT / 'results' / arm
    rows = [json.loads(p.read_text()) for p in sorted(folder.glob('*.json')) if p.name != 'evaluation.json']
    by_task = defaultdict(list)
    for row in rows:
        if row['free'] or row['dirty'] or row['outcome'] != 'completed':
            raise ValueError('plot requires completed clean paid records')
        by_task[row['task']].append(row)
    scores = []
    for group in by_task.values():
        if sorted(r['sweep'] for r in group) != [1, 2, 3]:
            raise ValueError('expected exactly three saved sweeps per task')
        scores.append(pass_rates(3, sum(r['passed'] for r in group), 3)['pass_all_k'])
    return {'arm': arm, 'runs': len(rows), 'tasks': len(by_task),
            'grounded_passes': sum(r['passed'] for r in rows), 'pass_all_3': interval(scores),
            'cost_usd_total': sum(r['cost_usd'] for r in rows),
            'cost_usd_mean': sum(r['cost_usd'] for r in rows) / len(rows),
            'tokens': sum(r['tokens']['total'] for r in rows),
            'commits': sorted({r['commit'] for r in rows})}


def summarize_report(path, score_basis):
    """Keep frozen report scores and cost incompleteness explicit in each panel."""
    r = json.loads(Path(path).read_text())
    if r.get('synthetic') is not False or r.get('manifest_bound') is not True:
        raise ValueError('plot requires bound, measured evidence')
    if r.get('score_basis') != score_basis:
        raise ValueError('report score basis differs from panel')
    cost = r['cost_usd']
    complete = cost['total'] is not None
    observed = cost['total'] if complete else cost['observed_total']
    return {'arm': r['arm'], 'runs': r['runs'], 'sweeps': r['sweeps'],
            'tasks': r['overall']['tasks'], 'score_basis': score_basis,
            'passes': sum(t['passes'] for t in r['tasks'].values()),
            'pass_all_3': r['overall']['pass_all_k'],
            'cost_usd_total': cost['total'], 'cost_usd_mean': cost['mean'],
            'plot_cost_usd_per_run': observed / r['runs'],
            'cost_basis': 'complete_recorded' if complete else 'observed_subtotal',
            'pending_judgments': r['pending_judgments'],
            'commits': [r['configuration']['commit']],
            'source_report': str(Path(path).relative_to(ROOT)) if Path(path).is_relative_to(ROOT) else str(path)}


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter, MaxNLocator, FormatStrFormatter
    data = [dict(title=title, score_basis='grounded_checks_only',
                 arms=[dict(label=label, **summarize(arm)) for label, arm in arms])
            for title, arms in PANELS]
    for number, tasks in ((4, 35), (5, 36)):
        data.append(dict(title=f'Pass {number} · {tasks} tasks · 11 sweeps', score_basis='grounded_and_judged',
                         arms=[dict(label=side, **summarize_report(
                             ROOT / f'experiments/evidence/pass{number}-final/{side}.json', 'grounded_and_judged'))
                               for side in ('off', 'on')]))
    data.append(dict(title='Stopped model comparison · 36 tasks\n22 current / 63 candidate complete sweeps',
                     score_basis='grounded_checks_only', arms=[dict(label=side, **summarize_report(
                         ROOT / f'experiments/evidence/release-stop-20261210/{side}-grounded-full-sweeps.json',
                         'grounded_checks_only')) for side in ('current', 'candidate')]))
    # Pass 6 re-ran Pass 3 at the sized counts; its 286 semantic decisions per arm are not judged yet.
    data.append(dict(title='Pass 6 (Pass 3 re-run) · 36 tasks · 11 sweeps', score_basis='grounded_checks_only',
                     arms=[dict(label=side, **summarize_report(
                         ROOT / f'experiments/evidence/pass6-final/{side}.json', 'grounded_checks_only'))
                           for side in ('off', 'on')]))
    out = ROOT / 'experiments/evidence'
    (out/'final-accuracy-cost.json').write_text(json.dumps(data, indent=2)+'\n')
    fig, axes = plt.subplots(5, 2, figsize=(12, 18.5), constrained_layout=True)
    for ax, panel in zip(axes.flat, data):
        incomplete = any(row.get('cost_basis') == 'observed_subtotal' for row in panel['arms'])
        for index, row in enumerate(panel['arms']):
            score = row['pass_all_3']; half=score['high']-score['mean']
            x = row.get('plot_cost_usd_per_run', row['cost_usd_mean'])
            ax.errorbar(x, score['mean'], yerr=half, fmt='o',
                        capsize=5, color=['#2463a1', '#bf5725'][index], label=row['label'])
        ax.set_title(panel['title'], fontsize=10)
        ax.set_xlabel('Observed subtotal / run (USD; full cost unknown)' if incomplete else 'Recorded USD / run (historical prices)', fontsize=9)
        basis = 'Combined' if panel['score_basis'] == 'grounded_and_judged' else 'Grounded only'
        ax.set_ylabel(basis + ' pass^3 · 95% task interval', fontsize=9)
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.set_ylim(-.4, 1.4); ax.grid(alpha=.2); ax.legend()
        ax.xaxis.set_major_locator(MaxNLocator(4))
        ax.xaxis.set_major_formatter(FormatStrFormatter('%.6f'))
    for ax in list(axes.flat)[len(data):]:
        ax.axis('off')
    axes.flat[-1].text(0, .8, 'Task sets and score bases differ between panels.\n'
                     'Passes 4/5 retain their original frozen judge.\n'
                     'The stopped comparison and Pass 6 have no semantic judgments.\n'
                     'Incomplete cost is an observed subtotal, not a full mean.\n'
                     'No final-build acceptance or model upgrade is established.',
                     va='top', fontsize=11, linespacing=1.8)
    fig.suptitle('Saved evidence, with separate task sets and score bases\nNo causal comparison across panels', fontsize=14)
    fig.savefig(out/'final-accuracy-cost.png', dpi=160)
    svg = out/'final-accuracy-cost.svg'
    fig.savefig(svg, metadata={'Date': None})
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines())+'\n')
    plt.close(fig)


if __name__ == '__main__':
    main()
