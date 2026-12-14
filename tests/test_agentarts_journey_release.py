"""Execute versioned Code nodes and verify the unchanged legacy branch offline."""

import ast
from copy import deepcopy
import json

import pytest

from backend.app.agentarts_client import AgentArtsError
from backend.app.agentarts_journey import match_journey_options
from backend.app.agentarts_response import parse_agentarts_response
from agentarts.build_journey_release import ROOT, RELEASE, artifacts, fingerprint, read_records
from test_agentarts_backup_acceptance import CASES, WORKFLOWS, plan_proposal, replan_proposal, run_screening


MANIFEST = json.loads((RELEASE / 'manifest.json').read_text(encoding='utf-8'))
PROBES = {row['resource_name']: row for row in read_records(RELEASE / MANIFEST['probe_export'])}


def fixture(intent):
    return json.loads((RELEASE / MANIFEST['simulation_inputs'][intent]).read_text(encoding='utf-8'))


def invoke_gate(intent, query):
    name = f'WF_Journey{intent.title()}_v026ab_Probe'
    nodes = PROBES[name]['dsl']['nodes']
    code = next(node for node in nodes if node['type'] == 'Code')
    expected = next(field['value']['content'] for field in code['inputs'] if field['name'] == 'expected_intent')
    namespace = {}
    exec(compile(code['configs']['code'], name, 'exec'), namespace)
    raw = query if isinstance(query, str) else json.dumps(query, ensure_ascii=False)
    return namespace['main']({'query': raw, 'expected_intent': expected})


def terminal_sse(result):
    start = {'event': 'task_start', 'conversation_id': 'fixture', 'data': {'executionId': 'local-journey'}}
    ids = {'workflow_name': result['workflow'], 'workflow_id': 'local-workflow', 'node_id': 'node_end'}
    text = json.dumps(result, ensure_ascii=False)
    events = [start,
              {'event': 'message', 'data': {**ids, 'node_type': 'End', 'text': text, 'is_finished': True}},
              {'event': 'workflow_end', 'conversation_id': 'fixture', 'data': {
                  **ids, 'node_type': 'jiuwen.end', 'answer': text, 'should_interrupt': False}},
              {'event': 'task_terminated', 'conversation_id': 'fixture', 'data': {
                  **ids, 'node_type': 'jiuwen.end', 'execution_id': 'local-journey'}},
              {**start, 'event': 'task_end'}, {'event': 'end'}]
    return ''.join(f'data: {json.dumps(event, ensure_ascii=False)}\n\n' for event in events).encode()


def chosen(batch):
    return [tuple(choice['option_id'] for choice in option['stop_choices']) for option in batch['options']]


def result(intent, query):
    output = invoke_gate(intent, query)
    assert output['route'] == 'journey', output
    return json.loads(output['result_json'])


def test_native_probes_and_overlay_are_reproducible_from_the_backups():
    for name, value in artifacts().items():
        assert (RELEASE / name).read_text(encoding='utf-8') == value
    for path, digest in MANIFEST['rollback_snapshot']['native_files'].items():
        assert fingerprint(ROOT / path) == digest
    controller = next(node for node in WORKFLOWS['TravelGuard_Main']['dsl']['nodes'] if node['type'] == 'Controller')
    assert {row['name'] for row in controller['configs']['workflows']} == set(MANIFEST['controller']['routes'].values())
    assert {row['action'] for row in controller['configs']['workflows']} == {MANIFEST['controller']['action']}
    original_ids = {record['resource_id'] for record in WORKFLOWS.values()}
    for probe in PROBES.values():
        assert probe['resource_id'] not in original_ids and 'release_version' not in probe
        assert probe['resource_id'] == probe['metadata']['id'] == probe['dsl']['id']
        start, = [node for node in probe['dsl']['nodes'] if node['type'] == 'Start']
        gate, = [node for node in probe['dsl']['nodes'] if node['type'] == 'Code']
        end, = [node for node in probe['dsl']['nodes'] if node['type'] == 'End']
        assert probe['dsl']['edges'] == [{'source': start['id'], 'exception_branch': False, 'target': gate['id']},
                                         {'source': gate['id'], 'exception_branch': False, 'target': end['id']}]
        assert gate['inputs'][0]['value']['content']['ref_node_id'] == start['id']
        assert gate['outputs'][1]['name'] == end['inputs'][0]['value']['content']['ref_var_name'] == 'result_json'
        tree = ast.parse(gate['configs']['code'], feature_version=(3, 9))
        blocked = {'type', 'exec', 'eval', 'open', 'getattr', 'setattr', 'globals', 'locals', 'format', 'replace'}
        assert all(not isinstance(node, ast.Name) or node.id not in blocked for node in ast.walk(tree))
        assert all(not isinstance(node, ast.Attribute) or node.attr not in blocked for node in ast.walk(tree))


