"""Synthetic development cases only; no fresh human validation answers."""
import copy
import json
import unittest

from eval.judge import output_digest
from eval.judge_runner import judge_evidence


def development_record():
    calls = [
        {'id': 'q', 'name': 'query_sales', 'input': {'period': '2030Q1'},
         'output': {'ok': True, 'output': {'total_revenue': 120, 'total_units': 6}}},
        {'id': 's', 'name': 'save_report', 'input': {'figures': {'total_revenue': 999}, 'body': 'Database revenue: 120.'},
         'output': {'ok': True, 'output': {'id': 4, 'version': 1}}},
    ]
    replies = [{'function': 'operator_turn', 'text': 'Waiting for the column.', 'actions': [], 'waiting_for': 'thread'},
               {'function': 'on_outside_reply', 'text': 'Saved report 4.', 'actions': [], 'waiting_for': None}]
    trace = [{'type': 'operator', 'text': 'Clarify the column, then save.'},
             {'type': 'reply', **replies[0]},
             {'type': 'outside', 'thread_id': 'thread', 'text': 'units_column=qty', 'sender': 'customer'},
             {'type': 'tool_call', **calls[0]}, {'type': 'tool_call', **calls[1]},
             {'type': 'critique', 'reason': 'HIDDEN CRITIQUE VERDICT'},
             {'type': 'reply', **replies[1]},
             {'type': 'run_end', 'passed': False, 'error': 'HIDDEN GROUNDED GRADE'}]
    for event in trace: event['run_id'] = 'development'
    return {'run_id': 'development', 'task': 'dev', 'replies': replies, 'tool_calls': calls,
            'commit': 'a'*40, 'dirty': False, 'switches': {'tools.computed_figures': 'on'},
            'passed': False, 'check': {'reason': 'HIDDEN RECORD GRADE'}, '_trace': trace}


class EvidenceTests(unittest.TestCase):
    def evidence(self, row):
        return judge_evidence(row, {'id': 'dev', 'outside': [{'replies': ['SCRIPTED FUTURE']}],
                                   'input': {'file': {'content': 'sku,qty\nA,6'}}}, {}, version=2)

    def test_chronology_preserves_pending_then_actual_answer_and_completion(self):
        row=development_record(); before=copy.deepcopy(row)
        data=self.evidence(row)
        self.assertEqual([e['ref'] for e in data['timeline']],
                         ['trace:L1','trace:L2','trace:L3','trace:L4','trace:L5','trace:L7'])
        self.assertEqual([e['type'] for e in data['timeline']],
                         ['operator','reply','outside','tool_call','tool_call','reply'])
        self.assertEqual(data['timeline'][1]['text'], 'Waiting for the column.')
        self.assertEqual(data['timeline'][-1]['text'], 'Saved report 4.')
        self.assertEqual(data['timeline'][2]['text'], 'units_column=qty')
        self.assertEqual(row,before)
        self.assertNotIn('SCRIPTED FUTURE',json.dumps(data['timeline']))
        for hidden in ['HIDDEN CRITIQUE VERDICT','HIDDEN GROUNDED GRADE','HIDDEN RECORD GRADE']:
            self.assertNotIn(hidden,json.dumps(data))

    def test_requested_values_never_become_an_invented_readback(self):
        data=self.evidence(development_record())
        call=data['timeline'][4]
        self.assertEqual(call['proposed_input']['figures']['total_revenue'],999)
        self.assertEqual(call['returned_result'], {'ok': True, 'output': {'id': 4, 'version': 1}})
        self.assertNotIn('stored_values',call)
        self.assertEqual(data['timeline'][3]['returned_result']['output']['total_revenue'],120)

    def test_failed_call_keeps_error_and_later_readback_keeps_observed_value(self):
        row=development_record()
        denied={'ok':False,'output':None,'error':{'type':'denied','message':'No write'}}
        row['tool_calls'][1]['output']=denied;row['_trace'][4]['output']=denied
        data=self.evidence(row)
        self.assertEqual(data['timeline'][4]['returned_result'],denied)
        observed={'ok':True,'output':{'id':4,'figures':{'total_revenue':121}}}
        row['tool_calls'][1]['output']=observed;row['_trace'][4]['output']=observed
        self.assertEqual(self.evidence(row)['timeline'][4]['returned_result'],observed)

    def test_missing_mismatched_or_foreign_trace_is_rejected(self):
        for fault in ['missing','call','reply','foreign']:
            row=development_record()
            if fault=='missing':row.pop('_trace')
            elif fault=='call':row['_trace'][4]['input']={'figures':{'total_revenue':17}}
            elif fault=='reply':row['_trace'][6]['text']='changed'
            else:row['_trace'][3]['run_id']='other-run'
            with self.subTest(fault=fault), self.assertRaises(ValueError):self.evidence(row)

    def test_changing_actual_outside_reply_changes_evidence_identity(self):
        from eval.evidence import evidence_digest
        first=development_record(); changed=copy.deepcopy(first)
        changed['_trace'][2]['text']='units_column=amount'
        self.assertEqual(output_digest(first),output_digest(changed))
        self.assertNotEqual(evidence_digest(first),evidence_digest(changed))

    def test_reference_validation_rejects_missing_invented_or_repeated_sources(self):
        from eval.evidence import check_references
        row=development_record()
        for refs in [None,[],['trace:L6'],['trace:L999'],['trace:L3','trace:L3']]:
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                check_references({'evidence_refs':refs},row)
        check_references({'evidence_refs':['task_setup','trace:L3','trace:L7']},row)

    def test_approval_note_and_observed_error_are_not_lost(self):
        row=development_record()
        row['_trace'].extend([
            {'run_id':'development','type':'approval','approval_id':'a','approved':False,'note':'Please revise the recipient first.'},
            {'run_id':'development','type':'error','kind':'RuntimeError','function':'decide_approval','message':'Service unavailable'},
        ])
        events=self.evidence(row)['timeline']
        self.assertEqual(events[-2]['note'],'Please revise the recipient first.')
        self.assertEqual(events[-1]['message'],'Service unavailable')

    def test_operator_visible_progress_is_evidence_and_changes_identity(self):
        from eval.evidence import evidence_digest
        row=development_record()
        row['_trace'].append({'run_id':'development','type':'progress','text':'Public status update.'})
        original=evidence_digest(row)
        self.assertEqual(self.evidence(row)['timeline'][-1]['text'],'Public status update.')
        row['_trace'][-1]['text']='Changed public claim.'
        self.assertNotEqual(evidence_digest(row),original)

    def test_tool_diagnostic_metadata_cannot_leak_historical_grades(self):
        row=development_record()
        for key in ['critique','grounded_grade','passed']:
            row['tool_calls'][0][key]='HIDDEN TOOL DIAGNOSTIC'
            row['_trace'][3][key]='HIDDEN TOOL DIAGNOSTIC'
        data=self.evidence(row)
        self.assertNotIn('HIDDEN TOOL DIAGNOSTIC',json.dumps(data))
        self.assertEqual(data['timeline'][3]['returned_result'],row['tool_calls'][0]['output'])
