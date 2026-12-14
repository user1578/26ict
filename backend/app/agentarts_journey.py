"""Versioned AgentArts handoff for the whole journey, with B-owned plan facts."""

from datetime import datetime, timezone
import os
import re
from uuid import uuid4

from .agentarts_client import AgentArtsError, AgentArtsSettings, invoke_agentarts
from .agentarts_planning import _matches_request, _real_source
from .agentarts_response import AgentArtsExecutionError, parse_agentarts_response
from .journey_plans import assemble_journey_choice, city_charge_id


def grounded(plan):
    journey = plan['journey']
    return all(_real_source(leg['selected']['evidence']) for section in journey['sections'] for leg in section['legs']) and all(
        _real_source(day['rules']['evidence']) and day['weather'] and _real_source(day['weather']['evidence'])
        for section in journey['sections'] for day in section['days']
    ) and all(leg['timing'] == 'provided' or _real_source(leg['evidence'] or {}) for leg in journey['transfers'])


def build_journey_query(bundle, choices, trip=None, data_mode='real'):
    body = bundle['input']
    query = {
        'schema_version': 'travelguard.journey.request.v1', 'scope': 'journey',
        'intent': 'replan' if trip else 'plan', 'request_id': uuid4().hex, 'data_mode': data_mode,
        'start_date': body['start_date'], 'end_date': body['end_date'], 'timezone': '+08:00',
        'origin': {'name': body['origin']['name']}, 'party_size': body['party_size'], 'budget_cny': body['budget_cny'],
        'round_trip': body['round_trip'], 'keywords': body['keywords'], 'stay_together': body['stay_together'],
        'allowed_modes': body['allowed_modes'], 'max_walking_minutes_per_leg': body['max_walking_minutes_per_leg'],
        'stops': [{key: stop[key] for key in ('stop_id', 'name', 'city', 'days')} for stop in body['stops']],
        'transfers': [{key: leg[key] for key in ('from_id', 'to_id', 'mode', 'departure_at', 'arrival_at', 'cost_cny', 'timing')}
                      for leg in choices[0]['plan']['journey']['transfers']],
        'grounded_stops': [{'stop_id': stop['stop_id'], 'options': []} for stop in body['stops']],
    }
    query['other_costs_cny'] = body['other_costs_cny']
    for index, stop in enumerate(query['grounded_stops']):
        seen = set()
        for candidate in choices:
            option = candidate['selected'][index] or 'keep'
            if option in seen:
                continue
            seen.add(option)
            plan = candidate['plan']
            by_id = {a['id']: a for a in plan['activities']}
            section = plan['journey']['sections'][index]
            cost = next(c['amount_cny'] for c in plan['charges'] if c['id'] == city_charge_id(index))
            stop['options'].append({
                'option_id': option, 'known_cost_cny': cost, 'departure_station_arrival_at': section['station_arrival_at'],
                'walking_minutes': sum(leg['selected']['walking_minutes'] for leg in section['legs']),
                'travel_minutes': sum(leg['selected']['duration_minutes'] for leg in section['legs']),
                'activities': [{key: by_id[day['activity_id']][key] for key in ('id', 'poi_id', 'start_at', 'end_at', 'booking_required')}
                               | {'name': day['place']['name']} for day in section['days']],
            })
    if trip:
        now = datetime.now(timezone.utc)
        event_prefix = 'simulation:' if data_mode == 'simulation' else ''
        query.update(
            trip_id=trip.trip_id, formal_version=trip.current_version, event_revision=trip.event_revision,
            history_revision=trip.history_revision, locked_activity_ids=trip.locked_activity_ids,
            affected_stop_ids=bundle['affected_stop_ids'],
            protected_activity_ids=[a.id for a in trip.current_plan.plan.activities
                                    if a.end_at <= now or a.booking_status == 'confirmed' or a.id in trip.locked_activity_ids],
            active_events=[{**e.model_dump(mode='json'), 'evidence_ref': f'{event_prefix}verified-event-{i}'}
                           for i, e in enumerate((e for e in trip.events if e.active), 1)],
        )
    return query


