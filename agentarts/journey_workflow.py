"""AgentArts Python 3.9 code node shared by the plan and replan workflows."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from itertools import product
import json
import re


WORKFLOWS = {'plan': 'WF_PlanPipeline', 'replan': 'WF_Replan'}
JOURNEY_REQUEST = 'travelguard.journey.request.v1'
SHANGHAI = timezone(timedelta(hours=8))


def unique_object(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError('duplicate_json_key')
    return value


def reject_constant(_):
    raise ValueError('invalid_json_number')


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[^\s/\\]{1,128}', value):
        raise ValueError('invalid_id')
    return value


def identifiers(values):
    if not isinstance(values, list):
        raise ValueError('invalid_id_list')
    result = [identifier(value) for value in values]
    if len(set(result)) != len(result):
        raise ValueError('duplicate_id')
    return result


def integer(value, minimum=0):
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise ValueError('invalid_integer')
    return value


def cents(value):
    if (not isinstance(value, str) or len(value) > 40
            or not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?(?:[Ee][+-]?[0-9]+)?', value)):
        raise ValueError('invalid_money')
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise ValueError('invalid_money') from None
    if not amount:
        return 0
    if not -2 <= amount.adjusted() <= 24:
        raise ValueError('invalid_money')
    numerator, denominator = amount.as_integer_ratio()
    result, fractions = divmod(numerator * 100, denominator)
    if fractions:
        raise ValueError('invalid_money_precision')
    return result


def calendar_date(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        raise ValueError('invalid_date')
    return date.fromisoformat(value)


def stamp(value):
    # Accept the UTC Z suffix emitted by B on top of Python 3.9's fromisoformat syntax.
    if not isinstance(value, str) or 'T' not in value or len(value) > 40:
        raise ValueError('invalid_timestamp')
    parsed = datetime.fromisoformat(value[:-1] + '+00:00' if value.endswith('Z') else value)
    if parsed.tzinfo is None:
        raise ValueError('timestamp_without_timezone')
    return parsed.astimezone(SHANGHAI)


def response(intent, query, status, reason=None):
    result = {'workflow': WORKFLOWS.get(intent), 'status': status, 'options': [], 'recommended_option_id': None,
              'auto_submit': False, 'requires_backend_verification': True, 'requires_user_confirmation': True}
    if isinstance(query.get('request_id'), str):
        result['request_id'] = query['request_id']
    if query.get('data_mode') in ('real', 'simulation'):
        result['data_mode'] = query['data_mode']
    if query.get('scope') == 'journey' and intent in WORKFLOWS:
        result.update(scope='journey', schema_version=f'travelguard.journey.{intent}.v1')
    if reason:
        result['reason'] = reason
    return result


def stop_windows(query):
    start = calendar_date(query['start_date'])
    finish = calendar_date(query['end_date'])
    if not 1 <= (finish - start).days < 30 or query.get('timezone') != '+08:00':
        raise ValueError('invalid_journey_dates')
    stops, grounded = query['stops'], query['grounded_stops']
    if not isinstance(stops, list) or not isinstance(grounded, list) or not 2 <= len(stops) == len(grounded) <= 6:
        raise ValueError('invalid_stop_count')
    ids = identifiers([stop['stop_id'] for stop in stops])
    if {'origin', 'return'}.intersection(ids) or ids != [stop['stop_id'] for stop in grounded]:
        raise ValueError('grounded_stop_order_mismatch')
    windows = []
    day = start
    for stop in stops:
        days = integer(stop['days'], 1)
        if days > (finish - day).days + 1:
            raise ValueError('stop_dates_mismatch')
        following = day + timedelta(days=days)
        windows.append((day, following - timedelta(days=1)))
        day = following
    if day - timedelta(days=1) != finish:
        raise ValueError('stop_dates_mismatch')
    return ids, windows


def fixed_transfers(query, stop_ids, windows):
    round_trip = query['round_trip']
    if not isinstance(round_trip, bool):
        raise ValueError('invalid_round_trip')
    destinations = stop_ids + (['return'] if round_trip else [])
    expected = list(zip(['origin'] + stop_ids, destinations))
    transfers = query['transfers']
    if not isinstance(transfers, list) or [(leg['from_id'], leg['to_id']) for leg in transfers] != expected:
        raise ValueError('transfer_order_mismatch')
    slots, total = [], cents(query['other_costs_cny'])
    previous_arrival = None
    for index, leg in enumerate(transfers):
        if leg.get('timing') != 'provided' or leg.get('mode') not in ('rail', 'coach', 'driving', 'other'):
            raise ValueError('unconfirmed_transfer')
        depart, arrive = stamp(leg['departure_at']), stamp(leg['arrival_at'])
        arrival_date = windows[index][0] if index < len(windows) else windows[-1][1]
        earliest_departure_date = windows[index - 1][1] if index else windows[0][0]
        if (arrive.date() != arrival_date or not earliest_departure_date <= depart.date() <= arrival_date
                or depart >= arrive or (previous_arrival is not None and depart < previous_arrival)):
            raise ValueError('transfer_time_conflict')
        slots.append((depart, arrive))
        previous_arrival = arrive
        total += cents(leg['cost_cny'])
    return slots, total


def replan_context(query, stop_ids):
    revisions = {'base_version': integer(query['formal_version'], 1),
                 'event_revision': integer(query['event_revision'], 1),
                 'history_revision': integer(query['history_revision'])}
    affected = set(identifiers(query['affected_stop_ids']))
    if not affected or not affected.issubset(stop_ids):
        raise ValueError('invalid_affected_stops')
    locked = identifiers(query['locked_activity_ids'])
    protected = set(identifiers(query['protected_activity_ids']))
    if not set(locked).issubset(protected):
        raise ValueError('missing_locked_activity_protection')
    events = query['active_events']
    if not isinstance(events, list) or not events:
        raise ValueError('missing_active_events')
    ids = identifiers([event['event_id'] for event in events])
    closures, delays = {}, {}
    for event in events:
        ref = event.get('evidence_ref')
        sources = ('reported',) if query['data_mode'] == 'real' else ('reported', 'simulation')
        if (event.get('active') is not True or event.get('verification_status') != 'verified'
                or event.get('source') not in sources or not isinstance(ref, str) or not ref.strip()
                or (query['data_mode'] == 'real' and ref.startswith('simulation:'))
                or integer(event['revision'], 1) > revisions['event_revision']):
            raise ValueError('unverified_or_stale_event')
        if event['kind'] == 'poi_closed':
            poi, cutoff = identifier(event['poi_id']), stamp(event['effective_at'])
            closures[poi] = min(closures.get(poi, cutoff), cutoff)
        elif event['kind'] == 'train_delay':
            activity, earliest = identifier(event['activity_id']), stamp(event['earliest_start_at'])
            delays[activity] = max(delays.get(activity, earliest), earliest)
        else:
            raise ValueError('unsupported_event_kind')
    fields = {**revisions, 'trip_id': identifier(query['trip_id']), 'event_ids': ids,
              'locked_activity_ids': locked, 'official_version_unchanged': True}
    return affected, protected, closures, delays, fields


def grounded_option(option, window, inbound, outbound, closures, delays):
    activities = option['activities']
    if not isinstance(activities, list) or not 1 <= len(activities) <= 60:
        raise ValueError('invalid_grounded_activities')
    ids = identifiers([activity['id'] for activity in activities])
    slots = {}
    previous_end = inbound
    valid = True
    for activity_id, activity in zip(ids, activities):
        poi = identifier(activity['poi_id'])
        start, end = stamp(activity['start_at']), stamp(activity['end_at'])
        booking = activity['booking_required']
        if not isinstance(booking, bool):
            raise ValueError('invalid_booking_fact')
        if not (previous_end <= start < end and window[0] <= start.date() <= end.date() <= window[1]
                and end <= closures.get(poi, end) and start >= delays.get(activity_id, start)):
            valid = False
        slots[activity_id] = (poi, start, end, booking)
        previous_end = end
    station = option['departure_station_arrival_at']
    if outbound is not None:
        if station is None or not previous_end <= stamp(station) <= outbound:
            valid = False
    elif station is not None:
        valid = False
    return {'id': identifier(option['option_id']), 'cost': cents(option['known_cost_cny']), 'slots': slots,
            'walk': integer(option['walking_minutes']), 'travel': integer(option['travel_minutes']), 'valid': valid}


def journey_options(query, intent):
    identifier(query['request_id'])
    if query.get('data_mode') not in ('real', 'simulation'):
        raise ValueError('invalid_data_mode')
    budget = cents(query['budget_cny'])
    if not budget or integer(query['party_size'], 1) > 10:
        raise ValueError('invalid_group_constraints')
    ids, windows = stop_windows(query)
    transfers, fixed_cost = fixed_transfers(query, ids, windows)
    affected, protected, closures, delays, fields = (replan_context(query, ids) if intent == 'replan'
                                                     else (set(ids), set(), {}, {}, {}))
    choices = []
    protected_facts = {}
    for index, stop in enumerate(query['grounded_stops']):
        stop_id = ids[index]
        raw_options = stop['options']
        if not isinstance(raw_options, list) or not 1 <= len(raw_options) <= 3:
            raise ValueError('invalid_option_count')
        option_ids = identifiers([option['option_id'] for option in raw_options])
        if (stop_id not in affected and option_ids != ['keep']) or (stop_id in affected and 'keep' in option_ids):
            raise ValueError('keep_scope_mismatch')
        inbound = transfers[index][1]
        outbound = transfers[index + 1][0] if index + 1 < len(transfers) else None
        city_options = []
        for raw in raw_options:
            option = grounded_option(raw, windows[index], inbound, outbound, closures, delays)
            for activity in protected.intersection(option['slots']):
                fact = (stop_id, option['slots'][activity])
                if protected_facts.setdefault(activity, fact) != fact:
                    raise ValueError('inconsistent_protected_activity')
            if option['valid']:
                city_options.append(option)
        choices.append(city_options)

    ranked = []
    for combination in product(*choices):
        activity_ids = [key for option in combination for key in option['slots']]
        present = set(activity_ids)
        total = fixed_cost + sum(option['cost'] for option in combination)
        if (len(present) != len(activity_ids) or not protected.issubset(present) or not delays.keys() <= present
                or total > budget):
            continue
        score = (total, sum(option['walk'] for option in combination), sum(option['travel'] for option in combination))
        ranked.append((score, tuple(option['id'] for option in combination)))
    if not ranked:
        return {**response(intent, query, 'no_feasible_plan', 'journey_constraints'), **fields}

    result = {**response(intent, query, 'ready_for_backend_verification'), **fields}
    result['options'] = [
        {'option_id': f'journey-{index}', 'screening_status': 'PASS', 'requires_external_actions': [],
         'stop_choices': [{'stop_id': stop_id, 'option_id': option_id} for stop_id, option_id in zip(ids, selection)]}
        for index, (_, selection) in enumerate(sorted(ranked)[:3], 1)
    ]
    result['recommended_option_id'] = result['options'][0]['option_id']
    return result


def main(args: dict) -> dict:
    """Input query is original text. expected_intent is a workflow-local constant."""
    expected = args.get('expected_intent')
    query = {}
    mode = 'invalid'
    try:
        raw = args.get('query')
        if not isinstance(raw, str) or not isinstance(expected, str) or expected not in WORKFLOWS:
            raise ValueError('invalid_workflow_input')
        parsed = json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)
        if not isinstance(parsed, dict):
            raise ValueError('request_must_be_object')
        query = parsed
        intent = query.get('intent')
        if intent != expected:
            raise ValueError('intent_mismatch')
        if 'scope' not in query and 'grounded_stops' not in query and query.get('schema_version') in (
            None, f'travelguard.{expected}.v1',
        ):
            return {'route': 'single', 'result_json': ''}
        if query.get('scope') != 'journey' or query.get('schema_version') != JOURNEY_REQUEST:
            raise ValueError('unsupported_scope_or_schema')
        result = journey_options(query, expected)
        mode = 'journey'
    except (KeyError, TypeError, OverflowError, RecursionError, ValueError):
        valid_intent = expected if isinstance(expected, str) else None
        result = response(valid_intent, query, 'needs_information', 'invalid_journey_request')
    return {'route': mode, 'result_json': json.dumps(result, ensure_ascii=False, separators=(',', ':'))}
