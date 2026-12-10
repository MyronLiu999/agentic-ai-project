import copy
import hashlib
import json
import unittest
from unittest import mock

import yaml

from eval.judge import output_digest
from harness import ROOT
from tests.test_eval_evidence import development_record
from tests import test_eval_judge_runner as runner_fixtures


class EvidenceJudge(runner_fixtures.FakeJudge):
    def __call__(self, request):
        response=super().__call__(request)
        decision=json.loads(response.text);decision['evidence_refs']=['task_setup','trace:L7']
        response.content[0]['text']=json.dumps(decision)
        return response


class VersionTwoJudgeTests(unittest.TestCase):
    def setUp(self):
        fixture=runner_fixtures.JudgeRunnerTests();fixture.setUp()
        self.fixture=fixture
        config=yaml.safe_load((ROOT/'eval/judge_config.yaml').read_text())
        config['model']='scripted-judge-v1';fixture.config=config
        for row in [*fixture.rows,*fixture.calibration['records']]:
            dev=development_record();rid=row['run_id']
            dev['replies'][-1]['text']+=' '+rid
            for e in dev['_trace']:e['run_id']=rid
            dev['_trace'][6]['text']=dev['replies'][-1]['text']
            row.update({k:dev[k] for k in ['replies','tool_calls','_trace']})
        for label in fixture.calibration['labels']:
            row=next(r for r in fixture.calibration['records'] if r['run_id']==label['run_id'])
            label.update(output_sha256=output_digest(row),model_assisted=False)
        fixture.calibration.update(rubric_version='2.0',rubric_confirmed_by=['synthetic unit-test fixture'])

    def test_judge_receives_ordered_sources_and_returns_bound_references(self):
        judge=EvidenceJudge();bundle=self.fixture.run_judge(complete=judge)
        data=json.loads(judge.requests[0]['messages'][0]['content'])['evidence']
        self.assertEqual(data['evidence_version'],2)
        self.assertEqual(data['timeline'][2]['type'],'outside')
        self.assertEqual(bundle['verdicts'][0]['evidence_refs'],['task_setup','trace:L7'])
        self.assertEqual(len(bundle['verdicts'][0]['evidence_sha256']),64)

    def test_unconfirmed_independence_or_rubric_stops_before_inference(self):
        for field,value in [('model_assisted',None),('model_assisted',True),('rubric_confirmed_by',[])]:
            calibration=copy.deepcopy(self.fixture.calibration)
            if field=='model_assisted':calibration['labels'][2][field]=value
            else:calibration[field]=value
            judge=EvidenceJudge()
            with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                self.fixture.run_judge(calibration=calibration,complete=judge)
            self.assertFalse(judge.requests, 'no inference expected')

    def test_rubric_drift_stops_before_inference(self):
        config=copy.deepcopy(self.fixture.config);config['rubric']+='\nChanged rules.'
        config['rubric_sha256']=hashlib.sha256(config['rubric'].encode()).hexdigest()
        judge=EvidenceJudge()
        with self.assertRaises(ValueError):self.fixture.run_judge(config=config,complete=judge)
        self.assertFalse(judge.requests, 'no inference expected')

    def test_unknown_citation_is_rejected(self):
        class BadReference(EvidenceJudge):
            def __call__(self, request):
                response=super().__call__(request);d=json.loads(response.text)
                d['evidence_refs']=['trace:L6'];response.content[0]['text']=json.dumps(d)
                return response
        with self.assertRaises(ValueError):self.fixture.run_judge(complete=BadReference())

    def test_saved_judgment_cannot_be_reused_after_outside_evidence_changes(self):
        from eval.judgments import evaluate_bundle
        bundle=self.fixture.run_judge(complete=EvidenceJudge())
        changed=copy.deepcopy(self.fixture.rows);changed[0]['_trace'][2]['text']='units_column=price'
        with self.assertRaises(ValueError):evaluate_bundle(bundle,self.fixture.manifest,changed,self.fixture.entries)

    def test_saved_calibration_rejects_changed_trace_or_assistance(self):
        from eval.judgments import evaluate_bundle
        bundle=self.fixture.run_judge(complete=EvidenceJudge())
        for fault in ['trace','assistance']:
            changed=copy.deepcopy(bundle)
            if fault=='trace':changed['calibration']['records'][2]['_trace'][2]['text']='units_column=price'
            else:changed['calibration']['labels'][2]['model_assisted']=None
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                evaluate_bundle(changed,self.fixture.manifest,self.fixture.rows,self.fixture.entries)

    def test_example_and_tuning_timeline_changes_invalidate_saved_calibration(self):
        from eval.judgments import evaluate_bundle
        bundle=self.fixture.run_judge(complete=EvidenceJudge())
        for split in ['examples','tuning']:
            changed=copy.deepcopy(bundle)
            rid=next(l['run_id'] for l in changed['calibration']['labels'] if l['split']==split)
            row=next(r for r in changed['calibration']['records'] if r['run_id']==rid)
            row['_trace'][2]['text']='A changed outside answer'
            with self.subTest(split=split), self.assertRaises(ValueError):
                evaluate_bundle(changed,self.fixture.manifest,self.fixture.rows,self.fixture.entries)
            judge=EvidenceJudge()
            with self.subTest(split=split), self.assertRaises(ValueError):
                self.fixture.run_judge(calibration=changed['calibration'],complete=judge)
            self.assertFalse(judge.requests, 'no inference expected')

    def test_live_callable_requires_frozen_packet_config_before_inference(self):
        for row in [*self.fixture.rows,*self.fixture.calibration['records']]:row['free']=False
        for binding in [None,'wrong']:
            calibration=copy.deepcopy(self.fixture.calibration)
            if binding:calibration['judge_config_sha256']=binding
            judge=EvidenceJudge();judge.free=False
            with self.subTest(binding=binding), self.assertRaises(ValueError):
                self.fixture.run_judge(calibration=calibration,complete=judge,allow_live=True)
            self.assertFalse(judge.requests,'no live call before binding')

    def test_live_callable_rejects_v2_packet_downgrade_and_accepts_matching_binding(self):
        from eval.judge import _digest, judge_version
        for row in [*self.fixture.rows,*self.fixture.calibration['records']]:row['free']=False
        self.fixture.calibration.update(evidence_version=2,
            judge_config_sha256=_digest(self.fixture.config),
            judge_version_at_selection=judge_version(self.fixture.config,self.fixture.manifest))
        old=copy.deepcopy(self.fixture.config);old.pop('evidence_version')
        judge=EvidenceJudge();judge.free=False
        with self.assertRaises(ValueError):
            self.fixture.run_judge(config=old,complete=judge,allow_live=True)
        self.assertFalse(judge.requests,'v2 packet must not use v1 transport')
        self.fixture.run_judge(complete=judge,allow_live=True)
        self.assertTrue(judge.requests)

    def test_import_rejects_corrupt_calibration_or_measurement_request_and_decision(self):
        from eval.judgments import evaluate_bundle
        original = self.fixture.run_judge(complete=EvidenceJudge())
        for group in ('calibration', 'measured'):
            for fault in ('request', 'decision'):
                changed = copy.deepcopy(original)
                rows = changed['calibration']['verdicts'] if group == 'calibration' else changed['verdicts']
                row = rows[0]
                if fault == 'request':row['request_sha256'] = '0' * 64
                else:row['defects'] = ['unsupported_fact'] if row['passed'] else []
                with self.subTest(group=group,fault=fault), self.assertRaises(ValueError):
                    evaluate_bundle(changed,self.fixture.manifest,self.fixture.rows,self.fixture.entries)

    def test_frozen_live_calibration_is_reused_without_new_calibration_calls(self):
        from eval.judge import _digest, judge_version
        for row in self.fixture.calibration['records']:row['free'] = False
        self.fixture.calibration.update(evidence_version=2,
            judge_config_sha256=_digest(self.fixture.config),
            judge_version_at_selection=judge_version(self.fixture.config,self.fixture.manifest))
        first = EvidenceJudge();first.free = False
        bundle = self.fixture.run_judge(records=[],complete=first,allow_live=True)
        no_calls = mock.Mock(side_effect=AssertionError('frozen calibration must not be regenerated'))
        no_calls.free = False
        replay = self.fixture.run_judge(records=[],calibration=bundle['calibration'],complete=no_calls,
                                       allow_live=True,allow_saved_calibration=True)
        self.assertEqual(replay['calibration'], bundle['calibration'])
        no_calls.assert_not_called()
