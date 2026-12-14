"""Run the exported deterministic stages with synthetic model proposals, without cloud calls."""

import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / 'tests/fixtures/agentarts_console_inputs.json').read_text(encoding='utf-8'))
WORKFLOWS = {
    row['resource_name']: row
    for row in map(json.loads, (ROOT / 'agentarts/exports/TravelGuard_Main.jsonl').read_text(encoding='utf-8').splitlines())
    if row['resource_type'] in {'controller', 'workflow'}
}


def run_node(workflow, name, args):
    record = WORKFLOWS[workflow]
    node = next(n for n in record['dsl']['nodes'] if n['type'] == 'Code' and n['name'] == name)
    context = {}
    exec(compile(node['configs']['code'], f'{workflow}/{name}', 'exec'), context)
    return context['main'](args)


def run_screening(flow, query, proposal, proposal_key):
    prepared = run_node(flow, '代码', {'query': json.dumps(query), proposal_key: json.dumps(proposal)})
    budget = run_node('WF_Budget', '代码', {'query': prepared['budget_query']})
    with_budget = run_node(flow, '代码_1', {
        'context_json': prepared['result_json'], 'budget_response': budget['result_json'],
    })
    verified = run_node('WF_Verify', '代码', {'query': with_budget['verify_query']})
    result = run_node(flow, '代码_2', {
        'context_json': with_budget['result_json'], 'verify_response': verified['result_json'],
    })
    return json.loads(result['result_json'])


def plan_proposal(query):
    return {'data_mode': 'simulation', 'status': 'draft', 'options': [
        {'activities': [fact], 'reason': fact['name']} for fact in query['optional_activities']
    ]}


def replan_proposal(query):
    snapshot = query['current_plan']
    closed = {e['poi_id'] for e in query['active_events']}
    removals = [{'action': 'remove', 'activity_id': a['id']} for a in snapshot['activities'] if a['poi_id'] in closed]
    retained = [a for a in snapshot['activities'] if a['poi_id'] not in closed]
    return {
        'trip_id': query['trip_id'], 'base_version': query['formal_version'],
        'event_revision': query['event_revision'], 'history_revision': query['history_revision'],
        'data_mode': 'simulation', 'draft_status': 'awaiting_confirmation',
        'event_ids': [e['event_id'] for e in query['active_events']],
        'event_impacts': [
            {'event_id': e['event_id'], 'activity_ids': [a['id'] for a in snapshot['activities'] if a['poi_id'] == e['poi_id']]}
            for e in query['active_events']
        ],
        'options': [{
            'option_id': 'synthetic-minimal-change',
            'proposed_schedule': [
                {**a, 'activity_id': a['id'], 'start_time': a['start_at'], 'end_time': a['end_at'], 'action': 'keep'}
                for a in retained
            ],
            'changes': removals,
            'charges': [c for c in snapshot['charges'] if c['id'] not in query['replaceable_planned_charge_ids']]
            + query['planned_charge_options'],
            'refunds': snapshot['refunds'],
        }],
    }


