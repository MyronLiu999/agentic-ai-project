import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock


class LiveJudgeTests(unittest.TestCase):
    def test_measured_judging_rejects_partial_grid_and_output_inside_arm(self):
        from eval import judge_live
        from eval.__main__ import _binding
        from tests.test_eval_judge_runner import JudgeRunnerTests
        fixture=JudgeRunnerTests();fixture.setUp()
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'arm';folder.mkdir()
            for row in fixture.rows[:-1]:
                row['free']=False
                (folder/(row['run_id']+'.json')).write_text(json.dumps(row))
            (folder/'evaluation.json').write_text(json.dumps(_binding(fixture.manifest,fixture.entries,3,synthetic=False)))
            before={p.name:p.read_bytes() for p in folder.iterdir()}
            with self.assertRaises(ValueError):
                judge_live.measurement_rows(folder,None,fixture.manifest,Path(tmp)/'judge.json',Path(tmp))
            with self.assertRaises(ValueError):
                judge_live.measurement_rows(folder,None,fixture.manifest,folder/'judgments/result.json',Path(tmp))
            self.assertEqual({p.name:p.read_bytes() for p in folder.iterdir()},before)


    def request(self):
        from eval.judge_live import SETTINGS
        return {'run_id': 'held-out', 'model': 'gpt-6-luna',
                'settings': dict(SETTINGS),
                'system': 'Return a JSON verdict.', 'messages': [{'role': 'user', 'content': 'Evidence'}]}

    def response(self):
        return {'model': 'gpt-6-luna', 'service_tier': 'default',
                'choices': [{'index': 0, 'finish_reason': 'stop', 'message': {'role': 'assistant', 'content':
                    '{"passed":true,"defects":[],"reason":"Supported."}'}}],
                'id': 'chatcmpl-unit-test', 'object': 'chat.completion', 'created': 0,
                'usage': {'prompt_tokens': 1000, 'completion_tokens': 100, 'total_tokens': 1100,
                          'prompt_tokens_details': {'cached_tokens': 200, 'cache_write_tokens': 100}}}

    def test_optional_null_usage_from_actual_sdk_is_supported(self):
        from openai.types.chat import ChatCompletion
        from eval.judge_live import LiveJudge
        data = self.response(); del data['usage']['prompt_tokens_details']['cache_write_tokens']
        expanded = ChatCompletion.model_validate(data).model_dump()
        with TemporaryDirectory() as tmp:
            cache = Path(tmp) / 'responses'
            response = LiveJudge(cache=cache, send=lambda **kw: expanded)(self.request())
            self.assertEqual(response.usage.total_tokens, 1100)

    def test_same_request_is_replayed_after_restart_and_unknown_attempt_is_not_reissued(self):
        from eval.judge_live import LiveJudge
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'responses'; attempts = []
            def send(**kw):
                attempts.append(kw)
                return self.response()
            first = LiveJudge(cache=path, send=send)(self.request())
            second = LiveJudge(cache=path, send=send)(self.request())
            self.assertEqual(len(attempts), 1)
            self.assertEqual(first, second)
            changed = self.request(); changed['run_id'] = 'unknown'
            failed = mock.Mock(side_effect=TimeoutError())
            with self.assertRaises(ValueError): LiveJudge(cache=path, send=failed)(changed)
            with self.assertRaises(ValueError): LiveJudge(cache=path, send=send)(changed)
            self.assertEqual(len(attempts), 1)

    def test_live_call_is_priced_and_has_no_tools_or_retry_path(self):
        from eval.judge_live import LiveJudge
        with TemporaryDirectory() as tmp:
            cache = Path(tmp) / 'responses'; sent = []
            def send(**request):
                sent.append(request)
                return self.response()
            judge = LiveJudge(cache=cache, send=send)
            response = judge(self.request())
            self.assertEqual(len(sent), 1)
            self.assertNotIn('tools', sent[0])
            self.assertEqual(sent[0]['max_completion_tokens'], 4096)
            self.assertEqual(sent[0]['reasoning_effort'], 'medium')
            self.assertEqual(sent[0]['service_tier'], 'default')
            self.assertAlmostEqual(response.cost_usd, .0001345)
            self.assertEqual(response.usage.total_tokens, 1100)

    def test_failed_or_unpriced_call_preserves_failure_evidence(self):
        from eval.judge_live import LiveJudge
        for fault in ('timeout', 'missing_usage', 'wrong_model', 'negative_tokens', 'inconsistent_total', 'zero_usage'):
            with self.subTest(fault=fault), TemporaryDirectory() as tmp:
                cache = Path(tmp) / 'responses'; attempts = []
                def send(**request):
                    attempts.append(request)
                    if fault == 'timeout': raise TimeoutError('uncertain transport')
                    data = self.response()
                    if fault == 'missing_usage': del data['usage']
                    if fault == 'wrong_model': data['model'] = 'other'
                    if fault == 'negative_tokens': data['usage']['completion_tokens'] = -1
                    if fault == 'inconsistent_total': data['usage']['total_tokens'] = 999
                    if fault == 'zero_usage': data['usage'] = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
                    return data
                with self.assertRaises(ValueError):
                    LiveJudge(cache=cache, send=send)(self.request())
                self.assertEqual(len(attempts), 1)

    def test_changed_config_prevents_transport(self):
        from eval.judge_live import LiveJudge
        with TemporaryDirectory() as tmp:
            cache = Path(tmp) / 'responses'; attempts = []
            judge = LiveJudge(cache=cache, send=lambda **kw: attempts.append(kw))
            request = self.request(); request['settings']['max_completion_tokens'] = 50000
            with self.assertRaises(ValueError): judge(request)
            self.assertEqual(attempts, [])

    def test_sdk_transport_disables_hidden_retries_and_uses_only_official_endpoint(self):
        from eval.judge_live import LiveJudge
        with TemporaryDirectory() as tmp, mock.patch.dict('os.environ', {'OPENAI_API_KEY': 'unit-test-key'}):
            with mock.patch('openai.OpenAI') as client:
                client.return_value.chat.completions.create.return_value.model_dump.return_value = self.response()
                response = LiveJudge(cache=Path(tmp) / 'responses')(self.request())
                self.assertEqual(response.model, 'gpt-6-luna')
                self.assertEqual(client.call_args.kwargs['max_retries'], 0)
                self.assertEqual(client.call_args.kwargs['base_url'], 'https://api.openai.com/v1')
                self.assertEqual(client.return_value.chat.completions.create.call_count, 1)

    def test_packet_with_pending_labels_stops_before_creating_a_client(self):
        from eval.judge_live import load_packet
        from harness import ROOT
        # Use a copy so the user's ongoing labeling cannot affect the test.
        with TemporaryDirectory() as tmp:
            packet = Path(tmp)
            samples = json.loads((ROOT / 'eval/labels/round1/samples.json').read_text())
            labels = [{'run_id': s['run_id'], 'split': s['split'], 'label': None,
                       'reason': '', 'labeler': None, 'label_source': None,
                       'output_sha256': 'a' * 64} for s in samples['samples']]
            (packet / 'samples.json').write_text(json.dumps(samples))
            (packet / 'labels.json').write_text(json.dumps(labels))
            with self.assertRaises(ValueError): load_packet(packet)

    def test_malformed_packet_is_an_input_error(self):
        from eval.judge_live import load_packet
        with TemporaryDirectory() as tmp:
            packet = Path(tmp)
            (packet / 'samples.json').write_text('{"samples":null}')
            (packet / 'labels.json').write_text('[]')
            with self.assertRaises(ValueError): load_packet(packet)

    def test_ineffective_live_calibration_reports_rates_and_keeps_failed_evidence(self):
        from eval.judge_live import LiveJudge, main
        from tests.test_eval_judge_runner import JudgeRunnerTests
        case = JudgeRunnerTests(); case.setUp()
        calibration = case.calibration
        for row in calibration['records']: row['free'] = False
        with TemporaryDirectory() as tmp:
            packet = Path(tmp); cache = packet / 'responses'
            judge = LiveJudge(cache=cache, send=lambda **kw: self.response())
            out = io.StringIO()
            with mock.patch('eval.judge_live.load_packet', return_value=calibration), \
                    mock.patch('eval.judge_live.LiveJudge', return_value=judge), \
                    mock.patch('eval.judge_live.load_config', return_value={**case.config, 'model': 'gpt-6-luna', 'settings': self.request()['settings']}), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(['--packet', str(packet)]), 2)
            report = json.loads(out.getvalue())
            self.assertEqual(report['validation']['tpr'], 1)
            self.assertEqual(report['validation']['tnr'], 0)
            self.assertEqual(report['validation']['test_count'], 2)
            self.assertFalse(report['validation']['usable'])
            self.assertFalse((packet / 'calibration.json').exists())
            saved = json.loads(Path(report['saved']).read_text())
            self.assertEqual(saved['status'], 'ineffective')

    def test_usable_live_calibration_reports_rates_and_saves_valid_bundle(self):
        from eval.judge_live import LiveJudge, main
        from tests.test_eval_judge_runner import JudgeRunnerTests
        case = JudgeRunnerTests(); case.setUp()
        calibration = case.calibration
        for row in calibration['records']: row['free'] = False
        def send(**kw):
            data = self.response()
            evidence = json.loads(kw['messages'][-1]['content'])['evidence']
            if evidence['replies'] == ['held-fail answer']:
                data['choices'][0]['message']['content'] = json.dumps({
                    'passed': False, 'defects': ['unsupported_fact'], 'reason': 'Unit-test fixture.'})
            return data
        with TemporaryDirectory() as tmp:
            packet = Path(tmp); cache = packet / 'responses'
            judge = LiveJudge(cache=cache, send=send); out = io.StringIO()
            with mock.patch('eval.judge_live.load_packet', return_value=calibration), \
                    mock.patch('eval.judge_live.LiveJudge', return_value=judge), \
                    mock.patch('eval.judge_live.load_config', return_value={**case.config, 'model': 'gpt-6-luna', 'settings': self.request()['settings']}), contextlib.redirect_stdout(out):
                self.assertEqual(main(['--packet', str(packet)]), 0)
            report = json.loads(out.getvalue())
            self.assertEqual((report['validation']['tpr'], report['validation']['tnr']), (1, 1))
            self.assertTrue(report['validation']['usable'])
            self.assertTrue((packet / 'calibration.json').is_file())


    def test_one_failed_request_does_not_block_other_cases_and_retry_keeps_evidence(self):
        from eval.judge_live import LiveJudge
        from eval.judge import _digest
        with TemporaryDirectory() as tmp:
            cache = Path(tmp)
            request = self.request()
            with self.assertRaises(ValueError):
                LiveJudge(cache=cache, send=mock.Mock(side_effect=TimeoutError('secret')))(request)
            failed = (cache / f'{_digest(request)}.json').read_bytes()
            other = {**request, 'run_id': 'another-case'}
            send = mock.Mock(return_value=self.response())
            LiveJudge(cache=cache, send=send)(other)
            LiveJudge(cache=cache, send=send, retry_requests=[_digest(request)])(request)
            self.assertEqual(send.call_count, 2)
            self.assertEqual(next((cache / 'attempts').glob('*.json')).read_bytes(), failed)
            self.assertNotIn('secret', failed.decode())

    def test_concurrent_or_interrupted_request_is_not_issued_again(self):
        from eval.judge_live import LiveJudge
        from eval.judge import _digest
        with TemporaryDirectory() as tmp:
            cache = Path(tmp)
            (cache / f'{_digest(self.request())}.lock').mkdir()
            send = mock.Mock()
            with self.assertRaisesRegex(ValueError, 'active or interrupted'):
                LiveJudge(cache=cache, send=send)(self.request())
            send.assert_not_called()

    def test_valid_completed_verdict_cannot_be_rerolled(self):
        from eval.judge_live import LiveJudge
        from eval.judge import _digest
        with TemporaryDirectory() as tmp:
            cache = Path(tmp);request = self.request()
            send = mock.Mock(return_value=self.response())
            original = LiveJudge(cache=cache, send=send)(request)
            with self.assertRaisesRegex(ValueError, 'immutable'):
                LiveJudge(cache=cache, send=send, retry_requests=[_digest(request)])(request)
            self.assertEqual(send.call_count, 1)
            self.assertEqual(LiveJudge(cache=cache, send=send)(request), original)

    def test_malformed_completed_text_is_retained_as_retryable_failure_with_cost(self):
        from eval.judge_live import LiveJudge
        from eval.judge import _digest
        with TemporaryDirectory() as tmp:
            cache = Path(tmp);request = self.request();data = self.response()
            data['choices'][0]['message']['content'] = '{"passed":false,"defects":[],"reason":"No defect."}'
            with self.assertRaises(ValueError):
                LiveJudge(cache=cache, send=lambda **kw:data)(request)
            saved = json.loads((cache / f'{_digest(request)}.json').read_text())
            self.assertEqual(saved['status'], 'failed')
            self.assertEqual(saved['data'], data)
            self.assertGreater(saved['standard_cost_usd'], 0)
            LiveJudge(cache=cache, send=lambda **kw:self.response(), retry_requests=[_digest(request)])(request)
            self.assertEqual(len(list((cache / 'attempts').glob('*.json'))), 1)

    def test_dispatch_interruption_or_failed_receipt_write_keeps_request_lock(self):
        from eval.judge_live import LiveJudge
        from eval.judge import _digest
        for failure in ('interrupt', 'disk'):
            with self.subTest(failure=failure), TemporaryDirectory() as tmp:
                cache = Path(tmp);request = self.request()
                send = mock.Mock(side_effect=KeyboardInterrupt() if failure == 'interrupt' else None,
                                 return_value=self.response())
                context = mock.patch('eval.judge_live.save_bundle', side_effect=OSError('disk')) if failure == 'disk' else contextlib.nullcontext()
                with context, self.assertRaises((KeyboardInterrupt, OSError)):
                    LiveJudge(cache=cache, send=send)(request)
                self.assertTrue((cache / f'{_digest(request)}.lock').is_dir())
                with self.assertRaisesRegex(ValueError, 'active or interrupted'):
                    LiveJudge(cache=cache, send=send)(request)
                self.assertEqual(send.call_count, 1)
