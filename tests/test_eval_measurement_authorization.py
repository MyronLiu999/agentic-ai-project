"""Paid-path accounting and pinned-model checks; provider transport is fake."""
from dataclasses import replace
import os
from pathlib import Path
from unittest import mock

from eval.judge_live import Budget
from eval.live_backend import BudgetedBackend
from harness.client import BudgetExceeded
from harness.settings import load_settings
from tests.support import ScratchTest, fixed_run


class MeasurementAuthorizationTests(ScratchTest):
    def test_renewed_limit_preserves_existing_spending_and_pending_holds(self):
        path = self.tmp / 'budget.sqlite3'
        old = Budget(path)
        token = old.reserve(4_000_000, {'old': True})
        old.settle(token, 4_000_000, {})
        with mock.patch.dict(os.environ, {'PROJECT_EVAL_BUDGET_USD': '10'}):
            renewed = Budget(path)
            token = renewed.reserve(6_000_000, {'new': True})
            self.assertEqual(renewed.summary()['accounted_usd'], 10)
            with self.assertRaises(ValueError): renewed.reserve(1, {'blocked': True})
            renewed.settle(token, 1_000_000, {})
            self.assertEqual(Budget(path).summary()['accounted_usd'], 5)
            self.assertEqual(Budget(path).summary()['remaining_usd'], 5)
        with self.assertRaises(ValueError): Budget(path).reserve(1, {'old-limit': True})

    def test_invalid_renewed_limit_refuses_before_creating_a_ledger(self):
        for value in ('nan', 'inf', '-1', '0', '0.0000001', 'unlimited'):
            with self.subTest(value=value), mock.patch.dict(os.environ, {'PROJECT_EVAL_BUDGET_USD': value}):
                path = self.tmp / f'{value}.sqlite3'
                with self.assertRaises(ValueError): Budget(path)
                self.assertFalse(path.exists())

    def test_verified_candidate_is_priced_and_wrong_snapshot_keeps_its_reservation(self):
        settings = replace(load_settings(), model='gpt-4o-2024-11-20')
        budget = Budget(self.tmp / 'candidate.sqlite3')
        response = {'model':'gpt-4o-2024-11-20', 'service_tier':'default',
                    'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':'Done.'}}],
                    'usage':{'prompt_tokens':1000,'completion_tokens':100,'total_tokens':1100,
                             'prompt_tokens_details':{'cached_tokens':200}}}
        def send(**params):
            self.assertEqual(params['model'], 'gpt-4o-2024-11-20')
            self.assertEqual(budget.summary()['pending_usd'], .88)
            return response
        with fixed_run('tasks/standard_report_clean.yaml', 'candidate-model'):
            backend = BudgetedBackend(settings, budget=budget, send=send)
            result = backend.create(system='Task',messages=[{'role':'user','content':'Do it'}],tools=[])
        self.assertEqual(result[2], 'gpt-4o-2024-11-20')
        self.assertEqual(budget.summary()['accounted_usd'], .0077)
        response['model']='gpt-4o-2024-08-06'
        with fixed_run('tasks/standard_report_clean.yaml', 'wrong-model'):
            with self.assertRaises(BudgetExceeded):
                BudgetedBackend(settings,budget=budget,send=send).create(system='Task',messages=[],tools=[])
        self.assertEqual(budget.summary()['pending_usd'], .88)

    def test_pinned_current_model_uses_existing_price_row(self):
        settings=replace(load_settings(),model='gpt-4o-mini-2024-07-18')
        backend=BudgetedBackend(settings,budget=Budget(self.tmp/'current.sqlite3'))
        self.assertEqual(backend.charge(1000,100),462)
