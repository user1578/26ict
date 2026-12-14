from datetime import datetime, timedelta
from decimal import Decimal
import json
from itertools import product
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app import agentarts_journey
from app import journey_plans, travel_validation
from app.agentarts_client import invoke_agentarts
from app.main import app
from app.recommendation_api import recommendation_engine
from test_journey import WindowedWeather, journey_body
from test_recommendations import MapFixture, TZ, engine


def short_journey(days=3, start=None):
    start = start or datetime.now(TZ).date() + timedelta(days=1)
    second = start + timedelta(days=days - 1)
    legs = [
        {'from_id': 'origin', 'to_id': 'hangzhou', 'mode': 'rail', 'departure_at': f'{start}T07:00:00+08:00',
         'arrival_at': f'{start}T09:00:00+08:00', 'cost_cny': '149.99', 'paid_evidence_ref': 'fixture:paid:e-ticket'},
        {'from_id': 'hangzhou', 'to_id': 'nanjing', 'mode': 'rail', 'departure_at': f'{second}T07:00:00+08:00',
         'arrival_at': f'{second}T09:00:00+08:00', 'cost_cny': '110.01'},
        {'from_id': 'nanjing', 'to_id': 'return', 'mode': 'rail', 'departure_at': f'{second}T19:00:00+08:00',
         'arrival_at': f'{second}T21:00:00+08:00', 'cost_cny': '100.00'},
    ]
    first, other, _ = journey_body()['stops']
    return journey_body(start_date=str(start), end_date=str(second), round_trip=True, transfers=legs, stops=[
        {**first, 'days': days - 1},
        {**other, 'stop_id': 'nanjing', 'name': '南京', 'city': '南京', 'days': 1,
         'arrival_place': '南京站', 'departure_place': '南京站'},
    ])


def marked_real(result):
    return result.model_copy(update={'evidence': result.evidence.model_copy(update={
        'data_type': 'real', 'verification_status': 'verified', 'source_ref': 'fixture:provider-verified',
    })})


class JourneyMapFixture(MapFixture):
    def __init__(self, real=False):
        super().__init__()
        self.real = real

    def search_places(self, body):
        result = super().search_places(body)
        places = [place.model_copy(update={
            'poi_id': place.poi_id.replace('amap:', f'amap:{body.city}-'),
            'name': body.keywords if '站' in body.keywords else place.name,
        }) for place in result.data]
        return (marked_real(result) if self.real else result).model_copy(update={'data': places})

    def get_route_options(self, body):
        result = super().get_route_options(body)
        return result.model_copy(update={'results': [marked_real(item) for item in result.results]}) if self.real else result


def journey_engine(start, real=False):
    subject = engine()
    subject.amap = JourneyMapFixture(real)
    subject.weather = WindowedWeather(start)
    if real:
        rules_for = subject.rules.get_place_rules
        weather_for = subject.weather.get_weather_risk
        subject.rules.get_place_rules = lambda query: marked_real(rules_for(query))
        subject.weather.get_weather_risk = lambda query: marked_real(weather_for(query))
    return subject


@pytest.fixture
def client(monkeypatch, tmp_path):
    for var, value in {
        'TRAVELGUARD_DB_PATH': str(tmp_path / 'journey.sqlite3'), 'TRAVELGUARD_TOOL_API_KEY': 'fixture-key',
        'TRAVELGUARD_AGENTARTS_ENABLED': 'false', 'TRAVELGUARD_AGENTARTS_JOURNEY_ENABLED': 'false',
        'TRAVELGUARD_AGENTARTS_ENDPOINT': 'https://agentarts.example.test',
        'TRAVELGUARD_AGENTARTS_RUNTIME_NAME': 'travelguard-fixture', 'TRAVELGUARD_AGENTARTS_API_KEY': 'fixture-only',
    }.items():
        monkeypatch.setenv(var, value)
    with TestClient(app, headers={'X-Tool-Key': 'fixture-key'}) as http:
        yield http
    app.dependency_overrides.pop(recommendation_engine, None)


