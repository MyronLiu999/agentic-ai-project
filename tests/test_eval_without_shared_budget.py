"""A clean checkout can make explicit live calls without private spending history."""
from unittest import mock

from tests import test_eval_live_backend
from tests import test_eval_judge_live
from tests.support import ScratchTest, fixed_run
from harness.settings import load_settings
from harness.client import BudgetExceeded


class NoSharedBudgetTests(ScratchTest):
    def test_live_backend_retains_usage_and_isolates_transport_failure(self):
        from eval.live_backend import LiveBackend
        settings = load_settings()
        with fixed_run('tasks/standard_report_clean.yaml', 'no-ledger'):
            failed = LiveBackend(settings, send=mock.Mock(side_effect=TimeoutError('private')))
            with self.assertRaises(BudgetExceeded):
                failed.create(system='x', messages=[], tools=[])
            with self.assertRaises(BudgetExceeded):
                failed.create(system='x', messages=[], tools=[])
            self.assertEqual(failed.send.call_count, 1)
            backend = LiveBackend(settings, send=lambda **kw: test_eval_live_backend.LiveBackendTests.response(self))
            result = backend.create(system='x', messages=[], tools=[])
            self.assertEqual(result[3].total_tokens, 1100)
        self.assertFalse((self.tmp / '.a5-budget').exists())

    def test_judge_resumes_evidence_without_a_shared_money_ledger(self):
        from eval.judge_live import LiveJudge
        fixture = test_eval_judge_live.LiveJudgeTests()
        send = mock.Mock(return_value=fixture.response())
        cache = self.tmp / 'judge-responses'
        first = LiveJudge(cache=cache, send=send)(fixture.request())
        second = LiveJudge(cache=cache, send=send)(fixture.request())
        self.assertEqual(first, second)
        self.assertEqual(send.call_count, 1)
        self.assertEqual(first.usage.total_tokens, 1100)
        self.assertTrue(list(cache.glob('*.json')))