@pytest.mark.parametrize('intent,case,proposal,key', [
    ('plan', 'plan_alternatives', plan_proposal, 'plan_response'),
    ('plan', 'plan_screening', plan_proposal, 'plan_response'),
    ('replan', 'replan_single', replan_proposal, 'proposal'),
    ('replan', 'replan_double', replan_proposal, 'proposal'),
])
def test_single_city_routes_to_original_export_with_the_same_result(intent, case, proposal, key):
    query = deepcopy(CASES[case])
    query.setdefault('intent', intent)
    target = next(flow for flow in MANIFEST['workflows'] if flow['gate']['expected_intent'] == intent)
    workflow = target['workflow']
    baseline = WORKFLOWS[workflow]
    entry = target['condition']['then_node_id']
    assert (target['entry']['node_id'], entry) in {(e['source'], e['target']) for e in baseline['dsl']['edges']}
    assert baseline['release_version']['version_id'] == target['legacy_version_id']
    gate = invoke_gate(intent, query)
    assert gate == {'route': target['condition']['value'], 'result_json': ''}
    expected = run_screening(workflow, CASES[case], proposal(CASES[case]), key)
    actual = run_screening(workflow, query, proposal(query), key)
    assert actual == expected and actual['schema_version'] == f'travelguard.{intent}.v1'


def test_plan_builds_three_ordered_options_from_the_two_cities_and_exact_budget():
    query = fixture('plan')
    batch = result('plan', query)
    expected = [('less_walking', 'balanced'), ('less_walking', 'weather'), ('balanced', 'balanced')]
    assert batch['schema_version'] == 'travelguard.journey.plan.v1'
    assert chosen(batch) == expected
    assert batch['data_mode'] == 'simulation'
    assert batch['recommended_option_id'] == batch['options'][0]['option_id']
    assert all([choice['stop_id'] for choice in option['stop_choices']] == ['hangzhou', 'nanjing']
               for option in batch['options'])
    assert batch['requires_user_confirmation'] is True and batch['auto_submit'] is False
    assert parse_agentarts_response('text/event-stream', terminal_sse(batch), journey=True) == batch
    assert [selection for _, selection in match_journey_options(batch, query)] == expected
    with pytest.raises(AgentArtsError):
        parse_agentarts_response('text/event-stream', terminal_sse(batch))


def test_replan_keeps_hangzhou_and_echoes_the_formal_context():
    query = fixture('replan')
    batch = result('replan', query)
    assert chosen(batch) == [('keep', 'less_walking'), ('keep', 'weather')]
    assert batch['schema_version'] == 'travelguard.journey.replan.v1'
    assert batch['trip_id'] == query['trip_id']
    assert batch['base_version'] == query['formal_version']
    assert batch['event_revision'] == query['event_revision']
    assert batch['history_revision'] == query['history_revision']
    assert batch['event_ids'] == [event['event_id'] for event in query['active_events']]
    assert batch['locked_activity_ids'] == query['locked_activity_ids']
    assert batch['official_version_unchanged'] is True
    parsed = parse_agentarts_response('text/event-stream', terminal_sse(batch), journey=True)
    assert [selection for _, selection in match_journey_options(parsed, query)] == [(None, 'less_walking'), (None, 'weather')]


