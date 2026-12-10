"""Explicit live A5 calibration with metered, resumable response evidence."""
import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
import sys
import time

import yaml

from eval.judge import _digest, judge_version, validate, validate_labels, validate_independence
from eval.judge_runner import CalibrationFailure, load_json, parse_response, run_judge, save_bundle
from eval.manifest import load_manifest
from harness import ROOT
from harness.client import ModelResponse, Usage
from harness.pricing import PriceSheet

MODEL = 'gpt-6-luna'
CONTEXT = 1_050_000
SETTINGS = {'max_completion_tokens': 4096,
            'reasoning_effort': 'medium', 'service_tier': 'default'}
CACHE = ROOT / '.eval-cache/judge'


class LiveJudge:
    free = False

    def __init__(self, *, cache=None, send=None, retry_requests=()):
        self.cache = Path(cache) if cache is not None else CACHE
        self.send = send
        self.retry_requests = set(retry_requests)
        if any(len(k) != 64 or any(c not in '0123456789abcdef' for c in k) for k in self.retry_requests):
            raise ValueError('retry request must be an exact saved SHA-256 request ID')
        self.price = PriceSheet().models[MODEL]
        rates = [self.price.input, self.price.output, self.price.cache_read,
                 self.price.cache_write_5m, self.price.cache_write_1h]
        if any(not math.isfinite(x) or x <= 0 for x in rates) or not self.price.source or not self.price.read:
            raise ValueError('live judge needs verified positive prices')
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
            raise ValueError('live judge model/settings differ from the frozen configuration')
        key = _digest(request)
        self.cache.mkdir(parents=True, exist_ok=True)
        path, lock = self.cache / f'{key}.json', self.cache / f'{key}.lock'
        try:
            lock.mkdir()
        except FileExistsError:
            raise ValueError(f'judge request {key} is active or interrupted; inspect its lock before continuing') from None
        dispatched, durable = False, False
        try:
            if path.exists():
                saved = load_json(path)
                if saved['request'] != request:
                    raise ValueError('judge cache input mismatch')
                if key not in self.retry_requests:
                    if saved['status'] != 'complete':
                        raise ValueError(f'judge request {key} failed; review it before using --retry-request {key}')
                    return self._decode(saved['data'], saved['latency_s'], saved['standard_cost_usd'])
                if saved['status'] == 'complete':
                    raise ValueError('valid completed judge decisions are immutable; use the frozen response')
                archive = self.cache / 'attempts'
                archive.mkdir(exist_ok=True)
                path.replace(archive / f'{key}-{time.time_ns()}.json')
                self.retry_requests.remove(key)
            send = self._transport()
            start, data, response = time.monotonic(), None, None
            try:
                extra = {'response_format': request['response_format']} if 'response_format' in request else {}
                dispatched = True
                data = send(model=MODEL, messages=[{'role': 'system', 'content': request['system']},
                                                  *request['messages']], **SETTINGS, **extra)
                response = self._decode(data, time.monotonic() - start)
                parse_response(response, request, set(re.findall(r'^FAIL ([a-z][a-z0-9_]*):', request['system'], re.M)))
                saved = {'status': 'complete', 'request': request, 'data': data,
                         'latency_s': response.latency_s, 'standard_cost_usd': response.cost_usd,
                         'pricing_read': self.price.read}
            except Exception as exc:
                # Keep unknown usage and raw responses; never expose provider/key error text.
                save_bundle({'status': 'failed', 'request': request, 'data': data,
                             'error_type': type(exc).__name__, 'latency_s': time.monotonic() - start,
                             'standard_cost_usd': response.cost_usd if response is not None else None}, path)
                durable = True
                raise ValueError(f'live judge stopped ({type(exc).__name__}); review request {key} before retrying') from None
            save_bundle(saved, path)
            durable = True
            return response
        finally:
            if not dispatched or durable:
                lock.rmdir()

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
        return ModelResponse(content, reason, model, metered, latency, cost if saved_cost is None else saved_cost)


def load_labels(packet):
    """Merge separately stored provenance, without inferring independence."""
    packet = Path(packet)
    labels = load_json(packet / 'labels.json')
    path = packet / 'provenance.json'
    if not path.exists():
        return labels  # Historical inline metadata remains supported.
    provenance = load_json(path)
    if (provenance.get('version') != 1 or not isinstance(labels, list)
            or provenance.get('labels_sha256') != _digest(labels)):
        raise ValueError('label provenance does not match the editable verdicts')
    source = provenance.get('labels', [])
    by_id = {row['run_id']: row for row in source}
    if len(source) != len(by_id) or set(by_id) != {row['run_id'] for row in labels}:
        raise ValueError('label provenance has duplicate or missing decisions')
    merged = []
    for row in labels:
        audit = by_id[row['run_id']]
        if audit.get('output_sha256') != row.get('output_sha256'):
            raise ValueError('label provenance belongs to different source output')
        result = dict(row)
        for field in ('label_source', 'model_assisted'):
            if field in audit:
                if field in row and row[field] != audit[field]:
                    raise ValueError('conflicting label provenance')
                result[field] = audit[field]
        merged.append(result)
    return merged


def load_packet(packet, root=ROOT):
    packet, root = Path(packet), Path(root).resolve()
    metadata = load_json(packet / 'samples.json')
    samples = metadata.get('samples') if isinstance(metadata, dict) else None
    labels = load_labels(packet)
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


def load_frozen_calibration(packet, calibration, config, manifest):
    """Reuse the published baseline; run_judge rechecks every request and decision."""
    bundle = load_json(Path(packet) / 'calibration.json')
    saved = bundle.get('calibration', {})
    if (bundle.get('synthetic') is not False or bundle.get('config') != config
            or bundle.get('judge_version') != judge_version(config, manifest)
            or bundle.get('verdicts') != []
            or any(saved.get(key) != value for key, value in calibration.items())
            or not isinstance(saved.get('verdicts'), list)):
        raise ValueError('frozen calibration differs from its packet, configuration or source evidence')
    return saved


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
    _verify_progress(root, receipt, require_state=False)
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
    parser.add_argument('--retry-request', action='append', default=[], metavar='SHA256',
                        help='explicitly retry one reviewed request; archive its earlier response')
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
            calibration = load_frozen_calibration(args.packet, calibration, config, manifest)
        elif args.out is not None:
            raise ValueError('--out is only for measured judging')
        target = args.out if rows else args.packet / 'calibration.json'
        if target.exists():
            raise ValueError('calibration.json already exists; do not overwrite calibrated evidence')
        bundle = run_judge(rows, manifest, config, calibration, complete=LiveJudge(retry_requests=args.retry_request), allow_live=True,
                           allow_saved_calibration=bool(rows))
        save_bundle(bundle, target)
        validation = validate(bundle['calibration']['labels'], bundle['calibration']['verdicts'],
                              bundle['judge_version'], records=bundle['calibration']['records'])
        print(json.dumps({'saved': str(target), 'measured_verdicts': len(bundle['verdicts']),
                          'validation': validation}, indent=2))
        return 0
    except CalibrationFailure as exc:
        failed = {'status': 'ineffective', 'synthetic': False, 'config': config,
                  'calibration': exc.calibration, 'validation': exc.validation}
        target = args.packet / f'calibration.failed-{_digest(failed)[:16]}.json'
        if not target.exists():
            save_bundle(failed, target)
        print(json.dumps({'saved': str(target), 'validation': exc.validation}, indent=2))
        return 2
    except (OSError, ValueError, KeyError) as exc:
        print(f'judge-live: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
