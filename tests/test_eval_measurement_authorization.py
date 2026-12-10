"""Paid-path accounting and pinned-model checks; provider transport is fake."""
from dataclasses import replace
import os
from pathlib import Path
from unittest import mock

from eval.live_backend import LiveBackend
from harness.client import BudgetExceeded
from harness.settings import load_settings
from tests.support import ScratchTest, fixed_run


class MeasurementAuthorizationTests(ScratchTest):


    def test_verified_candidate_preserves_usage_and_rejects_wrong_snapshot(self):
        settings = replace(load_settings(), model='gpt-4o-2024-11-20')
        response = {'model':'gpt-4o-2024-11-20', 'service_tier':'default',
                    'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':'Done.'}}],
                    'usage':{'prompt_tokens':1000,'completion_tokens':100,'total_tokens':1100,
                             'prompt_tokens_details':{'cached_tokens':200}}}
        def send(**params):
            self.assertEqual(params['model'], 'gpt-4o-2024-11-20')
            return response
        with fixed_run('tasks/standard_report_clean.yaml', 'candidate-model'):
            backend = LiveBackend(settings,  send=send)
            result = backend.create(system='Task',messages=[{'role':'user','content':'Do it'}],tools=[])
        self.assertEqual(result[2], 'gpt-4o-2024-11-20')
        response['model']='gpt-4o-2024-08-06'
        with fixed_run('tasks/standard_report_clean.yaml', 'wrong-model'):
            with self.assertRaises(BudgetExceeded):
                LiveBackend(settings,send=send).create(system='Task',messages=[],tools=[])

    def test_pinned_current_model_uses_existing_price_row(self):
        settings=replace(load_settings(),model='gpt-4o-mini-2024-07-18')
        backend=LiveBackend(settings)
        self.assertEqual(backend.served_models, {'gpt-4o-mini-2024-07-18'})