@pytest.mark.parametrize('mutator', [
    lambda q: q.update(schema_version='travelguard.journey.request.v2'),
    lambda q: q.pop('scope'),
    lambda q: q.pop('schema_version'),
    lambda q: q.update(intent='replan'),
    lambda q: q['grounded_stops'].reverse(),
    lambda q: q['transfers'].reverse(),
    lambda q: q['transfers'][0].update(cost_cny=None),
    lambda q: q['transfers'][0].update(timing='map_estimate'),
    lambda q: q['transfers'][0].update(arrival_at='2027-01-16T06:00:00+08:00'),
    lambda q: q.update(other_costs_cny='0.001'),
])
def test_invalid_or_incomplete_multi_city_inputs_never_fall_into_legacy(mutator):
    query = fixture('plan')
    mutator(query)
    output = invoke_gate('plan', query)
    batch = json.loads(output['result_json'])
    assert output['route'] == 'invalid'
    assert batch['status'] == 'needs_information' and batch['options'] == []


def test_invalid_json_is_not_a_single_city_request():
    assert invoke_gate('plan', '{"intent":"plan","intent":"replan"}')['route'] == 'invalid'
    assert invoke_gate('plan', '{"intent":"plan","number":NaN}')['route'] == 'invalid'


@pytest.mark.parametrize('case', ['budget', 'missed_train', 'missing_station_arrival'])
def test_overbudget_and_missed_station_connection_have_no_candidate(case):
    query = fixture('plan')
    if case == 'budget':
        query['budget_cny'] = '540.99'
    elif case == 'missed_train':
        query['transfers'][1]['departure_at'] = '2027-01-17T14:00:00+08:00'
    else:
        for option in query['grounded_stops'][1]['options']:
            option['departure_station_arrival_at'] = None
    batch = result('plan', query)
    assert batch['status'] == 'no_feasible_plan' and not batch['options']


@pytest.mark.parametrize('mutator', [
    lambda q: q.update(history_revision=True),
    lambda q: q.update(event_revision=0),
    lambda q: q.update(protected_activity_ids=['hz-day2']),
    lambda q: q['active_events'][0].update(verification_status='unverified'),
    lambda q: q['grounded_stops'][0]['options'][0].update(option_id='balanced'),
    lambda q: q['grounded_stops'][1]['options'][0]['activities'][0].update(end_at='2027-01-18T11:40:00+08:00'),
])
def test_replan_rejects_stale_event_inconsistent_locks_and_changes_to_keep(mutator):
    query = fixture('replan')
    mutator(query)
    output = invoke_gate('replan', query)
    assert output['route'] == 'invalid'
    assert json.loads(output['result_json'])['options'] == []


def test_replan_checks_closure_delay_and_missing_history_against_supplied_options():
    query = fixture('replan')
    weather = query['grounded_stops'][1]['options'][0]
    weather['activities'][-1]['poi_id'] = 'sim-nj-closed'
    assert chosen(result('replan', query)) == [('keep', 'less_walking')]
    query['active_events'].append({
        'event_id': 'late', 'revision': 2, 'kind': 'train_delay', 'active': True, 'activity_id': 'nj-morning',
        'earliest_start_at': '2027-01-18T02:01:00Z', 'source': 'simulation', 'verification_status': 'verified',
        'evidence_ref': 'simulation:delay',
    })
    query['event_revision'] = 2
    assert result('replan', query)['status'] == 'no_feasible_plan'
    query['active_events'].pop()
    query['protected_activity_ids'].append('missing-history')
    assert result('replan', query)['status'] == 'no_feasible_plan'


def test_open_journey_with_no_final_station_transfer():
    query = fixture('plan')
    query['round_trip'] = False
    query['transfers'].pop()
    for option in query['grounded_stops'][-1]['options']:
        option['departure_station_arrival_at'] = None
    assert len(chosen(result('plan', query))) == 3