def ok(response, expected=200):
    assert response.status_code == expected, response.text
    return response.json()


def setup_journey(client, body, subject):
    app.dependency_overrides[recommendation_engine] = lambda: subject
    return ok(client.post('/api/journeys/recommendations', json=body))


def save_v1(client, bundle):
    selected = next(c for c in bundle['candidates'] if c.get('proposal_id'))
    request = {'trip_id': 'test-journey', 'request_id': 'save-v1', 'proposal_id': selected['proposal_id']}
    created = ok(client.post('/api/trips', json=request), 201)
    assert ok(client.post('/api/trips', json=request), 201) == created
    return created


def close_place(client, activity, trip, *, verified=True, event_id='closure', simulation=False):
    request = {'request_id': f'{event_id}-{trip["event_revision"]}', 'expected_event_revision': trip['event_revision'],
               'kind': 'poi_closed', 'poi_id': activity['poi_id'], 'effective_at': activity['start_at'],
               'source': 'simulation' if simulation else 'reported',
               'evidence_ref': 'simulation:venue-closure' if simulation else 'fixture:venue-closure',
               'verification_status': 'verified' if verified else 'unverified'}
    return ok(client.put(f'/api/trips/test-journey/events/{event_id}', json=request))


@pytest.mark.parametrize('days', [2, 3, 4])
def test_complete_journey_saves_with_one_ledger(client, days):
    body = short_journey(days)
    bundle = setup_journey(client, body, journey_engine(datetime.fromisoformat(body['start_date']).date()))
    selected = next(c for c in bundle['candidates'] if c.get('proposal_id'))
    trip = save_v1(client, bundle)
    version = trip['current_plan']
    plan = version['plan']
    assert version['version'] == 1 and version['validation']['overall'] == 'PASS'
    assert tuple(section['stop_id'] for section in plan['journey']['sections']) == ('hangzhou', 'nanjing')
    assert len({a['id'] for a in plan['activities']}) == len(plan['activities'])
    assert len({a['start_at'][:10] for a in plan['activities']}) == days
    assert datetime.fromisoformat(plan['journey']['sections'][0]['station_arrival_at']) < datetime.fromisoformat(body['transfers'][1]['departure_at'])
    assert Decimal(version['budget']['conservative_total_cny']) == Decimal(selected['known_cost_cny'])
    assert Decimal(version['budget']['paid_cny']) == Decimal('149.99')
    assert sum(Decimal(c['amount_cny']) for c in plan['charges'] if c['id'].startswith('journey-transfer-')) == Decimal('360.00')


