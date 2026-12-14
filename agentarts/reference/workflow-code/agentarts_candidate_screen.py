"""AgentArts code node for screening candidate itineraries before FastAPI validation."""

import json
import re
from datetime import datetime, timedelta


def read_object(value):
    for _ in range(4):
        if isinstance(value, dict):
            if len(value) == 1 and next(iter(value)) in {
                'response_content', 'responseContent', 'result_json', 'result',
            }:
                value = next(iter(value.values()))
                continue
            return value
        if not isinstance(value, str) or len(value) > 500_000:
            break
        try:
            value = json.loads(value, parse_constant=reject_constant)
        except (ValueError, RecursionError):
            break
    return None


def reject_constant(value):
    raise ValueError(value)


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r'[^\s/\\]{1,128}', value) is not None


def timestamp(value):
    if not isinstance(value, str) or 'T' not in value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed if parsed.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def cents(value):
    if not isinstance(value, str) or re.fullmatch(r'[0-9]{1,12}(\.[0-9]{1,2})?', value) is None:
        raise ValueError('expected a non-negative CNY decimal string')
    whole, _, fraction = value.partition('.')
    return int(whole) * 100 + int(fraction.ljust(2, '0'))


def yuan(value):
    whole, fraction = divmod(abs(value), 100)
    return f'{"-" if value < 0 else ""}{whole}.{fraction:02d}'


def objects(value):
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def messages(value):
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def unique_records(rows, key):
    if not isinstance(rows, list):
        raise ValueError(key)
    index = {}
    for row in rows:
        if not isinstance(row, dict) or not identifier(row.get(key)) or row[key] in index:
            raise ValueError(key)
        index[row[key]] = row
    return index


def financial_snapshot(plan):
    ledger = {}
    totals = dict(paid=0, planned=0, received=0, pending=0)
    for field, states in (('charges', ('paid', 'planned')), ('refunds', ('received', 'pending'))):
        for key, row in unique_records(plan.get(field), 'id').items():
            state = row.get('status')
            if key in ledger or state not in states:
                raise ValueError(field)
            amount = cents(row.get('amount_cny'))
            ledger[key] = (state, amount)
            totals[state] += amount
    if totals['received'] > totals['paid']:
        raise ValueError('received refunds exceed paid charges')
    return ledger, totals


def budget_check(option, request, baseline, activities, route_ids):
    issues = []
    result = {'status': 'UNKNOWN', 'known_total_cny': None, 'remaining_cny': None,
              'delta_cny': None, 'pending_refunds_cny': None, 'issues': issues}
    try:
        ledger, totals = financial_snapshot(option)
        constraints = request.get('constraints') or {}
        limit = cents(constraints.get('budget_cny', request.get('budget_cny')))
        old, old_totals = financial_snapshot(baseline) if baseline else ({}, None)
    except (ValueError, AttributeError) as exc:
        issues.append('invalid_or_missing_ledger: ' + str(exc))
        return result

    old_refs = baseline.get('financial_evidence', {}) if baseline else {}
    candidate_refs = option.get('financial_evidence') or {}
    locked_states = ('paid', 'received', 'pending')
    immutable = {key: row for key, row in old.items() if row[0] in locked_states}
    if not isinstance(old_refs, dict) or not isinstance(candidate_refs, dict) or any(
        ledger.get(key) != row or old_refs.get(key) != candidate_refs.get(key)
        for key, row in immutable.items()
    ) or any(key not in immutable for key, row in ledger.items() if row[0] in locked_states):
        result['status'] = 'FAIL'
        issues.append('protected_financial_record_changed')
        return result

    known = totals['paid'] + totals['planned'] - totals['received']
    result['known_total_cny'] = yuan(known)
    result['pending_refunds_cny'] = yuan(totals['pending'])
    cost_sources = {}
    selected_pois = {row.get('poi_id') for row in activities if identifier(row.get('poi_id'))}
    try:
        cost_sources = unique_records(request.get('cost_evidence'), 'id')
    except ValueError:
        issues.append('missing_or_invalid_cost_evidence')
    for key, row in ledger.items():
        if row[0] != 'planned' or old.get(key) == row:
            continue
        source = cost_sources.get(key, {})
        try:
            supported = (source.get('status') == 'planned' and cents(source.get('amount_cny')) == row[1]
                         and bool(source.get('evidence_ref'))
                         and ('poi_id' not in source or source['poi_id'] in selected_pois)
                         and ('leg_id' not in source or source['leg_id'] in route_ids))
        except ValueError:
            supported = False
        if not supported:
            issues.append('unsupported_cost:' + key)
    for key, source in cost_sources.items():
        if source.get('drop_if_unselected') is True and 'poi_id' in source:
            if source['poi_id'] not in selected_pois and key in ledger:
                issues.append('unselected_cost_retained:' + key)
        if source.get('required_when_selected') is True:
            selected = source.get('poi_id') in selected_pois or source.get('leg_id') in route_ids
            if selected and key not in ledger:
                issues.append('selected_cost_missing:' + key)
    if any(key not in cost_sources or cost_sources[key].get('drop_if_unselected') is not True
           or cost_sources[key].get('poi_id') in selected_pois
           for key, row in old.items() if row[0] == 'planned' and key not in ledger):
        issues.append('removed_planned_cost_without_evidence')
    if request.get('cost_complete') is not True:
        issues.append('cost_coverage_unconfirmed')
    if issues:
        return result
    result['status'] = 'PASS' if known <= limit else 'FAIL'
    result['remaining_cny'] = yuan(limit - known)
    if old_totals is not None:
        before = old_totals['paid'] + old_totals['planned'] - old_totals['received']
        result['delta_cny'] = yuan(known - before)
    return result


