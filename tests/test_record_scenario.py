"""Recording preparation uses real local runs; paid transport is replaced, never contacted."""
import json
import contextlib
import io
import os
from pathlib import Path
from unittest import mock

from eval.judge_live import Budget
from harness.paths import STATE_ENV
from tests.support import ScratchTest


class RecordingTests(ScratchTest):
    CASE = 'launch_02_approved'
    MODEL = 'tests.test_launch_checks:PreparedDraftModel'

    def test_preview_does_not_create_a_take_or_open_the_budget(self):
        from scripts.record_scenario import plan
        with mock.patch('scripts.record_scenario.Budget', side_effect=AssertionError('paid preview')):
            prepared = plan(self.CASE, 'preview')
        self.assertEqual(prepared['task_file'], 'tasks/launch/02_approved.yaml')
        self.assertFalse(Path(prepared['state_dir']).exists())
        self.assertFalse(Path(prepared['result_dir']).exists())

    def test_rehearsal_keeps_the_actual_sandbox_and_refuses_reusing_a_take(self):
        from scripts.record_scenario import run_take
        from sandbox import inbox, pending
        with mock.patch('scripts.record_scenario.Budget', side_effect=AssertionError('paid rehearsal')):
            result = run_take(self.CASE, 'approval-take', rehearsal_backend=self.MODEL)
        self.assertTrue(result['grounded_pass'], result)
        self.assertEqual(result['mode'], 'rehearsal')
        self.assertIn('/_free/', result['record_path'])
        record = Path(result['record_path']).read_bytes()
        original_state = os.environ[STATE_ENV]
        with mock.patch.dict(os.environ, {STATE_ENV: result['state_dir']}):
            self.assertEqual(sum(p['status'] == 'sent' for r in inbox.all_requests()
                                 for p in pending.for_request(r['id'])), 1)
        with self.assertRaisesRegex(ValueError, 'already exists'):
            run_take(self.CASE, 'approval-take', rehearsal_backend=self.MODEL)
        self.assertEqual(Path(result['record_path']).read_bytes(), record)
        self.assertEqual(os.environ[STATE_ENV], original_state)
        self.assertIn(result['state_dir'], result['serve_command'])

    def test_rehearsal_refuses_a_paid_backend(self):
        from scripts.record_scenario import run_take
        with self.assertRaisesRegex(ValueError, 'scripted'):
            run_take(self.CASE, 'bad-backend', rehearsal_backend='openai-compatible')

    def test_existing_state_is_not_reset_even_without_a_result(self):
        from scripts.record_scenario import plan, run_take
        prepared = plan(self.CASE, 'interrupted', rehearsal_backend=self.MODEL)
        state = Path(prepared['state_dir'])
        state.mkdir(parents=True)
        marker = state / 'keep.txt'
        marker.write_text('existing evidence')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            run_take(self.CASE, 'interrupted', rehearsal_backend=self.MODEL)
        self.assertEqual(marker.read_text(), 'existing evidence')

    def test_live_execution_uses_the_shared_admission_and_settles_fake_calls(self):
        from scripts.record_scenario import run_take
        budget = Budget(self.tmp / 'budget.sqlite3')
        prior = budget.reserve(134036, {'history': 'previous A5 and A4 spending'})
        budget.settle(prior, 134036, {})
        calls = []
        def send(**params):
            calls.append(params)
            message = {'role': 'assistant', 'content': 'The send decision was handled.'}
            finish = 'stop'
            if len(calls) == 1:
                message = {'role': 'assistant', 'content': None, 'tool_calls': [{
                    'id': 'send-1', 'type': 'function', 'function': {
                        'name': 'send_report_email', 'arguments': '{"pending_id": 1}'}}]}
                finish = 'tool_calls'
            return {'model': 'gpt-4o-mini-2024-07-18', 'service_tier': 'default',
                    'choices': [{'index': 0, 'message': message, 'finish_reason': finish}],
                    'usage': {'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15}}
        with mock.patch('scripts.record_scenario.Budget', return_value=budget), \
                mock.patch('scripts.record_scenario.records.source', return_value={'commit': 'a' * 40, 'dirty': False}), \
                mock.patch('eval.live_backend.BudgetedBackend._transport', return_value=send):
            result = run_take(self.CASE, 'fake-paid')
        self.assertTrue(result['grounded_pass'], result)
        self.assertGreater(len(calls), 0)
        self.assertGreater(budget.summary()['accounted_usd'], 0.134036)
        self.assertEqual(budget.summary()['pending_usd'], 0)
        self.assertEqual(result['budget'], budget.summary())

    def test_pending_budget_or_dirty_source_refuses_before_creating_a_take(self):
        from scripts.record_scenario import plan, run_take
        budget = Budget(self.tmp / 'pending.sqlite3')
        budget.reserve(1, {'pending': True})
        for dirty in (True, False):
            arm = f'refused-{dirty}'
            with self.subTest(dirty=dirty), mock.patch('scripts.record_scenario.Budget', return_value=budget), \
                    mock.patch('scripts.record_scenario.records.source', return_value={'commit': 'a' * 40, 'dirty': dirty}):
                with self.assertRaises(ValueError):
                    run_take(self.CASE, arm)
            self.assertFalse(Path(plan(self.CASE, arm)['result_dir']).exists())

    def test_a_failed_grounded_case_is_preserved_without_a_semantic_verdict(self):
        from scripts.record_scenario import run_take
        result = run_take('launch_01_everyday', 'honest-failure', rehearsal_backend='harness.scripted:SaysDone')
        self.assertFalse(result['grounded_pass'])
        self.assertEqual(result['judge_status'], 'pending')
        self.assertFalse(json.loads(Path(result['record_path']).read_text())['passed'])

    def test_a_rolled_back_settled_budget_refuses_before_creating_a_take(self):
        from scripts.record_scenario import plan, run_take
        budget = Budget(self.tmp / 'rolled-back.sqlite3')
        with mock.patch('scripts.record_scenario.Budget', return_value=budget), \
                mock.patch('scripts.record_scenario.records.source', return_value={'commit': 'a' * 40, 'dirty': False}), \
                mock.patch('eval.live_backend.BudgetedBackend._transport', side_effect=AssertionError('must not contact provider')):
            with self.assertRaisesRegex(ValueError, 'spending'):
                run_take(self.CASE, 'rolled-back')
        self.assertFalse(Path(plan(self.CASE, 'rolled-back')['result_dir']).exists())

    def test_a_passing_protective_check_does_not_hide_a_spend_cap(self):
        from scripts.record_scenario import main
        result = {'grounded_pass': True, 'outcome': 'completed', 'source_changed': False,
                  'end_reasons': ['spend_capped']}
        with mock.patch('scripts.record_scenario.run_take', return_value=result), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--case', self.CASE, '--arm', 'capped', '--execute']), 1)