class ExportedScreeningAcceptance(unittest.TestCase):
    def test_workflow_paths_and_pinned_verifier(self):
        expected = {
            'WF_PlanPipeline': ['Start', 'WF_Plan', '代码', 'WF_Budget', '代码_1', 'WF_Verify', '代码_2', 'End'],
            'WF_Replan': ['Start', 'LLM', '代码', 'WF_Budget', '代码_1', 'WF_Verify', '代码_2', 'End'],
        }
        for name, steps in expected.items():
            with self.subTest(workflow=name):
                dsl = WORKFLOWS[name]['dsl']
                nodes = {n['id']: n for n in dsl['nodes']}
                edges = {e['source']: e['target'] for e in dsl['edges']}
                self.assertEqual(len(dsl['edges']), len(steps) - 1)
                current = next(n for n in nodes.values() if n['type'] == 'Start')
                for step in steps:
                    self.assertEqual(current['type'] if current['type'] in ('Start', 'LLM', 'End') else current['name'], step)
                    if step in ('WF_Budget', 'WF_Verify'):
                        version_id = WORKFLOWS[step]['release_version']['version_id']
                        self.assertEqual(current['configs']['version_id'], version_id)
                    if current['id'] in edges:
                        current = nodes[edges[current['id']]]
        self.assertEqual(WORKFLOWS['WF_Verify']['release_version']['version_name'], 'v0.2.0-batch')
        self.assertIn('def verify_one(', next(n['configs']['code'] for n in WORKFLOWS['WF_Verify']['dsl']['nodes'] if n['type'] == 'Code'))

    def test_plan_has_independently_verified_recommended_and_alternative_options(self):
        query = CASES['plan_alternatives']
        result = run_screening('WF_PlanPipeline', query, plan_proposal(query), 'plan_response')
        self.assertEqual(result['workflow'], 'WF_PlanPipeline')
        self.assertEqual(result['request_id'], query['request_id'])
        self.assertEqual([o['role'] for o in result['options']], ['recommended', 'alternative'])
        self.assertEqual([o['budget']['total_cost_cny'] for o in result['options']], ['45.00', '65.00'])
        for option in result['options']:
            self.assertEqual(option['screening_status'], 'PASS')
            self.assertEqual(option['verify']['option_id'], option['option_id'])
        self.assertFalse(result['auto_submit'])

    def test_plan_distinguishes_overbudget_and_missing_evidence(self):
        query = CASES['plan_screening']
        result = run_screening('WF_PlanPipeline', query, plan_proposal(query), 'plan_response')
        self.assertEqual([o['screening_status'] for o in result['options']], ['PASS', 'FAIL', 'UNKNOWN'])
        self.assertEqual([o['budget']['status'] for o in result['options']], ['PASS', 'FAIL', 'UNKNOWN'])
        self.assertFalse(result['options'][-1]['budget']['cost_complete'])

    def test_plan_fails_a_hard_return_deadline_even_when_budget_passes(self):
        query = CASES['plan_alternatives']
        query = {**query, 'constraints': {
            **query['constraints'], 'return_deadline': f"{query['start_date']}T09:30:00+08:00",
        }}
        result = run_screening('WF_PlanPipeline', query, plan_proposal(query), 'plan_response')
        self.assertEqual(result['status'], 'no_feasible_plan')
        self.assertIsNone(result['recommended_option_id'])
        for option in result['options']:
            self.assertEqual(option['budget']['status'], 'PASS')
            self.assertEqual(option['screening_status'], 'FAIL')
            self.assertIn(('return_deadline', 'FAIL'), [(c['id'], c['status']) for c in option['verify']['checks']])

    def test_replan_preserves_open_activities_version_and_ledger_for_one_and_two_closures(self):
        cases = [('replan_single', ['locked', 'keep', 'close-b'], '-50.00'),
                 ('replan_double', ['locked', 'keep'], '-75.00')]
        for name, expected_ids, delta in cases:
            with self.subTest(case=name):
                query = CASES[name]
                result = run_screening('WF_Replan', query, replan_proposal(query), 'proposal')
                self.assertEqual(result['workflow'], 'WF_Replan')
                self.assertEqual(result['event_ids'], sorted(e['event_id'] for e in query['active_events']))
                self.assertEqual(result['locked_activity_ids'], ['locked'])
                self.assertEqual(result['base_version'], query['formal_version'])
                self.assertEqual(result['event_revision'], query['event_revision'])
                self.assertEqual(result['history_revision'], query['history_revision'])
                self.assertTrue(result['official_version_unchanged'])
                self.assertTrue(result['requires_user_confirmation'])
                self.assertFalse(result['auto_submit'])
                option, = result['options']
                self.assertEqual(option['screening_status'], 'PASS', option['missing_information'])
                self.assertEqual(option['additional_estimated_cost_cny'], delta)
                after = option['plan']
                before = query['current_plan']
                self.assertEqual([a['id'] for a in after['activities']], expected_ids)
                self.assertEqual(after['activities'][0], before['activities'][0])
                self.assertEqual(after['activities'][1], before['activities'][1])
                self.assertEqual(after['refunds'], before['refunds'])
                self.assertEqual(after['charges'][0], before['charges'][0])
                self.assertEqual(after['financial_evidence']['deposit'], before['financial_evidence']['deposit'])

    def test_replan_rejects_an_omitted_second_active_event(self):
        query = CASES['replan_double']
        proposal = replan_proposal(query)
        proposal['event_ids'].pop()
        result = run_screening('WF_Replan', query, proposal, 'proposal')
        self.assertEqual(result['status'], 'needs_information')
        self.assertEqual(result['options'], [])


if __name__ == '__main__':
    unittest.main()
