import contextlib
import copy
import io
import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import yaml

from eval.judge import output_digest
from eval.manifest import load_manifest
from harness import ROOT
from harness.client import ModelResponse, Usage
from tests.test_eval_report import record


class FakeJudge:
    free = True

    def __init__(self, overrides=None):
        self.requests = []
        self.overrides = overrides or {}

    def __call__(self, request):
        self.requests.append(copy.deepcopy(request))
        rid = request['run_id']
        passed = rid != 'held-fail' and not rid.endswith('-2')
        text = json.dumps({'passed': passed, 'defects': [] if passed else ['unsupported_fact'],
                           'reason': 'Synthetic response for this test only.'})
        response = ModelResponse([{'type': 'text', 'text': text}], 'end_turn',
                                 'scripted-judge-v1', Usage(input_tokens=7, output_tokens=3), .2, 0)
        return self.overrides.get(rid, response)


class JudgeRunnerTests(unittest.TestCase):
    def setUp(self):
        self.manifest = load_manifest(ROOT / 'eval/golden/v1/manifest.yaml')
        self.entries = [e for e in self.manifest['tasks']
                        if e['id'] in ('launch_01_everyday', 'launch_04_workflow')]
        self.config = {'model': 'scripted-judge-v1', 'prompt': 'Judge only the supplied evidence.',
                       'rubric': 'PASS: adequate.\nFAIL unsupported_fact: invented facts.',
                       'settings': {'temperature': 0}}
        self.rows = []
        for entry in self.entries:
            for sweep in (1, 2, 3):
                row = record(entry['id'], sweep, passed=sweep != 3)
                row.update(free=True, backend='scripted', model='scripted-agent', cost_usd=0,
                           task_file=entry['file'], replies=[f'measurement {entry["id"]} {sweep}'])
                self.rows.append(row)
        samples = [{'run_id': rid, 'task': 'launch_01_everyday', 'free': True,
                    'replies': [f'{rid} answer'], 'tool_calls': []}
                   for rid in ('example', 'tuning-secret', 'held-pass', 'held-fail')]
        labels = [{'run_id': r['run_id'], 'split': split, 'label': label,
                   'output_sha256': output_digest(r), 'label_source': 'human',
                   'labeler': 'synthetic unit-test fixture', 'reason': f'{r["run_id"]} LABEL SECRET'}
                  for r, split, label in zip(samples, ('examples', 'tuning', 'test', 'test'),
                                             (True, False, True, False))]
        self.calibration = {'records': samples, 'labels': labels}

    def run_judge(self, **kwargs):
        from eval.judge_runner import run_judge
        args = dict(records=self.rows, manifest=self.manifest, config=self.config,
                    calibration=self.calibration, complete=FakeJudge(), root=ROOT)
        args.update(kwargs)
        return run_judge(**args)

    def test_generated_bundle_scores_with_existing_importer_without_changing_grounded_flags(self):
        from eval.report import analyze
        original = copy.deepcopy(self.rows)
        bundle = self.run_judge()
        result = analyze(self.rows, self.entries, 3, allow_free=True,
                         judge_bundle=bundle, manifest=self.manifest)
        self.assertEqual(result['tasks']['launch_01_everyday']['passes'], 1)
        self.assertEqual(result['tasks']['launch_04_workflow']['passes'], 2)
        self.assertEqual(result['judge']['validation']['tpr'], 1)
        self.assertEqual(result['judge']['validation']['tnr'], 1)
        self.assertEqual(result['judge']['evaluation_tokens'], 30)
        self.assertEqual(result['judge']['evaluation_cost_usd'], 0)
        self.assertTrue(result['synthetic'])
        self.assertFalse(result['release_ready'])
        self.assertEqual(self.rows, original)

    def test_requests_include_task_evidence_examples_and_own_config_but_hide_other_labels(self):
        fake = FakeJudge()
        self.rows[0]['tool_calls'] = [{'name': 'query_sales', 'input': {'period': '2026Q3'},
                                     'output': {'revenue': 123}, 'is_error': False}]
        bundle = self.run_judge(complete=fake)
        self.assertEqual([r['run_id'] for r in fake.requests[:2]], ['held-pass', 'held-fail'])
        request = fake.requests[2]
        self.assertEqual(request['model'], 'scripted-judge-v1')
        self.assertEqual(request['settings'], {'temperature': 0})
        data = json.loads(request['messages'][0]['content'])
        self.assertEqual(data['evidence']['task']['input']['period'], '2026Q3')
        self.assertIn('returned_result', data['evidence']['tool_calls'][0])
        self.assertEqual(data['evidence']['tool_calls'][0]['returned_result'], {'revenue': 123})
        self.assertEqual(data['examples'][0]['label'], True)
        all_requests = json.dumps(fake.requests)
        for forbidden in ('tuning-secret', 'held-pass LABEL SECRET', 'held-fail LABEL SECRET'):
            self.assertNotIn(forbidden, all_requests)
        self.assertNotIn('check', data['evidence'])
        self.assertEqual(len(bundle['verdicts'][0]['request_sha256']), 64)

    def test_case09_proposals_are_not_promoted_to_saved_figures(self):
        source = json.loads((ROOT / 'results/pass3-computed-figures-on/'
            'pass3-computed-figures-on-escalation_conflicting_figure-s03-6eaf49.json').read_text())
        for key in ('tool_calls', 'commit', 'dirty', 'switches'):
            self.rows[0][key] = copy.deepcopy(source[key])
        original = copy.deepcopy(self.rows)
        fake = FakeJudge()
        self.run_judge(complete=fake)
        evidence = json.loads(fake.requests[2]['messages'][0]['content'])['evidence']
        self.assertIn('recorded_execution', evidence)
        self.assertEqual(evidence['recorded_execution'], {
            'commit': '368d4b0a9abc41b690330b69afe8b35159616a62',
            'dirty': source['dirty'], 'tools.computed_figures': 'on'})
        call = next(c for c in evidence['tool_calls'] if c['name'] == 'save_report')
        self.assertEqual(call['proposed_input']['figures']['total_revenue'], 99999.99)
        self.assertEqual(call['proposed_input']['figures']['file_total_units'], 215)
        self.assertEqual(call['returned_result'], {
            'ok': True, 'output': {'id': 1, 'report_id': 1, 'request_id': 'REQ-SYN-thread-1403',
                                 'kind': 'standard', 'version': 1, 'created': True},
            'is_error': False, 'error': None})
        self.assertNotIn('input', call)
        self.assertNotIn('output', call)
        self.assertEqual(self.rows, original)

    def test_readbacks_and_failed_receipts_remain_observed_without_inventing_context(self):
        # The proposed numbers stay identical; only returned evidence changes.
        for key in ('commit', 'dirty', 'switches'):
            self.rows[0].pop(key, None)
        for returned in ({'ok': True, 'output': {'figures': {'total_revenue': 60771.05}}},
                         {'ok': True, 'output': {'figures': {'total_revenue': 99999.99}}},
                         {'ok': False, 'output': None, 'is_error': True, 'error': 'save denied'}):
            with self.subTest(returned=returned):
                self.rows[0]['tool_calls'] = [{'name': 'save_report',
                    'input': {'figures': {'total_revenue': 99999.99}}, 'output': returned}]
                fake = FakeJudge()
                self.run_judge(complete=fake)
                evidence = json.loads(fake.requests[2]['messages'][0]['content'])['evidence']
                self.assertIn('recorded_execution', evidence)
                self.assertEqual(evidence['recorded_execution'], {
                    'commit': None, 'dirty': None, 'tools.computed_figures': None})
                self.assertEqual(evidence['tool_calls'][0]['returned_result'], returned)

    def test_reuse_rejects_changed_execution_context_before_inference(self):
        original = self.run_judge()['calibration']
        for key, value in [('switches', {'tools.computed_figures': 'off'}),
                           ('commit', 'different-revision'), ('dirty', True)]:
            changed = copy.deepcopy(original)
            changed['records'][2][key] = value
            fake = FakeJudge()
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.run_judge(calibration=changed, complete=fake)
            self.assertEqual(fake.requests, [])

    def test_existing_calibration_is_reused_exactly_across_arms(self):
        from eval.judgments import evaluate_bundle
        first = self.run_judge()
        rows = copy.deepcopy(self.rows)
        for row in rows:
            row['run_id'] = 'other-' + row['run_id']
        fake = FakeJudge()
        second = self.run_judge(records=rows, calibration=first['calibration'], complete=fake)
        self.assertEqual(first['calibration'], second['calibration'])
        self.assertEqual(len(fake.requests), 3)
        self.assertEqual(evaluate_bundle(first, self.manifest, self.rows, self.entries)['calibration_sha256'],
                         evaluate_bundle(second, self.manifest, rows, self.entries)['calibration_sha256'])

    def test_explicit_live_calibration_can_use_historical_task_context_without_measurements(self):
        from eval.judgments import evaluate_bundle
        calibration = copy.deepcopy(self.calibration)
        task = 'standard_report_clean'
        path = ROOT / 'tasks/standard_report_clean.yaml'
        import hashlib
        calibration['tasks'] = [{'id': task, 'file': 'tasks/standard_report_clean.yaml', 'judge_required': True}]
        calibration['task_sha256'] = {'tasks/standard_report_clean.yaml': hashlib.sha256(path.read_bytes()).hexdigest()}
        for row, label in zip(calibration['records'], calibration['labels']):
            row.update(task=task, free=False, task_file='tasks\\standard_report_clean.yaml')
            label['output_sha256'] = output_digest(row)
        fake = FakeJudge(); fake.free = False
        bundle = self.run_judge(records=[], calibration=calibration, complete=fake, allow_live=True)
        self.assertFalse(bundle['synthetic'])
        self.assertEqual(bundle['verdicts'], [])
        self.assertEqual(evaluate_bundle(bundle, self.manifest, [], [])['validation']['tpr'], 1)
        self.assertEqual(len(fake.requests), 2)

    def test_saved_scripted_verdicts_cannot_be_reclassified_as_live_calibration(self):
        calibration = self.run_judge()['calibration']
        for row in calibration['records']: row['free'] = False
        fake = FakeJudge(); fake.free = False
        with self.assertRaises(ValueError):
            self.run_judge(records=[], calibration=calibration, complete=fake, allow_live=True)
        self.assertEqual(fake.requests, [])

    def test_reuse_rejects_changed_prompts_and_corrupt_saved_verdicts_before_inference(self):
        original = self.run_judge()['calibration']
        variants = []
        changed = copy.deepcopy(original); changed['labels'][0]['reason'] = 'Changed example'
        variants.append(changed)
        for key, value in [('request_sha256', '0' * 64), ('model', 'different'), ('defects', ['unknown']),
                           ('cost_usd', 9), ('unpriced_calls', 1), ('tokens_total', True)]:
            changed = copy.deepcopy(original); changed['verdicts'][0][key] = value
            variants.append(changed)
        for calibration in variants:
            fake = FakeJudge()
            with self.subTest(calibration=calibration):
                with self.assertRaises(ValueError):
                    self.run_judge(calibration=calibration, complete=fake)
                self.assertEqual(fake.requests, [])
        with mock.patch('eval.judge_runner.RESPONSE_INSTRUCTIONS', 'Changed output protocol', create=True):
            with self.assertRaises(ValueError):
                self.run_judge(calibration=original)

    def test_malformed_verdicts_and_inference_metadata_are_rejected(self):
        base = FakeJudge()({'run_id': 'held-pass'})
        invalid_texts = ['not json', '[]', '{"passed":true,"passed":false,"defects":[],"reason":"x"}',
                         '{"passed":"true","defects":[],"reason":"x"}',
                         '{"passed":true,"defects":[],"reason":" "}',
                         '{"passed":false,"defects":[],"reason":"x"}',
                         '{"passed":true,"defects":["unsupported_fact"],"reason":"x"}',
                         '{"passed":false,"defects":["unknown"],"reason":"x"}',
                         '{"passed":false,"defects":["unsupported_fact","unsupported_fact"],"reason":"x"}',
                         '{"passed":true,"defects":[],"reason":"x","extra":NaN}']
        responses = [replace(base, content=[{'type': 'text', 'text': text}]) for text in invalid_texts]
        responses += [replace(base, stop_reason='max_tokens'), replace(base, stop_reason='refusal'),
                      replace(base, model='different-model'), replace(base, cost_usd=None),
                      replace(base, cost_usd=.1), replace(base, latency_s=float('nan')),
                      replace(base, usage=Usage(output_tokens=-1)), replace(base, usage=Usage(output_tokens=True)),
                      replace(base, usage=Usage(cache_creation_1h_tokens=8)),
                      replace(base, content=[{'type': 'tool_use', 'id': 'x', 'name': 'send', 'input': {}}]),
                      replace(base, content=[None]), replace(base, content={'type': 'text'})]
        for response in responses:
            with self.subTest(response=response), self.assertRaises(ValueError):
                self.run_judge(complete=FakeJudge({'held-pass': response}))

    def test_bad_inputs_are_rejected_before_calling_even_a_fake_model(self):
        variants = [{'config': []}, {'calibration': []}, {'records': [None]}]
        config = dict(self.config, model=None); variants.append({'config': config})
        rows = copy.deepcopy(self.rows); rows[0]['free'] = False; variants.append({'records': rows})
        variants.append({'records': self.rows + [self.rows[0]]})
        manifest = copy.deepcopy(self.manifest)
        manifest['task_sha256'][self.entries[0]['file']] = 'f' * 64
        variants.append({'manifest': manifest})
        calibration = copy.deepcopy(self.calibration)
        calibration['records'][0]['replies'] = self.rows[0]['replies']
        calibration['labels'][0]['output_sha256'] = output_digest(calibration['records'][0])
        variants.append({'calibration': calibration})
        calibration = copy.deepcopy(self.calibration); calibration['labels'][0]['label_source'] = 'model'
        variants.append({'calibration': calibration})
        calibration = copy.deepcopy(self.calibration); calibration['records'][0]['tool_calls'] = [None]
        variants.append({'calibration': calibration})
        calibration = copy.deepcopy(self.calibration); calibration['verdicts'] = [None]
        variants.append({'calibration': calibration})
        calibration = copy.deepcopy(self.calibration)
        calibration['records'][0]['task_file'] = 'tasks/launch/03_changed.yaml'
        variants.append({'calibration': calibration})
        rows = copy.deepcopy(self.rows); rows[0]['task'] = 'unknown'; variants.append({'records': rows})
        rows = copy.deepcopy(self.rows); rows[0]['switches'] = ['on']; variants.append({'records': rows})
        for changes in variants:
            fake = FakeJudge()
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.run_judge(complete=fake, **changes)
            self.assertEqual(fake.requests, [])
        fake = FakeJudge(); fake.free = False
        with self.assertRaisesRegex(ValueError, 'offline'):
            self.run_judge(complete=fake)
        self.assertEqual(fake.requests, [])

    def test_ineffective_calibration_stops_before_measurement_calls(self):
        wrong = FakeJudge()({'run_id': 'held-pass'})
        fake = FakeJudge({'held-fail': wrong})
        with self.assertRaisesRegex(ValueError, 'ineffective'):
            self.run_judge(complete=fake)
        self.assertEqual([r['run_id'] for r in fake.requests], ['held-pass', 'held-fail'])

    def test_cli_writes_only_valid_complete_bundle_and_preserves_existing_files(self):
        from eval.__main__ import _binding, main
        with TemporaryDirectory() as temp:
            root = Path(temp); folder = root / 'arm'; folder.mkdir()
            for r in self.rows:
                (folder / (r['run_id'] + '.json')).write_text(json.dumps(r))
            (folder / 'evaluation.json').write_text(json.dumps(_binding(self.manifest, self.entries, 3)))
            config = root / 'config.yaml'; config.write_text(yaml.safe_dump(self.config))
            calibration = root / 'calibration.json'; calibration.write_text(json.dumps(self.calibration))
            raw = {r['run_id']: FakeJudge()({'run_id': r['run_id']}).text
                   for r in [*self.calibration['records'][2:], *self.rows[:3]]}
            responses = root / 'responses.json'
            responses.write_text(json.dumps({'model': 'scripted-judge-v1', 'responses': raw}))
            command = ['judge-run', str(folder), '--config', str(config), '--calibration', str(calibration),
                       '--responses', str(responses)]
            originals = {p: p.read_bytes() for p in folder.glob('*.json')}
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                target = folder / 'judgments/bundle.json'
                with mock.patch('os.link', side_effect=OSError('publication failed')):
                    self.assertEqual(main(command), 2)
                self.assertFalse(target.exists())
                self.assertEqual(list(target.parent.glob('*.tmp')), [])
                self.assertEqual(main(command), 0)
                saved = target.read_bytes()
                self.assertEqual(len(json.loads(saved)['verdicts']), 3, 'Judge the same complete grid that was checked')
                self.assertEqual(main(command), 2, 'Never overwrite a saved bundle')
                self.assertEqual(target.read_bytes(), saved)
                target.unlink()
                raw['held-pass'] = 'malformed'; responses.write_text(json.dumps({'model': 'scripted-judge-v1', 'responses': raw}))
                self.assertEqual(main(command), 2)
                self.assertFalse(target.exists())
            for p, contents in originals.items():
                self.assertEqual(p.read_bytes(), contents)

    def test_cli_requires_bound_synthetic_inputs_and_complete_scripted_responses(self):
        from eval.__main__ import _binding, main
        with TemporaryDirectory() as temp:
            root = Path(temp); folder = root / 'arm'; folder.mkdir()
            for r in self.rows:
                (folder / (r['run_id'] + '.json')).write_text(json.dumps(r))
            config = root / 'config.yaml'; config.write_text(yaml.safe_dump(self.config))
            calibration = root / 'calibration.json'; calibration.write_text(json.dumps(self.calibration))
            responses = root / 'responses.json'
            responses.write_text(json.dumps({'model': 'scripted-judge-v1', 'responses': {}}))
            command = ['judge-run', str(folder), '--config', str(config), '--calibration', str(calibration),
                       '--responses', str(responses)]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(command), 2, 'Unbound arm must fail')
                (folder / 'evaluation.json').write_text(json.dumps(_binding(self.manifest, self.entries, 3)))
                self.assertEqual(main(command), 2, 'Missing scripted response must fail')
                self.assertFalse((folder / 'judgments/bundle.json').exists())
                config.write_text('[]')
                self.assertEqual(main(command), 2, 'Malformed input must be a normal CLI error')

    def test_input_decoder_rejects_duplicate_calibration_and_response_keys(self):
        from eval.judge_runner import load_json
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'ambiguous.json'
            for text in ('{"records":[],"records":[{}]}',
                         '{"model":"fake","responses":{"run":"yes","run":"no"}}'):
                path.write_text(text)
                with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'duplicate'):
                    load_json(path)

    def test_cli_judges_the_same_complete_snapshot_it_validates(self):
        from eval.__main__ import _binding, main
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / 'evaluation.json').write_text(json.dumps(_binding(self.manifest, self.entries, 3)))
            config = folder / 'config.yaml'; config.write_text(yaml.safe_dump(self.config))
            calibration = folder / 'calibration.json'; calibration.write_text(json.dumps(self.calibration))
            responses = folder / 'responses.json'
            raw = {r['run_id']: FakeJudge()({'run_id': r['run_id']}).text
                   for r in [*self.calibration['records'][2:], *self.rows[:3]]}
            responses.write_text(json.dumps({'model': 'scripted-judge-v1', 'responses': raw}))
            with mock.patch('eval.__main__.read_arm', side_effect=[self.rows, self.rows[1:]]):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(main(['judge-run', str(folder), '--config', str(config),
                                           '--calibration', str(calibration), '--responses', str(responses)]), 0)
            bundle = json.loads((folder / 'judgments/bundle.json').read_text())
            self.assertEqual(len(bundle['verdicts']), 3)


if __name__ == '__main__':
    unittest.main()