def nonnegative_minutes(value):
    return type(value) is int and 0 <= value <= 43_200


def validate_option(option, request, baseline, events):
    failures, missing = [], []
    constraints = request.get('constraints') or {}
    activities = option.get('proposed_schedule' if baseline else 'activities')
    candidates = []
    by_id = {}
    baseline_activities = {row.get('id'): row for row in objects((baseline or {}).get('activities'))
                           if identifier(row.get('id'))}
    fixed = objects(request.get('fixed_activities'))
    fixed_by_id = {row['activity_id']: row for row in fixed if identifier(row.get('activity_id'))}
    for old_id in messages(request.get('fixed_activity_ids')) + messages(request.get('locked_activity_ids')):
        if old_id not in baseline_activities:
            missing.append('missing_protected_activity:' + old_id)
        else:
            fixed_by_id[old_id] = baseline_activities[old_id]
    places = {row.get('poi_id'): row for scope in ('candidate_activities', 'optional_activities', 'fixed_activities')
              for row in objects(request.get(scope)) if identifier(row.get('poi_id'))}
    protected_pois = set(messages(request.get('required_booking_pois')))
    protected_pois.update(row.get('poi_id') for row in baseline_activities.values()
                          if row.get('booking_required') is True and identifier(row.get('poi_id')))
    try:
        rows = objects(activities)
        if not rows or len(rows) != len(activities):
            raise ValueError('activities')
    except (TypeError, ValueError):
        rows = []
        missing.append('complete_activities_required')

    for row in rows:
        new_id, model_id, poi = (row.get(key) for key in ('candidate_activity_id', 'activity_id', 'poi_id'))
        if new_id is not None and (not identifier(new_id) or model_id != new_id or new_id in baseline_activities or poi == new_id):
            failures.append('invalid_candidate_activity_id')
            continue
        aid = new_id or model_id
        if not identifier(aid) or aid in by_id or aid == poi:
            failures.append('invalid_or_duplicate_activity_id')
            continue
        if aid not in baseline_activities and aid not in fixed_by_id and new_id is None:
            failures.append('new_activity_missing_candidate_id:' + aid)
        if not identifier(poi) or (poi not in places and poi != baseline_activities.get(aid, {}).get('poi_id')):
            missing.append('unverified_poi:' + aid)
        start = timestamp(row.get('start_time' if baseline else 'start_at'))
        end = timestamp(row.get('end_time' if baseline else 'end_at'))
        if start is None or end is None:
            missing.append('unverified_activity_time:' + aid)
        elif end <= start:
            failures.append('invalid_activity_time:' + aid)
        original = baseline_activities.get(aid, {})
        unchanged = bool(original) and (poi, start, end) == (
            original.get('poi_id'), timestamp(original.get('start_at')), timestamp(original.get('end_at')),
        )
        fact = original if unchanged else places.get(poi, {})
        evidence = set(messages(fact.get('evidence_refs')))
        if unchanged:
            original_reference = (baseline.get('activity_evidence') or {}).get(aid)
            if isinstance(original_reference, str) and original_reference:
                evidence.add(original_reference)
        provenance = set(messages(row.get('evidence_refs')))
        known_start, known_end = timestamp(fact.get('start_at')), timestamp(fact.get('end_at'))
        known_open = (fact.get('opening_status') == 'confirmed_open'
                      and None not in (known_start, known_end, start, end)
                      and known_start <= start < end <= known_end)
        if row.get('opening_status') == 'confirmed_closed' or fact.get('opening_status') == 'confirmed_closed':
            failures.append('closed_activity:' + aid)
        elif row.get('opening_status') != 'confirmed_open' or not known_open or not (evidence & provenance):
            missing.append('unverified_opening:' + aid)
        if poi in protected_pois and row.get('booking_required') is False:
            failures.append('booking_requirement_removed:' + aid)
        if type(row.get('booking_required')) is not bool or row['booking_required'] is not fact.get('booking_required'):
            missing.append('unverified_booking_rule:' + aid)
        elif row['booking_required'] and (row.get('booking_status') != 'confirmed' or fact.get('booking_status') != 'confirmed'):
            missing.append('unverified_booking:' + aid)
        if baseline and row.get('booking_status') == 'confirmed' and (not unchanged or original.get('booking_status') != 'confirmed'):
            failures.append('new_booking_claim:' + aid)
        previous = candidates[-1] if candidates else None
        if previous and start and previous['end'] and start < previous['end']:
            failures.append('activity_overlap:' + aid)
        record = {'activity_id': aid, 'poi_id': poi, 'start': start, 'end': end, 'row': row}
        candidates.append(record)
        by_id[aid] = record

    base_refs = (baseline or {}).get('activity_evidence') or {}
    new_refs = option.get('activity_evidence') or {}
    for aid, original in fixed_by_id.items():
        actual = by_id.get(aid)
        if actual is None or (actual['poi_id'], actual['start'], actual['end']) != (
            original.get('poi_id'), timestamp(original.get('start_at')), timestamp(original.get('end_at')),
        ) or any(actual['row'].get(field) != original[field] for field in (
            'opening_status', 'booking_required', 'booking_status',
        ) if field in original):
            failures.append('protected_activity_changed:' + aid)
        elif original is baseline_activities.get(aid) and base_refs.get(aid) != new_refs.get(aid):
            failures.append('protected_activity_evidence_changed:' + aid)

    for event in events:
        eid = event['event_id']
        if event.get('verification_status') != 'verified':
            missing.append('unverified_event:' + eid)
            continue
        if event['kind'] == 'poi_closed':
            closed = timestamp(event.get('effective_at'))
            for act in candidates:
                if act['poi_id'] == event.get('poi_id') and closed and act['end'] and act['end'] > closed:
                    failures.append('poi_closure_unhandled:' + eid)
        elif event['kind'] == 'train_delay':
            changed = by_id.get(event.get('activity_id'))
            original = baseline_activities.get(event.get('activity_id'))
            earliest = timestamp(event.get('earliest_start_at'))
            if not changed or not original or changed['poi_id'] != original.get('poi_id') or (
                earliest and changed['start'] and changed['start'] < earliest
            ):
                failures.append('train_delay_unhandled:' + eid)

    def endpoints(act):
        return (act['activity_id'], act['poi_id'])

    limit = constraints.get('max_walking_minutes_per_leg')
    modes = request.get('allowed_modes')
    selected = objects(option.get('travel_legs'))
    known = objects(request.get('travel_legs')) + objects(request.get('transfers'))
    try:
        known_legs = unique_records(known, 'leg_id')
    except ValueError:
        known_legs = {}
        missing.append('invalid_or_duplicate_route_evidence')
    routes = {}
    for selected_leg in selected:
        key = selected_leg.get('leg_id')
        if not identifier(key) or key in routes or key not in known_legs:
            missing.append('unknown_or_duplicate_leg')
            continue
        known_leg = known_legs[key]
        if known_leg.get('from_id', known_leg.get('from')) != selected_leg.get('from_id') or known_leg.get('to_id', known_leg.get('to')) != selected_leg.get('to_id'):
            failures.append('route_endpoints_changed:' + key)
            continue
        if known_leg.get('mode') != selected_leg.get('mode') or (
            known_leg.get('kind') and known_leg.get('kind') != selected_leg.get('kind')
        ):
            failures.append('route_mode_changed:' + key)
            continue
        if not (set(messages(known_leg.get('evidence_refs'))) & set(messages(selected_leg.get('evidence_refs')))):
            missing.append('route_evidence_missing:' + key)
        if isinstance(modes, list) and selected_leg.get('kind') != 'intercity' and selected_leg.get('mode') not in modes:
            failures.append('travel_mode_not_allowed:' + key)
        travel, walk = known_leg.get('travel_minutes'), known_leg.get('walking_minutes')
        if not nonnegative_minutes(travel) or (limit is not None and not nonnegative_minutes(walk)):
            missing.append('unverified_route_duration:' + key)
            continue
        if nonnegative_minutes(walk) and (walk > travel or (nonnegative_minutes(limit) and walk > limit)):
            failures.append('walking_limit_or_duration:' + key)
        if travel != selected_leg.get('travel_minutes') or walk != selected_leg.get('walking_minutes'):
            failures.append('route_duration_changed:' + key)
        routes[key] = (selected_leg, travel, known_leg)

    for origin, destination in zip(candidates, candidates[1:]):
        legs = [(leg, travel) for leg, travel, _ in routes.values()
                if leg.get('from_id') in endpoints(origin) and leg.get('to_id') in endpoints(destination)]
        if len(legs) != 1:
            missing.append('unverified_connection:' + destination['activity_id'])
        elif origin['end'] and destination['start'] and origin['end'] + timedelta(minutes=legs[0][1]) > destination['start']:
            failures.append('insufficient_connection_time:' + destination['activity_id'])

    arrival = None
    deadline = timestamp(constraints.get('return_deadline'))
    station = constraints.get('return_station_id')
    if constraints.get('return_deadline_kind') not in (None, 'station_arrival'):
        missing.append('unsupported_return_deadline_kind')
    elif constraints.get('return_deadline') is not None:
        if deadline is None or not candidates or not station:
            missing.append('return_station_or_deadline_missing')
        else:
            last = candidates[-1]
            legs = [(minutes, original) for leg, minutes, original in routes.values()
                    if leg.get('from_id') in endpoints(last) and leg.get('to_id') == station]
            if len(legs) != 1 or last['end'] is None:
                missing.append('unverified_return_leg')
            else:
                minutes, original = legs[0]
                depart = timestamp(original.get('departure_at')) or last['end']
                available = depart + timedelta(minutes=minutes)
                arrival = timestamp(original.get('arrival_at')) or available
                if depart < last['end'] or arrival < available or arrival > deadline:
                    failures.append('return_station_deadline_or_connection')
    check = {'status': 'FAIL' if failures else 'UNKNOWN' if missing else 'PASS',
             'issues': list(dict.fromkeys(failures + missing)),
             'arrival_at_return_station': arrival.isoformat() if arrival else None}
    return check, candidates, set(routes)