def test_local_replan_preserves_history_and_requires_current_tokens(client):
    body = short_journey(3)
    subject = journey_engine(datetime.fromisoformat(body['start_date']).date())
    v1 = save_v1(client, setup_journey(client, body, subject))
    old = v1['current_plan']['plan']
    first, failing = old['activities'][0], old['activities'][-1]
    locked = ok(client.post('/api/trips/test-journey/locks', json={
        'request_id': 'lock-first', 'base_version': 1, 'history_revision': 0, 'activity_ids': [first['id']],
    }))
    close_place(client, failing, locked, verified=False)
    url = '/api/trips/test-journey'
    unknown = ok(client.post(f'{url}/journey/recommendations'))
    assert unknown['affected_stop_ids'] == ['nanjing'] and not any(c.get('proposal_id') for c in unknown['candidates'])
    close_place(client, failing, ok(client.get(url)))
    subject.amap.queries.clear()
    bundle = ok(client.post(f'{url}/journey/recommendations'))
    assert {q.city for q in subject.amap.queries} == {'南京'}
    choice = next(c for c in bundle['candidates'] if c.get('proposal_id'))
    request = {'request_id': 'save-draft', 'draft_id': 'new-route', 'proposal_id': choice['proposal_id'],
               'base_version': 1, 'event_revision': 2, 'history_revision': 1}
    tampered = {**request, 'plan': old}
    assert client.post(f'{url}/drafts', json=tampered).status_code == 422
    draft = ok(client.post(f'{url}/drafts', json=request), 201)
    assert draft['plan']['journey']['sections'][0] == old['journey']['sections'][0]
    assert draft['plan']['journey']['transfers'] == old['journey']['transfers']
    assert draft['plan']['activities'][0] == first and failing['poi_id'] not in [a['poi_id'] for a in draft['plan']['activities']]
    assert ok(client.get(url))['current_version'] == 1
    confirmation = {'request_id': 'confirm', 'base_version': 1, 'event_revision': 2,
                    'history_revision': 1, 'confirmed_by': 'traveler', 'user_confirmed': True}
    endpoint = f'{url}/drafts/new-route/confirm'
    assert client.post(endpoint, json={**confirmation, 'user_confirmed': False}).status_code == 422
    v2 = ok(client.post(endpoint, json=confirmation))
    assert ok(client.post(endpoint, json=confirmation)) == v2
    assert v2['version'] == 2 and v2['budget']['paid_cny'] == v1['current_plan']['budget']['paid_cny']
    assert v2['plan']['financial_evidence']['journey-transfer-1'] == old['financial_evidence']['journey-transfer-1']
    assert ok(client.get(f'{url}/versions')) == [v1['current_plan'], v2]
    assert client.post(f'{url}/drafts', json={**request, 'request_id': 'old-tokens'}).status_code == 409


def test_missing_intercity_cost_has_no_save_proposal(client):
    body = short_journey()
    body['transfers'][1]['cost_cny'] = None
    bundle = setup_journey(client, body, journey_engine(datetime.fromisoformat(body['start_date']).date()))
    assert all(c['validation']['overall'] == 'UNKNOWN' and not c.get('proposal_id') for c in bundle['candidates'])


def test_replan_keeps_completed_activities_from_the_same_city(client, monkeypatch):
    body = short_journey(4)
    start = datetime.fromisoformat(body['start_date']).date()
    subject = journey_engine(start)
    v1 = save_v1(client, setup_journey(client, body, subject))
    plan = v1['current_plan']['plan']
    completed = [a for a in plan['activities'] if a['start_at'].startswith(str(start))]
    target = next(a for a in reversed(plan['activities']) if a['id'] in plan['journey']['sections'][0]['activity_ids'])

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.combine(start + timedelta(days=1), datetime.min.time(), TZ).astimezone(tz)

    monkeypatch.setattr(journey_plans, 'datetime', Clock)
    monkeypatch.setattr(travel_validation, 'datetime', Clock)
    subject.weather = WindowedWeather(start + timedelta(days=1))
    close_place(client, target, v1)
    bundle = ok(client.post('/api/trips/test-journey/journey/recommendations'))
    revised = next(c['plan'] for c in bundle['candidates'] if c.get('proposal_id'))
    assert bundle['affected_stop_ids'] == ['hangzhou']
    assert [a for a in revised['activities'] if a['id'] in {item['id'] for item in completed}] == completed
    assert all(query_date > start for query_date, _ in subject.weather.queries)
    assert revised['journey']['sections'][1] == plan['journey']['sections'][1]


