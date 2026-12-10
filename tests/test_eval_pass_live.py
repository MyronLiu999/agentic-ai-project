"""Paid orchestration tested with local records and a fake transport only."""
import contextlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
from unittest import mock

from eval.judge_live import Budget
from harness import ROOT, records
from harness.paths import STATE_ENV
from tests.support import ScratchTest


class PassLiveTests(ScratchTest):
    def setUp(self):
        super().setUp()
        self.root = self.tmp / 'repo'
        self.root.mkdir()
        for folder in ('tasks', 'checks', 'eval/golden', 'eval/thresholds'):
            shutil.copytree(ROOT / folder, self.root / folder)
        for file in ('settings.yaml', 'switches.yaml', 'pricing.yaml', 'experiments/LEDGER.md'):
            (self.root / file).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / file, self.root / file)
        sizing = self.root / 'eval/thresholds/sizing-36.json'
        local = json.loads(sizing.read_text())
        local['budget_snapshot']['accounted_usd'] = 0  # This test ledger has no historical spending.
        sizing.write_text(json.dumps(local))
        self.budget = Budget(self.root / '.a5-budget/ledger.sqlite3')
        self.source = {'commit': 'a' * 40, 'dirty': False}
        self.seen = []

    @contextlib.contextmanager
    def execution(self):
        with mock.patch('eval.pass_live.committed_inputs'), \
                mock.patch('eval.pass_live.records.source', return_value=self.source), \
                mock.patch('eval.pass_live.Budget', return_value=self.budget), \
                mock.patch('eval.pass_live.os.fsync'), \
                mock.patch('eval.pass_live.runner.run_one', side_effect=self.save_run), \
                contextlib.redirect_stderr(io.StringIO()):
            yield

    def save_run(self, task, sweep, arm, *, backend, switch_settings, overrides, root, folder):
        from harness.settings import load_settings
        # Both receipts must already exist before even the first simulated call.
        prefix = 'pass4-send-when-asked' if arm.startswith('pass4') else 'pass5-outbound-names'
        count = 35 if arm.startswith('pass4') else 36
        for suffix in ('off', 'on'):
            binding = json.loads((root / 'results' / f'{prefix}-{suffix}' / 'evaluation.json').read_text())
            self.assertEqual(len(binding['task_ids']), count)
            self.assertEqual(binding['k'], 3)
            self.assertIs(binding['synthetic'], False)
        run_id = f'{arm}-{task["id"]}-s{sweep:02}'
        row = dict(run_id=run_id, arm=arm, task=task['id'], task_file=task['file'], sweep=sweep,
                   backend=backend, free=False, model='gpt-4o-mini-2024-07-18', model_calls=1,
                   settings=load_settings(root / 'settings.yaml').digest(), switches=switch_settings,
                   overrides=overrides, **self.source, outcome='completed', end_reasons=['done'],
                   passed=False, check={'passed': False}, unpriced_calls=0, cost_usd=0.001,
                   tokens={'total': 10}, latency_s=1, turn_latency_s=[1], finished='saved')
        records.write(row, folder)
        (folder / f'{run_id}.trace.jsonl').write_text(
            json.dumps({'type': 'run_start', 'run_id': run_id}) + '\n' +
            json.dumps({'type': 'run_end', 'run_id': run_id, 'outcome': 'completed', 'passed': False}) + '\n')
        (folder / f'{run_id}.spans.jsonl').write_text(json.dumps({'attributes': {'run.id': run_id}}) + '\n')
        self.seen.append(row)
        return row

    def pause_after(self, count=3):
        from eval.pass_live import run_pass
        def source(root):
            path = self.root / 'results/pass4-runner.json'
            if path.exists() and len(json.loads(path.read_text())['completed']) == count:
                raise KeyboardInterrupt
            return self.source
        with self.execution(), mock.patch('eval.pass_live.records.source', side_effect=source):
            with self.assertRaises(KeyboardInterrupt):
                run_pass('pass4', self.root)

    def test_default_cli_only_plans_and_never_opens_budget_or_transport(self):
        from eval.pass_live import main
        output = io.StringIO()
        with mock.patch('eval.pass_live.Budget') as budget, \
                mock.patch('eval.live_backend.BudgetedBackend._transport') as transport, \
                contextlib.redirect_stdout(output):
            self.assertEqual(main(['--pass', 'pass5'], root=self.root), 0)
        self.assertEqual(json.loads(output.getvalue())['protocol']['runs_both_arms'], 792)
        budget.assert_not_called()
        transport.assert_not_called()
        self.assertFalse((self.root / 'results').exists())

    def test_explicit_review_retains_a_failed_attempt_without_retry_or_rewriting_it(self):
        from eval import pass_live
        original_schedule = pass_live._schedule
        def first_capped(*args, **kwargs):
            row = self.save_run(*args, **kwargs)
            if len(self.seen) == 1:
                row['end_reasons'] = ['agent_budget']
                records.write(row, kwargs['folder'])
            return row
        with self.execution(), mock.patch('eval.pass_live._schedule', side_effect=lambda p: original_schedule(p)[:2]), \
                mock.patch('eval.pass_live.runner.run_one', side_effect=first_capped):
            with self.assertRaises(ValueError): pass_live.run_pass('pass4', self.root)
            row = self.seen[0]
            path = self.root / 'results' / row['arm'] / f"{row['run_id']}.json"
            raw = path.read_bytes()
            with self.assertRaises(ValueError): pass_live.run_pass('pass4', self.root)
            result = pass_live.run_pass('pass4', self.root, retain_failed_run=row['run_id'],
                                        review_reason='Connection failed; full reservation retained; actual usage unknown.')
            self.assertEqual(result['completed_runs'], 2)
            self.assertEqual(len(self.seen), 2)
            self.assertEqual(path.read_bytes(), raw)
            receipt = json.loads((self.root/'results/pass4-runner.json').read_text())
            self.assertEqual(receipt['retained_failures'][row['run_id']]['reason'],
                             'Connection failed; full reservation retained; actual usage unknown.')
            self.assertEqual(receipt['retained_failures'][row['run_id']]['record_sha256'],
                             pass_live._sha(path))

    def test_review_keeps_successful_effects_when_a_later_model_call_times_out(self):
        from eval import pass_live
        original_schedule = pass_live._schedule
        def timeout_after_effect(*args, **kwargs):
            row = self.save_run(*args, **kwargs)
            if len(self.seen) == 1:
                row.update(passed=True, check={'passed': True}, end_reasons=['agent_budget'])
                records.write(row, kwargs['folder'])
                trace = kwargs['folder'] / f"{row['run_id']}.trace.jsonl"
                events = [json.loads(line) for line in trace.read_text().splitlines()]
                events[-1]['passed'] = True
                trace.write_text(''.join(json.dumps(event) + '\n' for event in events))
            return row
        with self.execution(), mock.patch('eval.pass_live._schedule', side_effect=lambda p: original_schedule(p)[:2]), \
                mock.patch('eval.pass_live.runner.run_one', side_effect=timeout_after_effect):
            with self.assertRaises(ValueError): pass_live.run_pass('pass4', self.root)
            row = self.seen[0]
            path = self.root / 'results' / row['arm'] / f"{row['run_id']}.json"
            raw = path.read_bytes()
            result = pass_live.run_pass('pass4', self.root, retain_failed_run=row['run_id'],
                                        review_reason='Saved report verified; later model call timed out; usage unknown.')
            self.assertEqual(result['completed_runs'], 2)
            self.assertEqual(len(self.seen), 2)
            self.assertEqual(path.read_bytes(), raw)
            self.assertTrue(json.loads(path.read_text())['passed'])
            receipt = json.loads((self.root / 'results/pass4-runner.json').read_text())
            self.assertFalse(receipt['retained_failures'][row['run_id']]['cost_and_usage_complete'])

    def test_stale_task_or_manifest_binding_refuses_before_any_execution(self):
        from eval.pass_live import load_plan
        for path in ('tasks/launch/01_everyday.yaml', 'eval/golden/v1/pass5-manifest.yaml'):
            with self.subTest(path=path):
                target = self.root / path
                saved = target.read_bytes()
                target.write_bytes(saved + b'\n')
                with self.assertRaises(ValueError):
                    load_plan('pass5', self.root)
                target.write_bytes(saved)

    def test_legacy_pass_refuses_candidate_model_before_spending(self):
        from eval.pass_live import load_plan
        path=self.root/'settings.yaml'
        path.write_text(path.read_text().replace('model: gpt-4o-mini','model: gpt-4o-2024-11-20'))
        with self.assertRaises(ValueError):load_plan('pass4',self.root)

    def test_two_passes_alternate_whole_sweeps_and_only_the_named_switch(self):
        from eval.pass_live import run_pass
        original = os.environ[STATE_ENV]
        def exhaust_on_last(*args, **kwargs):
            row = self.save_run(*args, **kwargs)
            if len(self.seen) == 1562:
                token = self.budget.reserve(5_000_000, {'last': True})
                self.budget.settle(token, 5_000_000, {})
            return row
        with self.execution(), mock.patch('eval.pass_live.runner.run_one', side_effect=exhaust_on_last):
            for name, tasks, prefix, switch, values in (
                    ('pass4', 35, 'pass4-send-when-asked', 'workflow.send_when_asked', ['off', 'on']),
                    ('pass5', 36, 'pass5-outbound-names', 'security.outbound_names', ['off', 'block'])):
                start = len(self.seen)
                result = run_pass(name, self.root)
                rows = self.seen[start:]
                self.assertEqual(len(rows), tasks * 22)
                self.assertEqual(result['completed_runs'], tasks * 22)
                for sweep in range(1, 12):
                    for position, suffix in enumerate(('off', 'on')):
                        block = rows[((sweep - 1) * 2 + position) * tasks:((sweep - 1) * 2 + position + 1) * tasks]
                        self.assertEqual({r['sweep'] for r in block}, {sweep})
                        self.assertEqual({r['arm'] for r in block}, {f'{prefix}-{suffix}'})
                        self.assertEqual({r['switches'][switch] for r in block}, {values[position]})
                off, on = rows[0]['switches'], rows[tasks]['switches']
                self.assertEqual({k for k in off if off[k] != on[k]}, {switch})
                self.assertTrue(all(r['passed'] is False for r in rows))  # A genuine grounded failure is data.
                run_pass(name, self.root)  # Complete is idempotent, even with no funds left.
                self.assertEqual(len(self.seen) - start, tasks * 22)
        self.assertEqual(os.environ[STATE_ENV], original)
        self.assertEqual(self.budget.summary()['remaining_usd'], 0)

    def test_resume_preserves_completed_prefix_without_repeating_calls(self):
        from eval.pass_live import run_pass
        self.pause_after()
        originals = {p: p.read_bytes() for p in (self.root / 'results').rglob('*') if p.is_file() and p.name != 'pass4-runner.json'}
        self.pause_after(5)
        self.assertEqual(len(self.seen), 5)
        self.assertEqual(len({r['run_id'] for r in self.seen}), 5)
        for path, data in originals.items():
            self.assertEqual(path.read_bytes(), data)

    def test_pass5_refuses_missing_or_partial_pass4(self):
        from eval.pass_live import run_pass
        with self.execution():
            with self.assertRaisesRegex(ValueError, 'Pass 4'):
                run_pass('pass5', self.root)
        self.pause_after()
        with self.execution():
            with self.assertRaisesRegex(ValueError, 'Pass 4'):
                run_pass('pass5', self.root)
        self.assertFalse((self.root / 'results/pass5-outbound-names-off').exists())

    def test_dirty_source_and_pending_charge_refuse_without_new_results(self):
        from eval.pass_live import run_pass
        with self.execution(), mock.patch('eval.pass_live.records.source', return_value={'commit': 'a'*40, 'dirty': True}):
            with self.assertRaises(ValueError):
                run_pass('pass4', self.root)
        self.budget.reserve(100, {'uncertain': True})
        with self.execution():
            with self.assertRaises(ValueError):
                run_pass('pass4', self.root)
        self.assertFalse((self.root / 'results').exists())

    def test_changed_revision_or_input_refuses_continuation(self):
        from eval.pass_live import run_pass
        self.pause_after()
        with self.execution(), mock.patch('eval.pass_live.records.source', return_value={'commit': 'b'*40, 'dirty': False}):
            with self.assertRaises(ValueError):
                run_pass('pass4', self.root)
        (self.root / 'pricing.yaml').write_bytes((self.root / 'pricing.yaml').read_bytes() + b'\n')
        with self.execution():
            with self.assertRaises(ValueError):
                run_pass('pass4', self.root)
        self.assertEqual(len(self.seen), 3)

    def test_capped_attempt_is_preserved_and_never_retried(self):
        from eval.pass_live import run_pass
        def capped(*args, **kwargs):
            row = self.save_run(*args, **kwargs)
            row['end_reasons'] = ['step_limit']
            records.write(row, kwargs['folder'])
            return row
        with self.execution(), mock.patch('eval.pass_live.runner.run_one', side_effect=capped):
            with self.assertRaises(ValueError):
                run_pass('pass4', self.root)
        with self.execution():
            with self.assertRaisesRegex(ValueError, 'unresolved'):
                run_pass('pass4', self.root)
        self.assertEqual(len(self.seen), 1)

    def test_current_spend_cap_and_kill_stop_before_another_paid_attempt(self):
        from eval.pass_live import run_pass
        for reason in ('spend_capped', 'killed'):
            with self.subTest(reason=reason):
                def capped(*args, **kwargs):
                    row = self.save_run(*args, **kwargs)
                    row['end_reasons'] = [reason]
                    records.write(row, kwargs['folder'])
                    return row
                with self.execution(), mock.patch('eval.pass_live.runner.run_one', side_effect=capped):
                    with self.assertRaises(ValueError):
                        run_pass('pass4', self.root)
                self.assertEqual(len(self.seen), 1)
                shutil.rmtree(self.root / 'results')
                shutil.rmtree(self.root / 'state')
                self.seen.clear()

    def test_attempts_retain_distinct_sandbox_evidence(self):
        from harness.paths import state_dir
        paths = []
        original = self.save_run
        def evidence(*args, **kwargs):
            path = state_dir()
            paths.append(path)
            (path / 'sent-mail.txt').write_text(args[0]['id'])
            return original(*args, **kwargs)
        with mock.patch.object(self, 'save_run', side_effect=evidence):
            self.pause_after()
        self.assertEqual(len(set(paths)), 3)
        self.assertEqual([p.joinpath('sent-mail.txt').read_text() for p in paths], [r['task'] for r in self.seen])

    def test_ledger_older_than_documented_spending_cannot_start(self):
        from eval.pass_live import run_pass
        path = self.root / 'eval/thresholds/sizing-36.json'
        sizing = json.loads(path.read_text())
        sizing['budget_snapshot']['accounted_usd'] = 0.134036
        path.write_text(json.dumps(sizing))
        with self.execution(), self.assertRaises(ValueError):
            run_pass('pass4', self.root)
        self.assertEqual(self.seen, [])

    def test_rollback_of_settled_charges_cannot_resume(self):
        from eval.pass_live import run_pass
        token = self.budget.reserve(1000, {'earlier': True})
        self.budget.settle(token, 1000, {})
        self.pause_after()
        with contextlib.closing(sqlite3.connect(self.budget.path)) as db, db:
            db.execute('delete from calls')  # Simulate restoration of an older ledger backup.
        with self.execution(), self.assertRaises(ValueError):
            run_pass('pass4', self.root)
        self.assertEqual(len(self.seen), 3)

    def test_lost_call_preserves_active_attempt_and_pending_hold(self):
        from eval.pass_live import run_pass
        def lost(*args, **kwargs):
            self.budget.reserve(100, {'lost': True})
            raise KeyboardInterrupt
        with self.execution(), mock.patch('eval.pass_live.runner.run_one', side_effect=lost):
            with self.assertRaises(KeyboardInterrupt):
                run_pass('pass4', self.root)
        receipt = json.loads((self.root / 'results/pass4-runner.json').read_text())
        self.assertIsNotNone(receipt['active'])
        self.assertGreater(self.budget.summary()['pending_usd'], 0)
        self.assertFalse((self.root / '.a5-budget/pass-runner.lock').exists())

    def test_inputs_changed_during_an_attempt_leave_it_unresolved(self):
        from eval.pass_live import run_pass
        def changed(*args, **kwargs):
            row = self.save_run(*args, **kwargs)
            path = self.root / 'pricing.yaml'
            path.write_bytes(path.read_bytes() + b'\n')
            return row
        with self.execution(), mock.patch('eval.pass_live.runner.run_one', side_effect=changed):
            with self.assertRaises(ValueError):
                run_pass('pass4', self.root)
        receipt = json.loads((self.root / 'results/pass4-runner.json').read_text())
        self.assertIsNotNone(receipt['active'])
        self.assertEqual(receipt['completed'], [])

    def test_corrupt_record_binding_or_orphan_trace_refuses_continuation(self):
        from eval.pass_live import run_pass
        self.pause_after()
        folder = self.root / 'results/pass4-send-when-asked-off'
        paths = [next(folder.glob('*.trace.jsonl')), next(folder.glob('*.spans.jsonl')),
                 folder / f'{self.seen[0]["run_id"]}.json', folder / 'evaluation.json']
        for path in paths:
            saved = path.read_bytes()
            path.write_text('{}')
            with self.execution(), self.assertRaises(ValueError):
                run_pass('pass4', self.root)
            path.write_bytes(saved)
        (folder / 'orphan.trace.jsonl').write_text('{}\n')
        with self.execution(), self.assertRaises(ValueError):
            run_pass('pass4', self.root)
        self.assertEqual(len(self.seen), 3)

    def test_exhausted_budget_does_not_start_a_run_or_reset_allowance(self):
        from eval.pass_live import run_pass
        token = self.budget.reserve(5_000_000, {'earlier': True})
        self.budget.settle(token, 5_000_000, {})
        with self.execution(), self.assertRaises(ValueError):
            run_pass('pass4', self.root)
        self.assertEqual(len(self.seen), 0)
        self.assertEqual(self.budget.summary()['accounted_usd'], 5)

    def test_lock_stops_another_runner_before_any_attempt(self):
        from eval.pass_live import run_pass
        lock = self.root / '.a5-budget/pass-runner.lock'
        lock.mkdir()
        with self.execution(), self.assertRaises(ValueError):
            run_pass('pass4', self.root)
        self.assertTrue(lock.is_dir())
        self.assertEqual(len(self.seen), 0)

    def test_clean_commit_binds_ignored_protocol_files_without_requiring_a_code_push(self):
        from eval.pass_live import load_plan, committed_inputs
        plan = load_plan('pass4', self.root)
        def git(args, **kwargs):
            self.assertIn('show', args)  # A local clean code commit need not itself have been pushed.
            return subprocess.CompletedProcess(args, 0, stdout=(self.root / args[-1].split(':', 1)[1]).read_bytes())
        with mock.patch('eval.pass_live.subprocess.run', side_effect=git):
            committed_inputs(self.root, self.source['commit'], plan['inputs_sha256'])
        for file in ('experiments/LEDGER.md', 'eval/thresholds/acceptance.yaml'):
            path = self.root / file
            saved = path.read_bytes()
            path.write_bytes(saved + b'\n')
            with mock.patch('eval.pass_live.subprocess.run', side_effect=git), self.assertRaises(ValueError):
                committed_inputs(self.root, self.source['commit'], plan['inputs_sha256'])
            path.write_bytes(saved)

    def test_real_harness_record_and_trace_survive_bound_progress_check(self):
        from eval.pass_live import _budget_state, _continue, _save, _verify_progress, load_plan
        plan = load_plan('pass4', self.root)
        # Exercise one no-model workflow through the actual harness; synthetic proof only.
        plan['tasks'] = [{'id': 'launch_04_workflow', 'file': 'tasks/launch/04_workflow.yaml'}]
        plan['protocol']['sweeps_per_arm'] = 1
        receipt = {'version': 1, 'plan': plan, 'source': self.source, 'completed': [], 'active': None,
                   'budget_checkpoint': _budget_state(self.budget)}
        for arm in plan['arms'].values():
            folder = self.root / 'results' / arm['name']
            folder.mkdir(parents=True)
            _save(folder / 'evaluation.json', plan['binding'])
        path = self.root / 'results/pass4-runner.json'
        with mock.patch('eval.pass_live.records.source', return_value=self.source), \
                mock.patch('eval.live_backend.BudgetedBackend._transport', side_effect=AssertionError('no provider')), \
                contextlib.redirect_stderr(io.StringIO()):
            _continue(self.root, path, receipt, self.budget)
            _verify_progress(self.root, receipt)
        self.assertEqual(len(receipt['completed']), 2)
        self.assertEqual(self.budget.summary()['accounted_usd'], 0)

    def test_named_measurement_uses_only_its_declared_arm_and_checks_model_and_dataset(self):
        from eval import pass_live
        import yaml
        path=self.root/'eval/thresholds/model-measurement.yaml'
        manifest=pass_live.load_manifest(self.root/'eval/golden/v1/pass5-manifest.yaml',self.root)
        spec={'version':1,'manifest_path':'eval/golden/v1/pass5-manifest.yaml',
              'manifest_sha256':manifest['sha256'],'task_sha256':manifest['task_sha256'],
              'k':3,'sweeps_per_arm':3,'minimum_accounted_usd':0,
              'prediction':'experiments/releases/model.md',
              'thresholds':'eval/thresholds/pass5-acceptance.yaml',
              'arms':{'current':{'name':'model-current','model':'gpt-4o-mini','overrides':[]}}}
        prediction=self.root/spec['prediction'];prediction.parent.mkdir(parents=True,exist_ok=True)
        prediction.write_text('Fixed before measurement.')
        path.write_text(yaml.safe_dump(spec))
        with mock.patch('eval.pass_live.Budget') as budget:
            plan=pass_live.load_measurement_plan(path,'current',self.root)
            budget.assert_not_called()
        schedule=pass_live._schedule(plan)
        self.assertEqual(len(schedule),108)
        self.assertEqual({x[0] for x in schedule},{'current'})
        self.assertEqual({x[1] for x in schedule},{1,2,3})
        self.assertEqual(plan['requested_model'],'gpt-4o-mini')
        self.assertIn('experiments/releases/model.md',plan['inputs_sha256'])
        spec['arms']['current']['model']='gpt-4o-2024-11-20'
        path.write_text(yaml.safe_dump(spec))
        with self.assertRaises(ValueError):pass_live.load_measurement_plan(path,'current',self.root)
        spec['arms']['current']['model']='gpt-4o-mini'
        spec['task_sha256']['tasks/launch/01_everyday.yaml']='0'*64
        path.write_text(yaml.safe_dump(spec))
        with self.assertRaises(ValueError):pass_live.load_measurement_plan(path,'current',self.root)
