"""Explicit live A5 calibration, sharing one durable $5 authorization ledger."""
import argparse
from contextlib import closing
from decimal import Decimal, InvalidOperation, ROUND_CEILING
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import sys
import time

import yaml

from eval.judge import _digest, judge_version, validate, validate_labels, validate_independence
from eval.judge_runner import CalibrationFailure, load_json, run_judge, save_bundle
from eval.manifest import load_manifest
from harness import ROOT
from harness.client import ModelResponse, Usage
from harness.pricing import PriceSheet

MODEL = 'gpt-6-luna'
CONTEXT = 1_050_000
SETTINGS = {'temperature': 0, 'max_completion_tokens': 512,
            'reasoning_effort': 'none', 'service_tier': 'default'}
LIMIT_MICRO_USD = 5_000_000
# Keep this outside disposable app/test state. Never reset it to obtain more budget.
LEDGER = ROOT / '.a5-budget/ledger.sqlite3'


class Budget:
    """Integer microdollars; pending requests keep their full worst-case charge."""
    def __init__(self, path=None):
        # A renewed authorization changes the ceiling, never the accumulated history.
        try:
            limit = Decimal(os.environ.get('PROJECT_EVAL_BUDGET_USD', '5')) * 1_000_000
            if not limit.is_finite() or limit <= 0 or limit != limit.to_integral_value():
                raise ValueError
            self.limit_micro_usd = int(limit)
        except (InvalidOperation, ValueError):
            raise ValueError('PROJECT_EVAL_BUDGET_USD must be a positive finite amount in whole microdollars') from None
        # Only explicit paths (offline tests) may create a ledger. Paid entry points
        # require the original 24-call history recorded before the A4 pilot.
        self.path = Path(path) if path is not None else LEDGER
        if path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute('CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, '
                           'amount INTEGER NOT NULL, pending INTEGER NOT NULL, request_key TEXT NOT NULL UNIQUE, '
                           'request TEXT NOT NULL, response TEXT)')
        else:
            try:
                with closing(self._connect()) as db:
                    rows = db.execute('SELECT id,amount,pending,request_key FROM calls WHERE id<=24 ORDER BY id').fetchall()
                digest = hashlib.sha256(json.dumps(rows, separators=(',', ':')).encode()).hexdigest()
                if digest != '844ca45054c46db1a9a6e9dfb2fab46d85bd0de7853c2bb7438888dd4bee4687':
                    raise ValueError('original spending history does not match')
            except (sqlite3.Error, ValueError):
                raise ValueError('restore the original shared budget ledger; a new $5 allowance is not authorized') from None

    def _connect(self):
        return sqlite3.connect(self.path.resolve().as_uri() + '?mode=rw', uri=True)

    def lookup(self, request):
        with closing(self._connect()) as db:
            row = db.execute('SELECT pending,response FROM calls WHERE request_key=?', (_digest(request),)).fetchone()
        if row and row[0]:
            raise ValueError('identical request has an uncertain/pending charge; reconcile before retrying')
        return json.loads(row[1]) if row else None

    def reserve(self, amount, request):
        if type(amount) is not int or not 0 < amount <= self.limit_micro_usd:
            raise ValueError('invalid reservation or shared evaluation budget exceeded')
        payload = json.dumps(request, allow_nan=False)
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM calls WHERE pending=1').fetchone():
                raise ValueError('uncertain shared charge; reconcile before any further call')
            if db.execute('SELECT 1 FROM calls WHERE request_key=?', (_digest(request),)).fetchone():
                raise ValueError('request already recorded; reuse settled evidence or reconcile its pending charge')
            used = db.execute('SELECT COALESCE(SUM(amount),0) FROM calls').fetchone()[0]
            if used + amount > self.limit_micro_usd:
                raise ValueError('shared evaluation budget has insufficient unreserved funds')
            return db.execute('INSERT INTO calls(amount,pending,request_key,request) VALUES (?,1,?,?)',
                              (amount, _digest(request), payload)).lastrowid

    def settle(self, token, amount, response):
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            held = db.execute('SELECT amount,pending FROM calls WHERE id=?', (token,)).fetchone()
            if (not held or held[1] != 1 or type(amount) is not int or not 0 <= amount <= held[0]):
                raise ValueError('invalid budget settlement; original reservation retained')
            db.execute('UPDATE calls SET amount=?,pending=0,response=? WHERE id=?',
                       (amount, json.dumps(response, allow_nan=False), token))

    def summary(self):
        with closing(self._connect()) as db:
            total, pending = db.execute('SELECT COALESCE(SUM(amount),0), '
                                       'COALESCE(SUM(CASE WHEN pending=1 THEN amount ELSE 0 END),0) FROM calls').fetchone()
        return {'limit_usd': self.limit_micro_usd / 1_000_000, 'accounted_usd': total / 1_000_000,
                'pending_usd': pending / 1_000_000, 'remaining_usd': (self.limit_micro_usd - total) / 1_000_000}


