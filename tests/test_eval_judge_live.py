from concurrent.futures import ThreadPoolExecutor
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

    def test_budget_survives_restarts_and_keeps_uncertain_reservations(self):
        from eval.judge_live import Budget
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'budget.sqlite3'
            budget = Budget(path)
            first = budget.reserve(4_000_000, {'run_id': 'one'})
            with self.assertRaises(ValueError):
                Budget(path).reserve(1_000_001, {'run_id': 'two'})
            budget.settle(first, 500_000, {'usage': 'test'})
            Budget(path).reserve(4_500_000, {'run_id': 'uncertain'})
            with self.assertRaises(ValueError):
                Budget(path).reserve(1, {'run_id': 'blocked'})
            summary = Budget(path).summary()
            self.assertEqual(summary['limit_usd'], 5)
            self.assertEqual(summary['accounted_usd'], 5)
            self.assertEqual(summary['pending_usd'], 4.5)
            self.assertEqual(summary['remaining_usd'], 0)
            with self.assertRaises(ValueError):
                budget.settle(first, 0, {})

    def test_budget_cannot_be_refunded_or_overdrawn_by_invalid_settlement(self):
        from eval.judge_live import Budget
        with TemporaryDirectory() as tmp:
            budget = Budget(Path(tmp) / 'budget.sqlite3')
            for invalid in (0, -1, True, 5_000_001):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    budget.reserve(invalid, {})
            token = budget.reserve(100, {})
            for invalid in (-1, True, 101):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    budget.settle(token, invalid, {})
            self.assertEqual(budget.summary()['accounted_usd'], .0001)

    def test_concurrent_reservations_share_one_total_cap(self):
        from eval.judge_live import Budget
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'budget.sqlite3'
            Budget(path)
            def reserve(n):
                try:
                    Budget(path).reserve(1_000_000, {'run': n})
                    return True
                except ValueError:
                    return False
            with ThreadPoolExecutor(max_workers=6) as pool:
                accepted = list(pool.map(reserve, range(6)))
            self.assertEqual(sum(accepted), 1)
            self.assertEqual(Budget(path).summary()['accounted_usd'], 1)

    def request(self):
        return {'run_id': 'held-out', 'model': 'gpt-6-luna',
                'settings': {'temperature': 0, 'max_completion_tokens': 512,
                             'reasoning_effort': 'none', 'service_tier': 'default'},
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
        from eval.judge_live import Budget, LiveJudge
        data = self.response(); del data['usage']['prompt_tokens_details']['cache_write_tokens']
        expanded = ChatCompletion.model_validate(data).model_dump()
        with TemporaryDirectory() as tmp:
            budget = Budget(Path(tmp) / 'budget.sqlite3')
            response = LiveJudge(budget, send=lambda **kw: expanded)(self.request())
            self.assertEqual(response.usage.total_tokens, 1100)
            self.assertEqual(budget.summary()['pending_usd'], 0)

    def test_same_request_is_replayed_after_restart_and_unknown_attempt_is_not_reissued(self):
        from eval.judge_live import Budget, LiveJudge
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'budget.sqlite3'; attempts = []
            def send(**kw):
                attempts.append(kw)
                return self.response()
            first = LiveJudge(Budget(path), send=send)(self.request())
            before = Budget(path).summary()
            second = LiveJudge(Budget(path), send=send)(self.request())
            self.assertEqual(len(attempts), 1)
            self.assertEqual(first, second)
            self.assertEqual(Budget(path).summary(), before)
            changed = self.request(); changed['run_id'] = 'unknown'
            Budget(path).reserve(600000, changed)
            with self.assertRaises(ValueError): LiveJudge(Budget(path), send=send)(changed)
            self.assertEqual(len(attempts), 1)

    def test_live_call_is_reserved_priced_and_has_no_tools_or_retry_path(self):
        from eval.judge_live import Budget, LiveJudge
        with TemporaryDirectory() as tmp:
            budget = Budget(Path(tmp) / 'budget.sqlite3'); sent = []
            def send(**request):
                self.assertGreater(budget.summary()['pending_usd'], 0)
                sent.append(request)
                return self.response()
            judge = LiveJudge(budget, send=send)
            response = judge(self.request())
            self.assertEqual(len(sent), 1)
            self.assertNotIn('tools', sent[0])
            self.assertEqual(sent[0]['max_completion_tokens'], 512)
            self.assertEqual(sent[0]['service_tier'], 'default')
            self.assertAlmostEqual(response.cost_usd, .0001345)
            self.assertEqual(response.usage.total_tokens, 1100)
            self.assertEqual(budget.summary()['pending_usd'], 0)
            self.assertGreaterEqual(budget.summary()['accounted_usd'], response.cost_usd)

    def test_failed_or_unpriced_call_keeps_its_hold_and_is_not_retried(self):
        from eval.judge_live import Budget, LiveJudge
        for fault in ('timeout', 'missing_usage', 'wrong_model', 'negative_tokens', 'inconsistent_total', 'zero_usage'):
            with self.subTest(fault=fault), TemporaryDirectory() as tmp:
                budget = Budget(Path(tmp) / 'budget.sqlite3'); attempts = []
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
                    LiveJudge(budget, send=send)(self.request())
                self.assertEqual(len(attempts), 1)
                self.assertGreater(budget.summary()['pending_usd'], 0)

    def test_exhausted_budget_or_changed_config_prevents_transport(self):
        from eval.judge_live import Budget, LiveJudge
        with TemporaryDirectory() as tmp:
            budget = Budget(Path(tmp) / 'budget.sqlite3'); attempts = []
            judge = LiveJudge(budget, send=lambda **kw: attempts.append(kw))
            request = self.request(); request['settings']['max_completion_tokens'] = 50000
            with self.assertRaises(ValueError): judge(request)
            budget.reserve(5_000_000, {})
            with self.assertRaises(ValueError): judge(self.request())
            self.assertEqual(attempts, [])

    def test_sdk_transport_disables_hidden_retries_and_uses_only_official_endpoint(self):
        from eval.judge_live import Budget, LiveJudge
        with TemporaryDirectory() as tmp, mock.patch.dict('os.environ', {'OPENAI_API_KEY': 'unit-test-key'}):
            with mock.patch('openai.OpenAI') as client:
                client.return_value.chat.completions.create.return_value.model_dump.return_value = self.response()
                response = LiveJudge(Budget(Path(tmp) / 'budget.sqlite3'))(self.request())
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
        from eval.judge_live import Budget, LiveJudge, main
        from tests.test_eval_judge_runner import JudgeRunnerTests
        case = JudgeRunnerTests(); case.setUp()
        calibration = case.calibration
        for row in calibration['records']: row['free'] = False
        with TemporaryDirectory() as tmp:
            packet = Path(tmp); budget = Budget(packet / 'budget.sqlite3')
            judge = LiveJudge(budget, send=lambda **kw: self.response())
            out = io.StringIO()
            with mock.patch('eval.judge_live.load_packet', return_value=calibration), \
                    mock.patch('eval.judge_live.Budget', return_value=budget), \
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
        from eval.judge_live import Budget, LiveJudge, main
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
            packet = Path(tmp); budget = Budget(packet / 'budget.sqlite3')
            judge = LiveJudge(budget, send=send); out = io.StringIO()
            with mock.patch('eval.judge_live.load_packet', return_value=calibration), \
                    mock.patch('eval.judge_live.Budget', return_value=budget), \
                    mock.patch('eval.judge_live.LiveJudge', return_value=judge), \
                    mock.patch('eval.judge_live.load_config', return_value={**case.config, 'model': 'gpt-6-luna', 'settings': self.request()['settings']}), contextlib.redirect_stdout(out):
                self.assertEqual(main(['--packet', str(packet)]), 0)
            report = json.loads(out.getvalue())
            self.assertEqual((report['validation']['tpr'], report['validation']['tnr']), (1, 1))
            self.assertTrue(report['validation']['usable'])
            self.assertTrue((packet / 'calibration.json').is_file())

    def test_default_ledger_requires_original_history_and_never_creates_a_new_budget(self):
        from eval.judge_live import Budget
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'missing.sqlite3'
            with mock.patch('eval.judge_live.LEDGER', path):
                with self.assertRaises(ValueError): Budget()
                self.assertFalse(path.exists())
                Budget(path)  # Explicit isolated test database is empty.
                with self.assertRaises(ValueError): Budget()

    def test_lost_ledger_after_open_does_not_reset_spending(self):
        from eval.judge_live import Budget
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'budget.sqlite3'; budget=Budget(path)
            path.unlink()
            with self.assertRaises(Exception): budget.reserve(1, {'run':'lost'})
            self.assertFalse(path.exists())
