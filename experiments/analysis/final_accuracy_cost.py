"""Plot saved historical passes and the A4 pilot separately; never run a model.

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


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter, MaxNLocator, FormatStrFormatter
    data = [dict(title=title, arms=[dict(label=label, **summarize(arm)) for label, arm in arms])
            for title, arms in PANELS]
    out = ROOT / 'experiments/evidence'
    (out/'final-accuracy-cost.json').write_text(json.dumps(data, indent=2)+'\n')
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), constrained_layout=True)
    for ax, panel in zip(axes.flat, data):
        for index, row in enumerate(panel['arms']):
            score = row['pass_all_3']; half=score['high']-score['mean']
            ax.errorbar(row['cost_usd_mean'], score['mean'], yerr=half, fmt='o',
                        capsize=5, color=['#2463a1', '#bf5725'][index], label=row['label'])
        ax.set_title(panel['title'], fontsize=11)
        ax.set_xlabel('Recorded USD / run (arm-specific historical prices)')
        ax.set_ylabel('Grounded pass^3 · 95% across-task interval')
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.set_ylim(-.4, 1.4); ax.grid(alpha=.2); ax.legend()
        ax.xaxis.set_major_locator(MaxNLocator(4))
        ax.xaxis.set_major_formatter(FormatStrFormatter('%.6f'))
    fig.suptitle('Saved evidence; task sets differ across panels\nNo final-build improvement or causal comparison across panels', fontsize=13)
    fig.savefig(out/'final-accuracy-cost.png', dpi=160)
    svg = out/'final-accuracy-cost.svg'
    fig.savefig(svg, metadata={'Date': None})
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines())+'\n')
    plt.close(fig)


if __name__ == '__main__':
    main()
