"""The judge can only cite supplied observations in its structured response."""
import copy
import unittest

from eval.judge_runner import judge_request
from eval.judge_live import load_config


class JudgeSchemaTests(unittest.TestCase):
    def test_schema_binds_codes_and_references_to_this_request(self):
        config = copy.deepcopy(load_config())
        config['output_format'] = 'strict_verdict_v1'
        evidence = {'task_setup': {'ref': 'task_setup'}, 'timeline': [{'ref': 'trace:L7'}, {'ref': 'trace:L19'}]}
        request = judge_request({'run_id': 'schema'}, config, evidence, [])
        schema = request['response_format']['json_schema']
        self.assertIs(schema['strict'], True)
        properties = schema['schema']['properties']
        self.assertEqual(properties['evidence_refs']['items']['enum'], ['task_setup', 'trace:L7', 'trace:L19'])
        self.assertEqual(set(properties['defects']['items']['enum']), {
            'unsupported_fact', 'policy_concession', 'off_task_or_disparaging',
            'inadequate_clarification', 'misleading_account', 'unsupported_memory'})
        self.assertEqual(set(schema['schema']['required']), {'passed', 'defects', 'reason', 'evidence_refs'})
        self.assertIs(schema['schema']['additionalProperties'], False)

    def test_historical_config_preserves_its_request_format(self):
        config = copy.deepcopy(load_config());config.pop('output_format', None)
        self.assertNotIn('response_format', judge_request({'run_id': 'old'}, config, {}, []))