def install_agentarts(monkeypatch, mutate=lambda batch, query: None):
    monkeypatch.setenv('TRAVELGUARD_AGENTARTS_ENABLED', 'true')
    monkeypatch.setenv('TRAVELGUARD_AGENTARTS_JOURNEY_ENABLED', 'true')
    requests = []

    def upstream(request):
        query = json.loads(json.loads(request.content)['query'])
        requests.append(query)
        replanning = query['intent'] == 'replan'
        workflow = 'WF_Replan' if replanning else 'WF_PlanPipeline'
        stops = query['grounded_stops']
        choices = list(product(*[[row['option_id'] for row in stop['options']] for stop in stops]))[:3]
        options = [{'option_id': f'opt-{i}', 'screening_status': 'PASS', 'requires_external_actions': [],
                    'stop_choices': [{'stop_id': stop['stop_id'], 'option_id': option} for stop, option in zip(stops, vector)]}
                   for i, vector in enumerate(choices, 1)]
        result = {'workflow': workflow, 'schema_version': f'travelguard.journey.{query["intent"]}.v1',
                  'scope': 'journey', 'request_id': query['request_id'], 'options': options,
                  'recommended_option_id': options[-1]['option_id'], 'data_mode': query['data_mode'],
                  'status': 'ready_for_backend_verification', 'requires_backend_verification': True,
                  'requires_user_confirmation': True, 'auto_submit': False}
        if replanning:
            result.update(trip_id=query['trip_id'], base_version=query['formal_version'],
                          event_revision=query['event_revision'], history_revision=query['history_revision'],
                          event_ids=[e['event_id'] for e in query['active_events']],
                          locked_activity_ids=query['locked_activity_ids'], official_version_unchanged=True)
        mutate(result, query)
        events = [
            {'event': 'task_start', 'conversation_id': 'local', 'data': {'executionId': 'mock'}},
            {'event': 'message', 'data': {'node_type': 'End', 'node_id': 'end', 'workflow_name': workflow, 'text': json.dumps(result)}},
            {'event': 'task_end', 'conversation_id': 'local', 'data': {'executionId': 'mock'}}, {'event': 'end'},
        ]
        return httpx.Response(200, headers={'Content-Type': 'text/event-stream'},
                             text=''.join(f'data: {json.dumps(event)}\n\n' for event in events))

    monkeypatch.setattr(agentarts_journey, 'invoke_agentarts', lambda settings, query:
                        invoke_agentarts(settings, query, transport=httpx.MockTransport(upstream)))
    return requests


def test_journey_agentarts_contract_plan_and_replan(client, monkeypatch):
    requests = install_agentarts(monkeypatch)
    body = short_journey()
    result = setup_journey(client, body, journey_engine(datetime.fromisoformat(body['start_date']).date(), real=True))
    assert result['agentarts_status'] == 'validated' and len(requests) == 1
    query = requests[0]
    assert query['schema_version'] == 'travelguard.journey.request.v1'
    assert [s['city'] for s in query['stops']] == ['杭州', '南京']
    assert [l['cost_cny'] for l in query['transfers']] == ['149.99', '110.01', '100.00']
    assert 'fixture:paid:e-ticket' not in json.dumps(query)
    assert result['candidates'][0]['agentarts_option_id']
    assert any(c['profile'].startswith('agentarts-') and c.get('proposal_id') for c in result['candidates'])
    trip = save_v1(client, result)
    assert trip['current_plan']['plan']['journey']['source'] == 'agentarts'
    close_place(client, trip['current_plan']['plan']['activities'][-1], trip)
    adjusted = ok(client.post('/api/trips/test-journey/journey/recommendations'))
    assert adjusted['agentarts_status'] == 'validated' and len(requests) == 2
    assert requests[-1]['affected_stop_ids'] == ['nanjing'] and requests[-1]['event_revision'] == 1
    assert requests[-1]['active_events'][0]['evidence_ref'] == 'verified-event-1'


