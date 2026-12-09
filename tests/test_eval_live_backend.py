"""Paid-path tests use a temporary ledger and a fake provider transport only."""
import copy
from dataclasses import replace
from pathlib import Path
from unittest import mock

from eval.judge_live import Budget
from harness import runtime
from harness.client import BudgetExceeded
from harness.settings import load_settings
from tests.support import ScratchTest, fixed_run


class NoCallLiveBackend:
    free = False

    def __init__(self, settings):
        raise AssertionError('workflow must not construct a model client')


class LiveBackendTests(ScratchTest):
    def setUp(self):
        super().setUp()
        self.budget = Budget(self.tmp / 'budget.sqlite3')
        self.settings = load_settings()

    def response(self):
        return {'id': 'unit-test', 'object': 'chat.completion', 'created': 0,
                'model': 'gpt-4o-mini-2024-07-18', 'service_tier': 'default',
                'choices': [{'index': 0, 'finish_reason': 'tool_calls', 'message': {
                    'role': 'assistant', 'content': None, 'tool_calls': [{'id': 'call_1',
                    'type': 'function', 'function': {'name': 'query_sales',
                    'arguments': '{"period":"2026Q3"}'}}]}}],
                'usage': {'prompt_tokens': 1000, 'completion_tokens': 100, 'total_tokens': 1100,
                          'prompt_tokens_details': {'cached_tokens': 200}}}

    def call(self, backend):
        return backend.create(system='Read the scoped sales.',
                              messages=[{'role': 'user', 'content': 'Q3 please'}],
                              tools=[{'name': 'query_sales', 'description': 'Read',
                                      'input_schema': {'type': 'object', 'properties': {}}}])

    def test_workflow_without_calls_preserves_raw_model_identity(self):
        row = self.run_task('tasks/launch/04_workflow.yaml', 'no-call-live',
                            backend='tests.test_eval_live_backend:NoCallLiveBackend')
        self.assertEqual(row['model_calls'], 0)
        self.assertFalse(row['free'])
        self.assertIsNone(row['model'])

    def test_paid_calls_reserve_first_and_meter_independent_repetitions(self):
        from eval.live_backend import BudgetedBackend
        attempts = []
        def send(**request):
            self.assertEqual(self.budget.summary()['pending_usd'], .0528)
            attempts.append(copy.deepcopy(request))
            return self.response()
        for rid in ('first-run', 'second-run'):
            with fixed_run('tasks/standard_report_clean.yaml', rid):
                result = self.call(BudgetedBackend(self.settings, budget=self.budget, send=send))
                self.assertEqual(result[0][0]['input'], {'period': '2026Q3'})
                self.assertEqual(result[1], 'tool_use')
                self.assertEqual(result[3].cache_read_input_tokens, 200)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0]['tools'][0]['function']['name'], 'query_sales')
        self.assertEqual(self.budget.summary()['accounted_usd'], .000924)
        self.assertEqual(self.budget.summary()['pending_usd'], 0)

    def test_failed_or_unpriceable_attempt_keeps_hold_and_blocks_further_calls(self):
        from eval.live_backend import BudgetedBackend
        for fault in ('timeout', 'usage', 'model', 'tier', 'total', 'over_context', 'over_output', 'cache'):
            with self.subTest(fault=fault):
                budget = Budget(self.tmp / f'{fault}.sqlite3'); attempts = []
                def send(**request):
                    attempts.append(request)
                    if fault == 'timeout': raise TimeoutError('SECRET must not escape')
                    data = self.response()
                    if fault == 'usage': del data['usage']
                    if fault == 'model': data['model'] = 'gpt-4o-mini-unverified'
                    if fault == 'tier': data['service_tier'] = 'priority'
                    if fault == 'total': data['usage']['total_tokens'] = 0
                    if fault == 'over_context': data['usage'].update(prompt_tokens=128001, total_tokens=128101)
                    if fault == 'over_output': data['usage'].update(completion_tokens=8001, total_tokens=9001)
                    if fault == 'cache': data['usage']['prompt_tokens_details']['cached_tokens'] = 1001
                    return data
                with fixed_run('tasks/standard_report_clean.yaml', f'fault-{fault}'):
                    backend = BudgetedBackend(self.settings, budget=budget, send=send)
                    with self.assertRaises(BudgetExceeded) as err: self.call(backend)
                    self.assertNotIn('SECRET', str(err.exception))
                    with self.assertRaises(BudgetExceeded): self.call(backend)
                self.assertEqual(len(attempts), 1)
                self.assertEqual(Budget(budget.path).summary()['pending_usd'], .0528)

    def test_exhaustion_or_unapproved_settings_never_reaches_provider(self):
        from eval.live_backend import BudgetedBackend
        send = mock.Mock(side_effect=AssertionError('provider must not run'))
        for change in ({'model': 'other'}, {'base_url': 'https://elsewhere.example'},
                       {'fallbacks': 'default'}, {'effort': 'high'}, {'max_tokens': 20000}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                BudgetedBackend(replace(self.settings, **change), budget=self.budget, send=send)
        token = self.budget.reserve(4_999_999, {'earlier': True})
        self.budget.settle(token, 4_999_999, {})
        with fixed_run('tasks/standard_report_clean.yaml', 'exhausted'):
            with self.assertRaises(BudgetExceeded):
                self.call(BudgetedBackend(self.settings, budget=self.budget, send=send))
        self.assertEqual(send.call_count, 0)

    def test_sdk_cannot_retry_or_use_an_environment_endpoint(self):
        from eval.live_backend import BudgetedBackend
        with fixed_run('tasks/standard_report_clean.yaml', 'sdk'), \
                mock.patch.dict('os.environ', {'OPENAI_API_KEY': 'unit-test-key',
                                              'OPENAI_BASE_URL': 'https://elsewhere.example'}), \
                mock.patch('openai.OpenAI') as client:
            client.return_value.chat.completions.create.return_value.model_dump.return_value = self.response()
            self.call(BudgetedBackend(self.settings, budget=self.budget))
            self.assertEqual(client.call_args.kwargs['max_retries'], 0)
            self.assertEqual(client.call_args.kwargs['base_url'], 'https://api.openai.com/v1')
            self.assertEqual(client.return_value.chat.completions.create.call_count, 1)

    def test_ordinary_runner_cannot_construct_paid_evaluation_transport(self):
        from eval.live_backend import BudgetedBackend
        with mock.patch('openai.OpenAI') as client:
            with self.assertRaises(ValueError): BudgetedBackend(self.settings)
            client.assert_not_called()

    def test_admitted_transport_checks_frozen_prices_before_any_call(self):
        from eval.live_backend import BudgetedBackend, admitted_pilot
        from harness import ROOT
        import hashlib
        prices=self.tmp/'pricing.yaml'; prices.write_bytes((ROOT/'pricing.yaml').read_bytes())
        digest=hashlib.sha256(prices.read_bytes()).hexdigest()
        with admitted_pilot(self.budget,'fixed',prices,digest), \
                fixed_run('tasks/standard_report_clean.yaml','price-drift'), \
                mock.patch('openai.OpenAI') as client:
            backend=BudgetedBackend(self.settings)
            prices.write_text(prices.read_text().replace('input: 0.15','input: 0.01'))
            with self.assertRaises(ValueError): self.call(backend)
            client.assert_not_called()
        self.assertEqual(self.budget.summary()['accounted_usd'],0)