class LiveJudge:
    free = False

    def __init__(self, budget, *, send=None):
        self.budget, self.send = budget, send
        self.price = PriceSheet().models[MODEL]
        rates = [self.price.input, self.price.output, self.price.cache_read,
                 self.price.cache_write_5m, self.price.cache_write_1h]
        if any(not math.isfinite(x) or x <= 0 for x in rates) or not self.price.source or not self.price.read:
            raise ValueError('live judge needs verified positive prices')
        # Reserve the whole documented context, not a tokenizer estimate. Include
        # long-context, Fast and regional premiums even though Standard is requested.
        self.input_ceiling = max(Decimal(str(x)) for x in rates[0:1] + rates[2:]) * 2 * 2 * Decimal('1.1')
        self.output_ceiling = Decimal(str(self.price.output)) * Decimal('1.5') * 2 * Decimal('1.1')

    def _charge(self, input_tokens, output_tokens):
        # USD/million * tokens is already micro-USD.
        return int((input_tokens * self.input_ceiling + output_tokens * self.output_ceiling)
                   .to_integral_value(rounding=ROUND_CEILING))

    def _transport(self):
        if self.send is None:
            import openai
            key = os.environ.get('OPENAI_API_KEY')
            if not key or any(not 33 <= ord(c) <= 126 for c in key):
                raise ValueError('configure OPENAI_API_KEY locally before live judging')
            client = openai.OpenAI(api_key=key, base_url='https://api.openai.com/v1',
                                   max_retries=0, timeout=60)
            self.send = lambda **kw: client.chat.completions.create(**kw).model_dump(exclude_unset=True)
        return self.send

    def __call__(self, request):
        if request['model'] != MODEL or request['settings'] != SETTINGS:
            raise ValueError('live judge model/settings differ from the budgeted configuration')
        saved = self.budget.lookup(request)
        if saved is not None:
            return self._decode(saved['data'], saved['latency_s'], saved['standard_cost_usd'])[0]
        send = self._transport()
        try:
            token = self.budget.reserve(self._charge(CONTEXT, SETTINGS['max_completion_tokens']), request)
        except ValueError:
            # Another process may have finished between lookup and reservation.
            saved = self.budget.lookup(request)
            if saved is not None:
                return self._decode(saved['data'], saved['latency_s'], saved['standard_cost_usd'])[0]
            raise
        start = time.monotonic()
        try:
            data = send(model=MODEL, messages=[{'role': 'system', 'content': request['system']},
                                              *request['messages']], **SETTINGS)
            response, charge = self._decode(data, time.monotonic()-start)
            self.budget.settle(token, charge, {'data': data, 'latency_s': response.latency_s,
                                              'standard_cost_usd': response.cost_usd, 'pricing_read': self.price.read})
            return response
        except Exception as exc:
            # Never retry an uncertain billed attempt or expose provider/key text.
            raise ValueError(f'live judge stopped ({type(exc).__name__}); check the budget ledger before retrying') from None

    def _decode(self, data, latency, saved_cost=None):
        if data.get('model') != MODEL or data.get('service_tier', 'default') != 'default':
            raise ValueError('provider returned a different model or service tier')
        usage = data['usage']; details = usage.get('prompt_tokens_details') or {}
        prompt, output, total = usage['prompt_tokens'], usage['completion_tokens'], usage['total_tokens']
        cached, written = (details.get(k) if details.get(k) is not None else 0
                           for k in ('cached_tokens', 'cache_write_tokens'))
        if (any(type(x) is not int or x < 0 for x in (prompt, output, total, cached, written))
                or prompt == 0 or output == 0 or total != prompt + output
                or cached + written > prompt or prompt > CONTEXT or output > SETTINGS['max_completion_tokens']):
            raise ValueError('provider usage cannot be safely priced')
        metered = Usage(input_tokens=prompt-cached-written, output_tokens=output,
                        cache_read_input_tokens=cached, cache_creation_input_tokens=written)
        multiplier = 2 if prompt > 272_000 else 1
        cost = ((metered.input_tokens * self.price.input + cached * self.price.cache_read
                 + written * self.price.cache_write_5m) * multiplier
                + output * self.price.output * (1.5 if multiplier == 2 else 1)) / 1_000_000
        from harness.backends import from_openai_response
        content, reason, model, _ = from_openai_response(data, MODEL)
        return (ModelResponse(content, reason, model, metered, latency, cost if saved_cost is None else saved_cost),
                self._charge(prompt, output))