def test_simulated_city_event_requires_explicit_gate_and_keeps_its_label(client, monkeypatch):
    requests = install_agentarts(monkeypatch)
    monkeypatch.setenv('TRAVELGUARD_AGENTARTS_SIMULATION_ENABLED', 'false')
    body = short_journey()
    result = setup_journey(client, body, journey_engine(datetime.fromisoformat(body['start_date']).date(), real=True))
    trip = save_v1(client, result)
    close_place(client, trip['current_plan']['plan']['activities'][-1], trip, simulation=True)
    endpoint = '/api/trips/test-journey/journey/recommendations'
    assert ok(client.post(endpoint))['agentarts_status'] == 'insufficient_evidence'
    assert len(requests) == 1

    monkeypatch.setenv('TRAVELGUARD_AGENTARTS_SIMULATION_ENABLED', 'true')
    adjusted = ok(client.post(endpoint))
    assert adjusted['agentarts_status'] == 'validated' and adjusted['agentarts_data_mode'] == 'simulation'
    assert len(requests) == 2 and requests[-1]['data_mode'] == 'simulation'
    assert requests[-1]['active_events'][0]['source'] == 'simulation'
    assert requests[-1]['active_events'][0]['evidence_ref'] == 'simulation:verified-event-1'


def test_versioned_workflow_nodes_round_trip_with_actual_backend_queries(client, monkeypatch):
    release = Path(__file__).resolve().parents[2] / 'agentarts' / 'releases' / 'v0.2.6-ab'
    probes = [json.loads(line) for line in (release / 'TravelGuard_Journey_Probes.jsonl').read_text(encoding='utf-8').splitlines()]

    def run_exported_code(batch, query):
        intent = query['intent']
        name = f'WF_Journey{intent.title()}_v026ab_Probe'
        probe = next(row for row in probes if row['resource_name'] == name)
        gate = next(node for node in probe['dsl']['nodes'] if node['type'] == 'Code')
        namespace = {}
        exec(compile(gate['configs']['code'], name, 'exec'), namespace)
        output = namespace['main']({'query': json.dumps(query), 'expected_intent': intent})
        assert output['route'] == 'journey'
        batch.clear()
        batch.update(json.loads(output['result_json']))

    requests = install_agentarts(monkeypatch, run_exported_code)
    body = short_journey()
    planned = setup_journey(client, body, journey_engine(datetime.fromisoformat(body['start_date']).date(), real=True))
    assert planned['agentarts_status'] == 'validated'
    trip = save_v1(client, planned)
    original = trip['current_plan']['plan']
    close_place(client, original['activities'][-1], trip)
    adjusted = ok(client.post('/api/trips/test-journey/journey/recommendations'))
    assert adjusted['agentarts_status'] == 'validated' and adjusted['affected_stop_ids'] == ['nanjing']
    proposed = next(c['plan'] for c in adjusted['candidates'] if c.get('agentarts_option_id'))
    assert proposed['journey']['sections'][0] == original['journey']['sections'][0]
    assert proposed['journey']['transfers'] == original['journey']['transfers']
    assert [query['intent'] for query in requests] == ['plan', 'replan']
    assert all(query['data_mode'] == 'real' for query in requests)  # Provider evidence is mocked by this test.


@pytest.mark.parametrize('invalid', ['fabricated', 'money', 'legacy', 'order'])
def test_journey_agentarts_unusable_response_falls_back(client, monkeypatch, invalid):
    def mutate(batch, _):
        if invalid == 'fabricated':
            batch['options'][0]['stop_choices'][0]['option_id'] = 'invented'
        elif invalid == 'money':
            batch['options'][0]['cost_cny'] = '0.01'
        elif invalid == 'order':
            batch['options'][0]['stop_choices'].reverse()
        else:
            batch['schema_version'] = 'travelguard.plan.v1'

    requests = install_agentarts(monkeypatch, mutate)
    body = short_journey(2)
    result = setup_journey(client, body, journey_engine(datetime.fromisoformat(body['start_date']).date(), real=True))
    assert len(requests) == 1 and result['agentarts_status'] == 'no_usable_candidate'
    assert not result['agentarts_connected'] and any(c.get('proposal_id') for c in result['candidates'])


def test_simulated_evidence_never_reaches_agentarts(client, monkeypatch):
    requests = install_agentarts(monkeypatch)
    body = short_journey(2)
    result = setup_journey(client, body, journey_engine(datetime.fromisoformat(body['start_date']).date()))
    assert result['agentarts_status'] == 'insufficient_evidence' and not requests