def screen(request, model):
    issues = []
    request = request or {}
    mode = request.get('data_mode')
    baseline = request.get('current_plan')
    operation = 'replan' if 'current_plan' in request else 'plan'
    result = {'schema_version': 'travelguard.agentarts.v1', 'operation': operation, 'data_mode': mode,
              'status': 'UNKNOWN', 'trip_state': None, 'event_impacts': [], 'options': [], 'issues': issues,
              'requires_fastapi_validation': True, 'auto_submit': False}
    if model is None or mode not in ('real', 'simulation') or mode != model.get('data_mode') or not isinstance(request.get('constraints', {}), dict):
        issues.append('invalid_input_or_model_output')
        return result

    events = []
    if operation == 'replan':
        binding = {key: request.get(key) for key in ('trip_id', 'event_revision', 'history_revision')}
        binding['base_version'] = request.get('formal_version')
        try:
            events = list(unique_records(request.get('active_events'), 'event_id').values())
            if any(e.get('active') is not True or e.get('kind') not in ('train_delay', 'poi_closed') for e in events):
                raise ValueError('unsupported_or_inactive_event')
            for event in events:
                subject, instant = ('poi_id', 'effective_at') if event['kind'] == 'poi_closed' else ('activity_id', 'earliest_start_at')
                if not identifier(event.get(subject)) or timestamp(event.get(instant)) is None:
                    raise ValueError('event_facts_missing')
            if not isinstance(baseline, dict) or not identifier(binding['trip_id']) or any(
                type(binding[key]) is not int or binding[key] < minimum
                for key, minimum in (('base_version', 1), ('event_revision', 0), ('history_revision', 0))
            ) or not isinstance(request.get('locked_activity_ids'), list):
                raise ValueError('formal_state_incomplete')
            event_ids = [e['event_id'] for e in events]
            result['trip_state'] = dict(binding, handled_event_ids=event_ids)
            output_ids = model.get('event_ids')
            if not isinstance(output_ids, list) or any(not identifier(x) for x in output_ids) or sorted(event_ids) != sorted(output_ids) or any(
                type(model.get(key)) is not type(value) or model.get(key) != value for key, value in binding.items()
            ):
                raise ValueError('model_formal_state_mismatch')
        except ValueError as exc:
            issues.append(str(exc))
            return result
        try:
            impacts = unique_records(model.get('event_impacts'), 'event_id')
            if set(impacts) != set(event_ids):
                raise ValueError('event_impact_coverage_mismatch')
        except ValueError as exc:
            issues.append(str(exc))
            return result
        result['event_impacts'] = list(impacts.values())

    try:
        options = unique_records(model.get('options'), 'option_id')
    except ValueError:
        issues.append('invalid_or_duplicate_option_id')
        return result
    if len(options) > 3:
        issues.append('too_many_candidates')
        return result
    issues.extend(messages(model.get('missing_information')))
    signatures = set()
    candidate_ids = set()
    for option_id, option in options.items():
        try:
            check, acts, route_ids = validate_option(option, request, baseline, events)
            budget = budget_check(option, request, baseline, acts, route_ids)
        except (AttributeError, TypeError, ValueError, OverflowError):
            issues.append('invalid_candidate:' + option_id)
            continue
        signature = tuple((row['poi_id'], row['start'], row['end']) for row in acts) + tuple(sorted(route_ids))
        if signature in signatures:
            issues.append('duplicate_itinerary:' + option_id)
            continue
        signatures.add(signature)
        ids = {row['activity_id'] for row in acts if row['row'].get('candidate_activity_id') is not None}
        if ids & candidate_ids:
            check['status'] = 'FAIL'
            check['issues'].append('candidate_activity_id_reused_across_options')
        candidate_ids.update(ids)
        pending = messages(option.get('missing_information')) + messages(option.get('requires_external_actions'))
        statuses = (budget['status'], check['status'])
        state = 'FAIL' if 'FAIL' in statuses else 'UNKNOWN' if pending or statuses != ('PASS', 'PASS') else 'PASS'
        option = {key: value for key, value in option.items()
                  if key not in ('budget_result', 'verify_result', 'additional_estimated_cost_cny', 'auto_submit')}
        if check['arrival_at_return_station'] is not None:
            option['arrival_at_return_station'] = check['arrival_at_return_station']
        result['options'].append({'option_id': option_id, 'status': state, 'candidate': option,
                                  'budget': budget, 'constraints': check, 'pending': pending})
    states = {option['status'] for option in result['options']}
    result['status'] = 'PASS' if 'PASS' in states else 'UNKNOWN' if 'UNKNOWN' in states or not states else 'FAIL'
    return result


def main(args: dict) -> dict:
    context = read_object(args.get('context_json')) or {}
    request = read_object(args.get('query')) if 'query' in args else read_object(context.get('request'))
    model = read_object(args.get('model_result')) if 'model_result' in args else read_object(context.get('plan_result'))
    return {'result_json': json.dumps(screen(request, model), ensure_ascii=False,
                                     separators=(',', ':'), allow_nan=False)}