def load_packet(packet, root=ROOT):
    packet, root = Path(packet), Path(root).resolve()
    metadata = load_json(packet / 'samples.json')
    samples = metadata.get('samples') if isinstance(metadata, dict) else None
    labels = load_json(packet / 'labels.json')
    if (not isinstance(samples, list) or not samples or not isinstance(labels, list)
            or any(not isinstance(s, dict) for s in [*samples, *labels])):
        raise ValueError('label packet needs nonempty sample mappings and a labels array')
    frozen = metadata.get('judge_config') or {}
    version = frozen.get('evidence_version', 1) if isinstance(frozen, dict) else 1
    if version == 2:
        human_packet = packet / 'PACKET.md'
        if (not human_packet.is_file()
                or hashlib.sha256(human_packet.read_bytes()).hexdigest() != metadata.get('packet_sha256')):
            raise ValueError('human labeling packet is missing or changed')
    records, tasks, hashes = [], {}, {}
    for sample in samples:
        path = (root / sample['record']).resolve()
        task = (root / sample['task_file']).resolve()
        if not path.is_relative_to(root / 'results') or not task.is_relative_to(root / 'tasks'):
            raise ValueError('label packet source paths must stay in results/ and tasks/')
        raw = path.read_bytes()
        if (hashlib.sha256(raw).hexdigest() != sample['record_sha256']
                or hashlib.sha256(task.read_bytes()).hexdigest() != sample['task_sha256']):
            raise ValueError('label packet source bytes changed')
        record = json.loads(raw)
        if record['run_id'] != sample['run_id'] or record.get('free') is not False:
            raise ValueError('live calibration requires the original real run records')
        if version == 2:
            trace = (root / sample['trace']).resolve()
            if not trace.is_relative_to(root / 'results'):
                raise ValueError('label packet trace must stay inside results/')
            trace_raw = trace.read_bytes()
            if (hashlib.sha256(trace_raw).hexdigest() != sample.get('trace_sha256')
                    or (root / record.get('trace', '').replace(chr(92), '/')).resolve() != trace):
                raise ValueError('label packet trace source changed')
            from eval.evidence import read_trace, timeline
            record['_trace'] = read_trace(trace_raw)
            timeline(record)  # Validate all event identities and record agreement before inference.
        records.append(record)
        tasks[record['task']] = {'id': record['task'], 'file': sample['task_file'], 'judge_required': True}
        hashes[sample['task_file']] = sample['task_sha256']
    if {l['run_id']: l['split'] for l in labels} != {s['run_id']: s['split'] for s in samples}:
        raise ValueError('keep the assigned labeling splits unchanged')
    validate_labels(labels, records=records)
    result = {'records': records, 'labels': labels, 'tasks': list(tasks.values()), 'task_sha256': hashes}
    if version == 2:
        if metadata.get('judge_config_sha256') != _digest(frozen):
            raise ValueError('frozen judge configuration differs from its packet hash')
        result['evidence_version'] = version
        result.update({k: metadata.get(k) for k in ('judge_config_sha256', 'judge_version_at_selection',
                                                  'rubric_version', 'rubric_confirmed_by')})
        validate_independence(frozen, result)
    return result


