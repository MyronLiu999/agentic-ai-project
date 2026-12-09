import contextlib
import io
import json
from unittest import mock

from eval.judge_live import Budget
from harness.paths import STATE_ENV
from tests.support import ScratchTest


class PilotLiveTests(ScratchTest):
    def setUp(self):
        super().setUp()
        self.protocol = mock.patch('eval.pilot_live.committed_protocol').start()
        self.addCleanup(mock.patch.stopall)

    def test_dirty_source_stops_before_budget_or_provider(self):
        from eval.pilot_live import main
        with mock.patch('eval.pilot_live.records.source', return_value={'commit': 'a'*40, 'dirty': True}), \
                mock.patch('eval.pilot_live.Budget') as budget, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(['--arm', 'dirty-pilot']), 2)
            budget.assert_not_called()
        self.assertFalse((self.tmp/'results'/'dirty-pilot').exists())

    def test_pending_cost_stops_before_creating_results_or_running_tasks(self):
        from eval.pilot_live import main
        budget = Budget(self.tmp/'budget.sqlite3'); budget.reserve(100, {'uncertain': True})
        with mock.patch('eval.pilot_live.records.source', return_value={'commit': 'a'*40, 'dirty': False}), \
                mock.patch('eval.pilot_live.Budget', return_value=budget), \
                mock.patch('eval.pilot_live.runner.run_one') as run, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(['--arm', 'pending-pilot']), 2)
            run.assert_not_called()
        self.assertFalse((self.tmp/'results'/'pending-pilot').exists())

    def test_pilot_preserves_existing_evidence(self):
        from eval.pilot_live import main
        folder=self.tmp/'results'/'existing-pilot'; folder.mkdir(parents=True)
        saved=folder/'evaluation.json'; saved.write_text('{"earlier":true}')
        with mock.patch('eval.pilot_live.records.source', return_value={'commit': 'a'*40, 'dirty': False}), \
                mock.patch('eval.pilot_live.Budget', return_value=Budget(self.tmp/'budget.sqlite3')), \
                mock.patch('eval.pilot_live.runner.run_one') as run, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(['--arm', 'existing-pilot']), 2)
            run.assert_not_called()
        self.assertEqual(saved.read_text(), '{"earlier":true}')

    def test_a_protocol_pinned_to_another_manifest_stops_before_any_run(self):
        from eval.pilot_live import main
        import yaml
        from harness import ROOT
        frozen = yaml.safe_load((ROOT/'eval/thresholds/pilot.yaml').read_text())
        other = dict(frozen, manifest_sha256='0'*64)
        real_load = yaml.safe_load
        with mock.patch('eval.pilot_live.records.source', return_value={'commit': 'a'*40, 'dirty': False}), \
                mock.patch('eval.pilot_live.yaml.safe_load',
                           side_effect=lambda text, *a, **k: other if text == (ROOT/'eval/thresholds/pilot.yaml').read_text()
                           else real_load(text, *a, **k)), \
                mock.patch('eval.pilot_live.runner.run_one') as run, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(['--arm', 'pinned-pilot']), 2)
            run.assert_not_called()
        self.assertFalse((self.tmp/'results'/'pinned-pilot').exists())

    def test_first_uncertain_call_stops_sweeps_and_restores_state_path(self):
        from eval.pilot_live import main
        import hashlib, os, yaml
        from harness import ROOT
        from eval.manifest import load_manifest
        # The committed protocol pins the manifest and config of the pilot's build. This test is about stopping on an
        # uncertain call, so give it a protocol pinned to the tree it runs on (the pinning gate: test_a_protocol_pinned_to_another_manifest_stops_before_any_run).
        frozen = yaml.safe_load((ROOT/'eval/thresholds/pilot.yaml').read_text())
        here = dict(frozen, manifest_sha256=load_manifest(ROOT/'eval/golden/v1/manifest.yaml', ROOT)['sha256'],
                    configuration_sha256={f: hashlib.sha256((ROOT/f).read_bytes()).hexdigest()
                                          for f in ('settings.yaml', 'switches.yaml', 'pricing.yaml')})
        real_load = yaml.safe_load
        mock.patch('eval.pilot_live.yaml.safe_load',
                   side_effect=lambda text, *a, **k: here if text == (ROOT/'eval/thresholds/pilot.yaml').read_text()
                   else real_load(text, *a, **k)).start()
        budget=Budget(self.tmp/'budget.sqlite3'); original=os.environ[STATE_ENV]
        def uncertain(*args, **kwargs):
            budget.reserve(100, {'lost': True})
            return {'run_id': 'failed-run', 'task': args[0]['id'], 'sweep': 1,
                    'passed': False, 'outcome': 'crashed'}
        with mock.patch('eval.pilot_live.records.source', return_value={'commit': 'a'*40, 'dirty': False}), \
                mock.patch('eval.pilot_live.Budget', return_value=budget), \
                mock.patch('eval.pilot_live.runner.run_one', side_effect=uncertain) as run, \
                contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--arm', 'uncertain-pilot']), 2)
            self.assertEqual(run.call_count, 1)
        self.assertEqual(os.environ[STATE_ENV], original)
        receipt=json.loads((self.tmp/'results'/'uncertain-pilot'/'evaluation.json').read_text())
        self.assertIs(receipt['synthetic'], False)
        self.assertEqual(receipt['k'], 3)

    def test_generic_runner_cannot_resume_even_an_empty_paid_pilot_receipt(self):
        from run import main
        folder=self.tmp/'results'/'empty-pilot'; folder.mkdir(parents=True)
        (folder/'evaluation.json').write_text('{"synthetic":false}')
        with mock.patch('run.run_arm') as run, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(['--arm','empty-pilot']),2)
            run.assert_not_called()

    def test_uncommitted_protocol_or_threshold_edits_are_rejected(self):
        from eval.pilot_live import committed_protocol
        mock.patch.stopall()  # Exercise the real byte comparison.
        from eval.pilot_live import committed_protocol
        from pathlib import Path
        import subprocess
        folder=self.tmp/'eval/thresholds'; folder.mkdir(parents=True)
        for name in ('pilot.yaml','acceptance.yaml'): (folder/name).write_bytes(b'published')
        def saved(*args, **kwargs): return subprocess.CompletedProcess(args[0],0,stdout=b'published')
        with mock.patch('eval.pilot_live.subprocess.run',side_effect=saved):
            committed_protocol(self.tmp,'a'*40)
            for name in ('pilot.yaml','acceptance.yaml'):
                (folder/name).write_bytes(b'changed')
                with self.assertRaises(ValueError): committed_protocol(self.tmp,'a'*40)
                (folder/name).write_bytes(b'published')

    def test_completed_but_capped_run_stops_before_the_next_task(self):
        from eval.pilot_live import _run_sweeps, CAP_REASONS
        from harness import ROOT
        source={'commit':'a'*40,'dirty':False}
        budget=Budget(self.tmp/'budget.sqlite3')
        for reason in CAP_REASONS:
            with mock.patch('eval.pilot_live.records.source',return_value=source), \
                    mock.patch('eval.pilot_live.runner.run_one',return_value={
                        'run_id':'cap','passed':False,'outcome':'completed','end_reasons':[reason]}) as run, \
                    contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(ValueError):
                    _run_sweeps([{'id':'task'}]*5,'cap',ROOT,source,budget,.0528,{},self.tmp)
                self.assertEqual(run.call_count,1)

    def test_last_complete_run_does_not_require_funds_for_a_sixteenth_run(self):
        from eval.pilot_live import _run_sweeps
        from harness import ROOT
        source={'commit':'a'*40,'dirty':False}
        budget=Budget(self.tmp/'budget.sqlite3'); count=0
        def run(*args,**kwargs):
            nonlocal count
            count+=1
            if count==15:
                token=budget.reserve(5_000_000,{'run':'last'}); budget.settle(token,5_000_000,{})
            return {'run_id':str(count),'passed':True,'outcome':'completed','end_reasons':['done']}
        with mock.patch('eval.pilot_live.records.source',return_value=source), \
                mock.patch('eval.pilot_live.runner.run_one',side_effect=run), \
                contextlib.redirect_stderr(io.StringIO()):
            _run_sweeps([{'id':'task'}]*5,'last',ROOT,source,budget,.0528,{},self.tmp)
        self.assertEqual(count,15)