def match_journey_options(batch, query):
    if batch.get('scope') != 'journey' or not _matches_request(batch, query):
        return []
    options = batch['options']
    allowed = [{row['option_id'] for row in stop['options']} for stop in query['grounded_stops']]
    if not 1 <= len(options) <= 3:
        return []
    matched = []
    for option in options:
        if (set(option) != {'option_id', 'stop_choices', 'screening_status', 'requires_external_actions'}
                or not isinstance(option['option_id'], str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', option['option_id'])
                or not isinstance(option['stop_choices'], list) or len(option['stop_choices']) != len(allowed)
                or option['screening_status'] != 'PASS' or option['requires_external_actions'] != []):
            return []
        selection = []
        for chosen, stop, ids in zip(option['stop_choices'], query['grounded_stops'], allowed, strict=True):
            if (not isinstance(chosen, dict) or set(chosen) != {'stop_id', 'option_id'}
                    or chosen['stop_id'] != stop['stop_id'] or not isinstance(chosen['option_id'], str)
                    or chosen['option_id'] not in ids):
                return []
            selection.append(None if chosen['option_id'] == 'keep' else chosen['option_id'])
        matched.append((option['option_id'], tuple(selection)))
    option_ids = {key for key, _ in matched}
    if len(option_ids) != len(options) or len({selected for _, selected in matched}) != len(options):
        return []
    first = batch.get('recommended_option_id')
    if not isinstance(first, str) or first not in option_ids:
        return []
    return sorted(matched, key=lambda option: option[0] != first)


def journey_event_mode(trip):
    if trip is None:
        return 'real'
    events = [event for event in trip.events if event.active]
    if not events or any(event.verification_status != 'verified' for event in events):
        return None
    if all(event.source == 'reported' and not event.evidence_ref.startswith('simulation:') for event in events):
        return 'real'
    if (os.getenv('TRAVELGUARD_AGENTARTS_SIMULATION_ENABLED', '').strip().lower() == 'true'
            and all(event.source == 'simulation' and event.evidence_ref.startswith('simulation:') for event in events)):
        return 'simulation'
    return None


def recommend_journey_with_agentarts(bundle, trip=None):
    if not all(os.getenv(key, '').strip().lower() == 'true' for key in
               ('TRAVELGUARD_AGENTARTS_ENABLED', 'TRAVELGUARD_AGENTARTS_JOURNEY_ENABLED')):
        return bundle
    choices = [candidate for candidate in bundle['candidates'] if candidate['plan'] and grounded(candidate['plan'])]
    data_mode = journey_event_mode(trip)
    if not choices or data_mode is None:
        return {**bundle, 'agentarts_status': 'insufficient_evidence'}
    try:
        settings = AgentArtsSettings.from_env()
    except AgentArtsError:
        return {**bundle, 'agentarts_status': 'not_configured'}

    query = build_journey_query(bundle, choices, trip, data_mode)
    trace_id = None
    try:
        invocation = invoke_agentarts(settings, query)
        trace_id = invocation.trace_id
        batch = parse_agentarts_response(invocation.content_type, invocation.body, journey=True)
        options = match_journey_options(batch, query)
    except AgentArtsExecutionError:
        return {**bundle, 'agentarts_status': 'execution_failed', 'agentarts_trace_id': trace_id}
    except AgentArtsError:
        options = []
    if not options:
        return {**bundle, 'agentarts_status': 'no_usable_candidate', 'agentarts_trace_id': trace_id}

    ranked = []
    for key, selected in options:
        row = assemble_journey_choice(bundle, f'agentarts-{key}', selected, trip)
        if not row:
            continue
        plan = {**row['plan'], 'journey': {**row['plan']['journey'], 'source': 'agentarts'}}
        ranked.append({**row, 'plan': plan, 'agentarts_option_id': key})
    if not ranked:
        return {**bundle, 'agentarts_status': 'needs_verification', 'agentarts_trace_id': trace_id}
    accepted = {row['profile'] for row in ranked}
    ranked.extend(row for row in bundle['candidates'] if row['profile'] not in accepted)
    return {**bundle, 'agentarts_connected': True, 'agentarts_status': 'validated',
            'agentarts_trace_id': trace_id, 'agentarts_data_mode': data_mode, 'candidates': ranked}