def load_config(root=ROOT):
    return yaml.safe_load((Path(root) / 'eval/judge_config.yaml').read_text())


def measurement_rows(folder, record, manifest, target, root=ROOT):
    """Reject incomplete arms and writes into frozen evidence before inference."""
    root, target = Path(root), Path(target).resolve()
    protected = [p.parent.resolve() for p in (root / 'results').glob('*/evaluation.json')]
    protected.append(Path(folder or record.parent).resolve())
    if any(target.is_relative_to(p) for p in protected):
        raise ValueError('write judgments outside the frozen run folders')
    if record:
        from eval.label_packet import read_source
        row, _, _ = read_source(record, root)
        return [row]
    from eval.__main__ import read_bound_arm
    from eval.report import analyze
    from eval.pass_live import _schedule, _verify_progress
    rows, entries, bound = read_bound_arm(folder, manifest, 3)
    if not bound:
        raise ValueError('measured arm must have its prospective dataset binding')
    analyze(rows, entries, 3)  # Clean, homogeneous, complete grid; never synthesize missing runs.
    receipts = [load_json(p) for p in Path(folder).parent.glob('*-runner.json')]
    matches = [r for r in receipts if Path(folder).name in
               {a['name'] for a in r.get('plan', {}).get('arms', {}).values()}]
    if len(matches) != 1:
        raise ValueError('measured arm needs exactly one completed collector receipt')
    receipt = matches[0]
    _verify_progress(root, receipt)
    if len(receipt['completed']) != len(_schedule(receipt['plan'])):
        raise ValueError('finish all declared measurement runs before judging the arm')
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packet', type=Path, default=ROOT / 'eval/labels/round3')
    parser.add_argument('--manifest', type=Path, default=ROOT / 'eval/golden/v1/manifest.yaml')
    measurement = parser.add_mutually_exclusive_group()
    measurement.add_argument('--folder', type=Path, help='bound measured arm to judge after calibration')
    measurement.add_argument('--record', type=Path, help='one saved live video run to judge')
    parser.add_argument('--out', type=Path, help='new judgment bundle path for --folder or --record')
    args = parser.parse_args(argv)
    try:
        calibration = load_packet(args.packet, root=ROOT)
        manifest = load_manifest(args.manifest)
        config = load_config(ROOT)
        if (config.get('evidence_version', 1) == 2 or calibration.get('evidence_version') == 2) and (
                calibration.get('judge_config_sha256') != _digest(config)
                or calibration.get('judge_version_at_selection') != judge_version(config, manifest)):
            raise ValueError('packet judge/rubric/manifest changed; prepare a compatible independent packet')
        rows = []
        if args.folder or args.record:
            if args.out is None:
                raise ValueError('measured judging requires --out; never replace calibration.json')
            rows = measurement_rows(args.folder, args.record, manifest, args.out)
        elif args.out is not None:
            raise ValueError('--out is only for measured judging')
        target = args.out if rows else args.packet / 'calibration.json'
        if target.exists():
            raise ValueError('calibration.json already exists; do not overwrite calibrated evidence')
        budget = Budget()
        bundle = run_judge(rows, manifest, config, calibration, complete=LiveJudge(budget), allow_live=True)
        save_bundle(bundle, target)
        validation = validate(bundle['calibration']['labels'], bundle['calibration']['verdicts'],
                              bundle['judge_version'], records=bundle['calibration']['records'])
        print(json.dumps({'saved': str(target), 'measured_verdicts': len(bundle['verdicts']),
                          'budget': budget.summary(), 'validation': validation}, indent=2))
        return 0
    except CalibrationFailure as exc:
        failed = {'status': 'ineffective', 'synthetic': False, 'config': config,
                  'calibration': exc.calibration, 'validation': exc.validation}
        target = args.packet / f'calibration.failed-{_digest(failed)[:16]}.json'
        if not target.exists():
            save_bundle(failed, target)
        print(json.dumps({'saved': str(target), 'budget': budget.summary(), 'validation': exc.validation}, indent=2))
        return 2
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        print(f'judge-live: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
