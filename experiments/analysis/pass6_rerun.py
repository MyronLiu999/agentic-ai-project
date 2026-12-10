"""Recompute Pass 6's trace-level measures from results/; never runs a model.

Pass 6 re-ran Pass 3 (tools.computed_figures off/on) on the 36-task set. The pass rates, intervals,
strata, cost and latency are in experiments/evidence/pass6-final/{off,on}.json. This script recomputes
the three measures read from the run records and traces, which those files do not hold:

- runs held on a figures field: a critique event with verdict "held" whose reason names one of the
  five computed figures (the fix measure Pass 3 and Pass 6 predicted on);
- critique revise rounds: critique events with verdict "revise";
- mean tokens per run, from each run record's tokens.total (a recorded subtotal where usage was
  incomplete).

From the repo root:
    python -m experiments.analysis.pass6_rerun
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARMS = ('pass6-current-computed-off', 'pass6-current-computed-on')
FIGURES = ('total_revenue', 'total_units', 'previous_period', 'previous_total_revenue', 'revenue_change')


def critique_events(trace: Path):
    for line in trace.read_text().splitlines():
        if '"type": "critique"' in line:
            yield json.loads(line)


def measure(arm: str) -> dict:
    folder = ROOT / 'results' / arm
    traces = sorted(folder.glob('*.trace.jsonl'))
    held = figures_held = revise = 0
    for trace in traces:
        events = list(critique_events(trace))
        revise += sum(e.get('verdict') == 'revise' for e in events)
        holds = [e for e in events if e.get('verdict') == 'held']
        held += bool(holds)
        figures_held += any(name in (e.get('reason') or '') for e in holds for name in FIGURES)
    tokens = []
    for path in sorted(folder.glob('*.json')):
        if path.name.endswith(('.spans.json', 'evaluation.json', 'runner.json')):
            continue
        record = json.loads(path.read_text())
        total = (record.get('tokens') or {}).get('total') if isinstance(record, dict) else None
        if total is not None:
            tokens.append(total)
    return {'arm': arm, 'runs': len(traces), 'runs_held': held, 'runs_held_on_a_figures_field': figures_held,
            'critique_revise_rounds': revise, 'runs_with_tokens': len(tokens),
            'mean_tokens_per_run': round(sum(tokens) / len(tokens), 1) if tokens else None}


def main():
    rows = [measure(arm) for arm in ARMS]
    off, on = rows
    rows.append({'on_minus_off': {
        'runs_held_on_a_figures_field': on['runs_held_on_a_figures_field'] - off['runs_held_on_a_figures_field'],
        'critique_revise_rounds': on['critique_revise_rounds'] - off['critique_revise_rounds'],
        'mean_tokens_ratio': round(on['mean_tokens_per_run'] / off['mean_tokens_per_run'], 4)}})
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
