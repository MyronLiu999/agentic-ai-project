"""Blind packet behavior using synthetic fixtures, never fresh case verdicts."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

import yaml

from harness import ROOT
from tests.test_eval_evidence import development_record


class LabelPacketTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/'results/history').mkdir(parents=True)
        (self.root/'eval/labels/round1').mkdir(parents=True)
        (self.root/'tasks').mkdir()
        for relative in ['eval/judge_config.yaml', 'eval/labels/rubric.md']:
            (self.root/relative).write_bytes((ROOT/relative).read_bytes())
        self.paths = []
        for i in range(16):
            task = f'dev-{i%4}'
            (self.root/f'tasks/{task}.yaml').write_text(yaml.safe_dump({'id':task,'input':{'file':{'content':'sku,qty\nA,6'}}}))
            row = development_record(); rid = f'run-{i:02}'
            row.update(run_id=rid, task=task, task_file=f'tasks/{task}.yaml', free=False, finished='recorded')
            row['replies'][-1]['text'] += ' '+rid+' '+('complete text '*200)
            row['_trace'][6]['text'] = row['replies'][-1]['text']
            for e in row['_trace']: e['run_id'] = rid
            row['trace'] = f'results/history/{rid}.trace.jsonl'
            (self.root/row['trace']).write_text('\n'.join(json.dumps(e) for e in row.pop('_trace'))+'\n')
            path = self.root/f'results/history/{rid}.json'; path.write_text(json.dumps(row))
            self.paths.append(path)
        (self.root/'eval/labels/round1/samples.json').write_text(json.dumps({'samples':[{'run_id':'run-00'}]}))
        self.manifest = {'sha256':'a'*64,'task_sha256':{'fixture':'b'*64},'tasks':[]}

    def prepare(self, name='new', **kwargs):
        from eval.label_packet import prepare
        with mock.patch('eval.label_packet.task_at_revision', side_effect=lambda root,row:(root/row['task_file']).read_bytes()), \
                mock.patch('eval.label_packet.load_manifest', return_value=self.manifest):
            return prepare(self.root/name, root=self.root, seed=20261209, **kwargs)

    def test_new_round_has_distinct_case_names_and_current_manifest_binding(self):
        metadata = self.prepare(round_number=4)
        labels = json.loads((self.root/'new/labels.json').read_text())
        packet = (self.root/'new/PACKET.md').read_text()
        self.assertEqual([x['case_id'] for x in labels], [f'R4-{n:02}' for n in range(1,13)])
        self.assertIn('# A5 round 4', packet)
        self.assertEqual(metadata['round_number'], 4)
        self.assertEqual(metadata['manifest_sha256'], self.manifest['sha256'])
        self.assertEqual(metadata['manifest_task_sha256'], self.manifest['task_sha256'])
        self.assertEqual(metadata['manifest_task_count'], len(self.manifest['tasks']))

    def test_round_number_must_be_a_positive_integer(self):
        for number in (0, -1, True, 4.5):
            with self.subTest(number=number), self.assertRaises(ValueError):
                self.prepare(round_number=number)
        self.assertFalse((self.root/'new').exists())

    def test_fixed_splits_blank_labels_full_evidence_and_shared_rubric(self):
        metadata = self.prepare()
        labels = json.loads((self.root/'new/labels.json').read_text())
        packet = (self.root/'new/PACKET.md').read_text()
        self.assertEqual(metadata['split_counts'], {'examples':2,'tuning':2,'test':8})
        self.assertEqual(len(labels),12)
        self.assertTrue(all(x['label'] is None and x['model_assisted'] is None and x['reason']=='' for x in labels))
        self.assertEqual(metadata['rubric_confirmed_by'],[])
        self.assertIn((self.root/'eval/labels/rubric.md').read_text(),packet)
        self.assertIn('complete text '*200, packet)
        for hidden in ['HIDDEN CRITIQUE VERDICT','HIDDEN RECORD GRADE','HIDDEN GROUNDED GRADE']:
            self.assertNotIn(hidden,packet)
        self.assertIn('proposed_input',packet); self.assertIn('returned_result',packet)

    def test_selection_ignores_grades_and_excludes_old_ids_and_duplicate_content(self):
        row=json.loads(self.paths[0].read_text()); row['run_id']='renamed-duplicate'
        trace=self.root/row['trace']; events=[json.loads(x) for x in trace.read_text().splitlines()]
        for event in events:event['run_id']=row['run_id']
        row['trace']='results/history/duplicate.trace.jsonl'
        (self.root/row['trace']).write_text('\n'.join(json.dumps(e) for e in events)+'\n')
        (self.root/'results/history/duplicate.json').write_text(json.dumps(row))
        a=self.prepare('first')
        for path in self.paths:
            row=json.loads(path.read_text());row['passed']=not row['passed'];row['check']={'reason':'new hidden grade'}
            path.write_text(json.dumps(row))
        b=self.prepare('second')
        self.assertEqual([s['run_id'] for s in a['samples']],[s['run_id'] for s in b['samples']])
        self.assertFalse({'run-00','renamed-duplicate'} & {s['run_id'] for s in b['samples']})

    def test_pending_labels_stop_before_transport_or_budget(self):
        from eval.judge_live import main
        self.prepare()
        with mock.patch('eval.judge_live.ROOT',self.root), \
                mock.patch('eval.judge_live.LiveJudge',side_effect=AssertionError('budget reached')), \
                mock.patch('eval.judge_live.LiveJudge',side_effect=AssertionError('transport reached')), \
                mock.patch('sys.stderr'):
            self.assertEqual(main(['--packet',str(self.root/'new')]),2)

    def test_existing_packet_is_never_overwritten(self):
        self.prepare(); before=(self.root/'new/labels.json').read_bytes()
        with self.assertRaises(FileExistsError):self.prepare()
        self.assertEqual((self.root/'new/labels.json').read_bytes(),before)

    def test_changed_sources_after_preparation_are_rejected(self):
        from eval.judge_live import load_packet
        meta=self.prepare(); sample=meta['samples'][0]
        path=self.root/sample['record'];path.write_text(path.read_text()+' ')
        with self.assertRaisesRegex(ValueError,'source bytes changed'):
            load_packet(self.root/'new',self.root)

    def test_mismatched_historical_task_is_ineligible(self):
        from eval.label_packet import prepare
        with mock.patch('eval.label_packet.task_at_revision',return_value=b'changed'), \
                mock.patch('eval.label_packet.load_manifest',return_value=self.manifest):
            with self.assertRaisesRegex(ValueError,'eligible'):
                prepare(self.root/'new',root=self.root)
        self.assertFalse((self.root/'new').exists())

    def test_windows_source_paths_are_portable_without_changing_record_bytes(self):
        from eval.label_packet import read_source
        path=self.paths[1]; row=json.loads(path.read_text())
        row['task_file']=row['task_file'].replace('/', '\\');row['trace']=row['trace'].replace('/', '\\')
        path.write_text(json.dumps(row)); before=path.read_bytes()
        task=(self.root/row['task_file'].replace('\\','/')).read_bytes()
        with mock.patch('eval.label_packet.task_at_revision',return_value=task):
            loaded,sample,_=read_source(path,self.root)
        self.assertEqual(sample['task_file'],'tasks/dev-1.yaml')
        self.assertEqual(path.read_bytes(),before)

    def test_individually_discussed_report_and_annotation_cases_are_excluded(self):
        (self.root/'docs/milestones').mkdir(parents=True)
        (self.root/'experiments/evidence').mkdir(parents=True)
        (self.root/'docs/final-failure-analysis.md').write_text(
            '# Audit\n## Representative cases\nCase run-01\n## Per-run evidence\nBulk run-04\n')
        (self.root/'experiments/evidence/semantic_annotations.json').write_text(json.dumps([{'run_id':'run-02'}]))
        (self.root/'docs/milestones/M2.md').write_text('Discussed case run-03')
        metadata=self.prepare()
        self.assertFalse({'run-00','run-01','run-02','run-03'} & {s['run_id'] for s in metadata['samples']})
        self.assertIn('run-04',{s['run_id'] for s in metadata['samples']})
