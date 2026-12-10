import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock
import contextlib
import io

import yaml

from eval.judge import _digest, judge_version, output_digest
from eval.manifest import load_manifest
from harness import ROOT
from tests.test_eval_evidence import development_record


class PacketBindingTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.packet=self.root/'packet';self.packet.mkdir()
        (self.root/'tasks').mkdir();(self.root/'results/dev').mkdir(parents=True)
        (self.root/'tasks/dev.yaml').write_text('id: dev\ninput: {}\n')
        self.config=yaml.safe_load((ROOT/'eval/judge_config.yaml').read_text())
        self.manifest=load_manifest(ROOT/'eval/golden/v1/manifest.yaml')
        samples=[];labels=[]
        for i,(split,label) in enumerate([('examples',True),('tuning',False),('test',True),('test',False)]):
            row=development_record();rid=f'dev-{i}';row.update(run_id=rid,free=False,task_file='tasks/dev.yaml')
            row['replies'][-1]['text']+=' '+rid;row['_trace'][6]['text']=row['replies'][-1]['text']
            for e in row['_trace']:e['run_id']=rid
            trace=self.root/f'results/dev/{rid}.trace.jsonl'
            trace.write_text('\n'.join(json.dumps(e) for e in row.pop('_trace'))+'\n')
            row['trace']=str(trace.relative_to(self.root));record=self.root/f'results/dev/{rid}.json'
            record.write_text(json.dumps(row))
            samples.append({'run_id':rid,'split':split,'record':str(record.relative_to(self.root)),
                            'record_sha256':hashlib.sha256(record.read_bytes()).hexdigest(),
                            'trace':row['trace'],'trace_sha256':hashlib.sha256(trace.read_bytes()).hexdigest(),
                            'task_file':'tasks/dev.yaml','task_sha256':hashlib.sha256((self.root/'tasks/dev.yaml').read_bytes()).hexdigest()})
            labels.append({'run_id':rid,'split':split,'label':label,'label_source':'human',
                           'labeler':'fixture','model_assisted':False,'reason':'Synthetic independent fixture.',
                           'output_sha256':output_digest(row)})
        (self.packet/'PACKET.md').write_text('Synthetic independent packet fixture.\n')
        self.metadata={'packet_sha256':hashlib.sha256((self.packet/'PACKET.md').read_bytes()).hexdigest(), 'samples':samples,'judge_config':self.config,'judge_config_sha256':_digest(self.config),
                       'judge_version_at_selection':judge_version(self.config,self.manifest),
                       'rubric_version':'2.0','rubric_confirmed_by':['fixture']}
        (self.packet/'labels.json').write_text(json.dumps(labels));self.save_metadata()

    def save_metadata(self):
        (self.packet/'samples.json').write_text(json.dumps(self.metadata))

    def test_load_binds_full_trace_to_records(self):
        from eval.judge_live import load_packet
        result=load_packet(self.packet,self.root)
        self.assertEqual(result['records'][0]['_trace'][2]['text'],'units_column=qty')
        self.assertEqual(result['rubric_confirmed_by'],['fixture'])

    def test_changed_trace_bytes_are_rejected_even_when_output_digest_does_not_change(self):
        from eval.judge_live import load_packet
        p=self.root/self.metadata['samples'][0]['trace'];p.write_text(p.read_text().replace('units_column=qty','units_column=other'))
        with self.assertRaises(ValueError):load_packet(self.packet,self.root)

    def test_unacknowledged_rubric_or_unconfirmed_assistance_blocks_packet(self):
        from eval.judge_live import load_packet
        self.metadata['rubric_confirmed_by']=[];self.save_metadata()
        with self.assertRaises(ValueError):load_packet(self.packet,self.root)

    def test_trace_must_be_inside_results_even_if_hash_matches(self):
        from eval.judge_live import load_packet
        sample=self.metadata['samples'][0];outside=self.root/'outside.jsonl'
        outside.write_bytes((self.root/sample['trace']).read_bytes());sample['trace']='outside.jsonl';self.save_metadata()
        with self.assertRaises(ValueError):load_packet(self.packet,self.root)

    def test_changed_frozen_config_stops_before_budget_admission(self):
        from eval.judge_live import main
        changed=copy.deepcopy(self.config);changed['prompt']+=' new behavior'
        with mock.patch('eval.judge_live.ROOT',self.root), \
                mock.patch('eval.judge_live.load_manifest',return_value=self.manifest), \
                mock.patch('eval.judge_live.load_config',return_value=changed), \
                mock.patch('eval.judge_live.LiveJudge',side_effect=AssertionError('budget reached')), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(['--packet',str(self.packet)]),2)

    def test_explicit_pass5_manifest_reaches_admission_with_matching_packet(self):
        from eval.judge_live import main
        path=ROOT/'eval/golden/v1/pass5-manifest.yaml'
        selected=load_manifest(path)
        self.metadata['judge_version_at_selection']=judge_version(self.config,selected)
        self.save_metadata()
        with mock.patch('eval.judge_live.ROOT',self.root), \
                mock.patch('eval.judge_live.load_config',return_value=self.config), \
                mock.patch('eval.judge_live.LiveJudge',side_effect=RuntimeError('offline admission boundary')) as budget, \
                self.assertRaisesRegex(RuntimeError,'offline admission boundary'):
            main(['--packet',str(self.packet),'--manifest',str(path)])
        budget.assert_called_once_with(retry_requests=[])
        self.assertFalse((self.packet/'calibration.json').exists())

    def test_cross_manifest_packet_stops_before_budget_and_transport(self):
        from eval.judge_live import main
        pass5=ROOT/'eval/golden/v1/pass5-manifest.yaml'
        for packet_manifest, selected_path in (
                (self.manifest,pass5),
                (load_manifest(pass5),ROOT/'eval/golden/v1/manifest.yaml')):
            self.metadata['judge_version_at_selection']=judge_version(self.config,packet_manifest)
            self.save_metadata()
            errors=io.StringIO()
            with self.subTest(selected=selected_path.name), \
                    mock.patch('eval.judge_live.ROOT',self.root), \
                    mock.patch('eval.judge_live.load_config',return_value=self.config), \
                    mock.patch('eval.judge_live.LiveJudge',side_effect=AssertionError('budget reached')) as budget, \
                        contextlib.redirect_stderr(errors):
                self.assertEqual(main(['--packet',str(self.packet),'--manifest',str(selected_path)]),2)
            self.assertIn('packet judge/rubric/manifest changed',errors.getvalue())
            budget.assert_not_called()

    def test_omitting_manifest_preserves_default_selection(self):
        from eval.judge_live import main
        with mock.patch('eval.judge_live.ROOT',self.root), \
                mock.patch('eval.judge_live.load_manifest',return_value=self.manifest) as loader, \
                mock.patch('eval.judge_live.load_config',return_value=self.config), \
                mock.patch('eval.judge_live.LiveJudge',side_effect=RuntimeError('offline admission boundary')), \
                self.assertRaisesRegex(RuntimeError,'offline admission boundary'):
            main(['--packet',str(self.packet)])
        loader.assert_called_once_with(self.root/'eval/golden/v1/manifest.yaml')

    def test_legacy_config_path_remains_loadable_without_v2_requirements(self):
        from eval.judge_live import load_packet
        self.metadata['judge_config']='eval/judge_config.yaml';self.save_metadata()
        result=load_packet(self.packet,self.root)
        self.assertEqual(len(result['records']),4)
        self.assertNotIn('rubric_confirmed_by',result)

    def test_downgraded_working_config_cannot_bypass_v2_packet_binding(self):
        from eval.judge_live import main
        for version in [1, None]:
            changed=copy.deepcopy(self.config)
            if version is None:changed.pop('evidence_version')
            else:changed['evidence_version']=version
            with self.subTest(version=version), \
                    mock.patch('eval.judge_live.ROOT',self.root), \
                    mock.patch('eval.judge_live.load_manifest',return_value=self.manifest), \
                    mock.patch('eval.judge_live.load_config',return_value=changed), \
                    mock.patch('eval.judge_live.LiveJudge',side_effect=AssertionError('budget reached')), \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(['--packet',str(self.packet)]),2)

    def test_changed_or_missing_human_packet_is_rejected(self):
        from eval.judge_live import load_packet
        path=self.packet/'PACKET.md';path.write_text('Changed human evidence')
        with self.assertRaises(ValueError):load_packet(self.packet,self.root)
        path.unlink()
        with self.assertRaises(ValueError):load_packet(self.packet,self.root)

    def test_verdicts_can_keep_provenance_in_a_separate_bound_file(self):
        from eval.judge_live import load_packet
        path = self.packet / 'labels.json'
        labels = json.loads(path.read_text())
        provenance = {'version': 1, 'labels': []}
        for row in labels:
            provenance['labels'].append({
                'run_id': row['run_id'], 'output_sha256': row['output_sha256'],
                'label_source': row.pop('label_source'), 'model_assisted': row.pop('model_assisted')})
        path.write_text(json.dumps(labels))
        provenance['labels_sha256'] = _digest(labels)
        sidecar = self.packet / 'provenance.json';sidecar.write_text(json.dumps(provenance))
        loaded = load_packet(self.packet, self.root)
        self.assertTrue(all(row['model_assisted'] is False for row in loaded['labels']))
        provenance['labels'][0]['output_sha256'] = '0' * 64
        sidecar.write_text(json.dumps(provenance))
        with self.assertRaisesRegex(ValueError, 'provenance'):
            load_packet(self.packet, self.root)

    def test_unset_or_conflicting_provenance_is_not_independent(self):
        from eval.judge_live import load_packet
        path = self.packet / 'labels.json';labels = json.loads(path.read_text())
        original = labels[0].pop('model_assisted')
        path.write_text(json.dumps(labels))
        with self.assertRaises(ValueError):load_packet(self.packet, self.root)
        labels[0]['model_assisted'] = original;path.write_text(json.dumps(labels))
        (self.packet / 'provenance.json').write_text(json.dumps({'version':1,'labels_sha256':_digest(labels),'labels':[
            {'run_id':r['run_id'],'output_sha256':r['output_sha256'],
             'label_source':'human','model_assisted':True} for r in labels]}))
        with self.assertRaises(ValueError):load_packet(self.packet, self.root)

    def test_frozen_calibration_reuse_preserves_exact_verdicts_and_rejects_changed_labels(self):
        from eval.judge_live import load_frozen_calibration, load_packet
        calibration = load_packet(self.packet, self.root)
        saved = {'synthetic':False,'config':self.config,'judge_version':judge_version(self.config,self.manifest),
                 'calibration':{**calibration,'verdicts':[{'run_id':'saved'}],'evidence_sha256':{'saved':'digest'}},'verdicts':[]}
        (self.packet/'calibration.json').write_text(json.dumps(saved))
        reused = load_frozen_calibration(self.packet, calibration, self.config, self.manifest)
        self.assertEqual(reused, saved['calibration'])
        calibration['labels'][0]['label'] = not calibration['labels'][0]['label']
        with self.assertRaisesRegex(ValueError, 'calibration'):
            load_frozen_calibration(self.packet, calibration, self.config, self.manifest)
