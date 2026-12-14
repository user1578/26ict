"""Build one formal plan from the chosen city options and grounded transfers."""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.encoders import jsonable_encoder

from .journey import JourneyInput
from .logic import calculate_budget
from .recommendations import RecommendationInput, json_value
from .schemas import Check, Status, ValidatePlanResult
from .travel_schemas import JourneySection, JourneySnapshot, TravelPlan, TripConstraints, TripView
from .travel_validation import affected_journey_sections, budget_input, validate_snapshot


def city_charge_id(index):
    return f'journey-city-{index + 1}'


def journey_constraints(body, transfers):
    return TripConstraints(budget_cny=body.budget_cny,
                           max_walking_minutes_per_leg=body.max_walking_minutes_per_leg,
                           return_deadline=transfers[-1]['arrival_at'] if body.round_trip else None)


def section_plan(segment, row, index, *, already_scoped):
    ids = {item['id']: item['id'] if already_scoped else f's{index + 1}-{item["id"]}'
           for item in row['plan']['activities']}
    legs = [{**leg, 'activity_id': ids.get(leg['activity_id']), 'options': None} for leg in row['legs']]
    activities = [{**item, 'id': ids[item['id']]} for item in row['plan']['activities']]
    # The inbound station-to-visit leg is measured even when this is a city's first activity.
    first = legs[0]['selected']
    activities[0].update(transport_minutes_from_previous=first['duration_minutes'],
                         walking_minutes_from_previous=first['walking_minutes'])
    section = JourneySection(
        stop_id=segment['stop_id'], activity_ids=list(ids.values()), visit_start=segment['visit_start'],
        visit_end=segment['visit_end'], local_input=segment['planning']['input'],
        station_arrival_at=row['plan']['arrival_at_return_station'], legs=legs,
        days=[{**day, 'activity_id': ids[day['activity_id']]} for day in row['days']],
    )
    return section, activities, {ids[key]: ref for key, ref in row['plan']['activity_evidence'].items()}


def compose_journey_candidates(body, bundle, trip=None, changed_stops=()):
    """Only B-generated, globally verified schedules become selectable proposals."""
    transfers, segments = bundle['transfers'], bundle['segments']
    previous = trip.current_plan.plan if trip else None
    constraints = journey_constraints(body, transfers) if trip is None else trip.constraints
    transport_ready = all(leg['timing'] == 'provided' and leg['mode'] and leg['cost_cny'] is not None
                          for leg in transfers) and body.other_costs_cny is not None
    if previous:
        base_plan = previous.model_dump(mode='json')
        fixed_charges = {charge['id']: charge for charge in base_plan['charges']}
        financial = base_plan['financial_evidence'].copy()
        refunds = base_plan['refunds']
    else:
        fixed_charges, financial, refunds = {}, {}, []
        for index, leg in enumerate(transfers, 1):
            if leg['cost_cny'] is None:
                continue
            key = f'journey-transfer-{index}'
            receipt = leg['paid_evidence_ref']
            fixed_charges[key] = {'id': key, 'amount_cny': leg['cost_cny'], 'status': 'paid' if receipt else 'planned'}
            financial[key] = receipt or 'journey:user-provided-transfer-cost'
        if body.other_costs_cny is not None:
            fixed_charges['journey-shared'] = {'id': 'journey-shared', 'amount_cny': str(body.other_costs_cny), 'status': 'planned'}
            financial['journey-shared'] = 'journey:user-provided-shared-estimate'

    for choice in bundle['candidates']:
        checks = [Check(name='journey_input', status=Status.PASS if transport_ready else Status.UNKNOWN,
                        detail='已取得各段的方式、起止时间与整团费用，其他费用已填写' if transport_ready
                        else '请补齐各段跨城方式、确认时间、费用及全程其他费用')]
        plan_sections, activities = [], []
        facts, charges, money_refs = {}, fixed_charges.copy(), financial.copy()
        for index, (segment, profile) in enumerate(zip(segments, choice['selected'], strict=True)):
            stop_id = segment['stop_id']
            if previous and stop_id not in changed_stops:
                section = previous.journey.sections[index]
                plan_sections.append(section)
                activities.extend(a for a in base_plan['activities'] if a['id'] in section.activity_ids)
                facts.update({key: base_plan['activity_evidence'][key] for key in section.activity_ids})
                continue
            local = segment['planning']
            row = next((option for option in local['candidates'] if option['profile'] == profile), None) if local else None
            status = row['validation']['overall'] if row else Status.UNKNOWN
            checks.append(Check(name=f'journey_stop:{stop_id}', status=status,
                                detail=f'{body.stops[index].name}的日期、天气、开闭馆、预约、费用与城内交通核验：{status}'))
            if status != Status.PASS or not row['cost_complete']:
                continue
            key = city_charge_id(index)
            if key in charges and charges[key]['status'] != 'planned':
                checks.append(Check(name='journey_cost_reconciliation', status=Status.UNKNOWN,
                                    detail='受影响城市的既有付款与新费用需对账'))
                continue
            section, items, refs = section_plan(segment, row, index, already_scoped=previous is not None)
            plan_sections.append(section)
            activities.extend(items)
            facts.update(refs)
            charges[key] = {'id': key, 'amount_cny': row['known_cost_cny'], 'status': 'planned'}
            money_refs[key] = 'journey:city-route-and-ticket-estimate'

        if choice['budget_exceeded']:
            checks.append(Check(name='journey_budget', status=Status.FAIL, detail='全程已知费用超过总预算'))
        if transport_ready and len(plan_sections) == len(segments):
            plan = TravelPlan(
                activities=activities, charges=list(charges.values()), refunds=refunds, activity_evidence=facts,
                financial_evidence=money_refs, arrival_at_return_station=constraints.return_deadline,
                journey=JourneySnapshot(input=json_value(body), transfers=jsonable_encoder(transfers), sections=plan_sections),
            )
            validation = validate_snapshot(plan, constraints, trip.events if trip else [], trip.locked_activity_ids if trip else [], previous)
            checks.extend(validation.checks)
        else:
            plan = None
        statuses = {check.status for check in checks}
        overall = Status.FAIL if Status.FAIL in statuses else Status.UNKNOWN if plan is None or Status.UNKNOWN in statuses else Status.PASS
        choice['validation'] = json_value(ValidatePlanResult(overall=overall, checks=checks))
        choice['status'] = 'conflict' if overall == Status.FAIL else 'review'
        choice['plan'] = json_value(plan) if overall == Status.PASS else None
    bundle['candidates'].sort(key=lambda choice: {'PASS': 0, 'UNKNOWN': 1, 'FAIL': 2}[choice['validation']['overall']])
    return bundle


def assemble_journey_choice(bundle, profile, selected, trip=None):
    original = next((row for row in bundle['candidates'] if tuple(row['selected']) == tuple(selected)), None)
    if original:
        return original if original['plan'] else None
    body = JourneyInput.model_validate(bundle['input'])
    row = {'profile': profile, 'selected': selected, 'label': '多城组合方案',
           'reason': '根据各站可行日程组合，由 B 核对全程衔接和预算。', 'budget_exceeded': False}
    compose_journey_candidates(body, {**bundle, 'candidates': [row]}, trip, bundle.get('affected_stop_ids', ()))
    if not row['plan']:
        return None
    plan = TravelPlan.model_validate(row['plan'])
    budget = calculate_budget(budget_input(plan, journey_constraints(body, bundle['transfers'])))
    row.update(known_cost_cny=format(budget.conservative_total_cny, '.2f'), cost_complete=True,
               known_local_cny=format(sum(c.amount_cny for c in plan.charges if c.id.startswith('journey-city-')), '.2f'),
               known_transfer_cny=format(sum(c.amount_cny for c in plan.charges if c.id.startswith('journey-transfer-')), '.2f'))
    return row


def replan_journey(trip: TripView, engine):
    """Refresh affected stops; unchanged sections and transfer facts come from Vn."""
    previous = trip.current_plan.plan
    snapshot = previous.journey
    body = JourneyInput.model_validate(snapshot.input)
    active = [event for event in trip.events if event.active]
    affected = affected_journey_sections(previous, active)
    base = {'generator': 'rules-journey-v1', 'agentarts_connected': False,
            'input': snapshot.input, 'transfers': snapshot.transfers, 'segments': [], 'candidates': [],
            'affected_stop_ids': [section.stop_id for section in snapshot.sections if section.stop_id in affected]}
    if not affected:
        return base
    now = datetime.now(timezone.utc)
    completed = {item.id for item in previous.activities if item.end_at <= now}
    history = set(trip.locked_activity_ids) | completed
    for index, section in enumerate(snapshot.sections):
        segment = {'stop_id': section.stop_id, 'visit_start': section.visit_start, 'visit_end': section.visit_end,
                   'planning': None}
        base['segments'].append(segment)
        if section.stop_id not in affected:
            continue
        context = RecommendationInput.model_validate(section.local_input)
        outbound = snapshot.transfers[index + 1] if index + 1 < len(snapshot.transfers) else None
        deadline = datetime.fromisoformat(outbound['departure_at']) if outbound else None
        # One shared envelope, accounting for transfer and untouched city entries exactly once.
        fixed = sum((c.amount_cny for c in previous.charges if c.id != city_charge_id(index)), Decimal(0))
        received = sum((r.amount_cny for r in previous.refunds if r.status == 'received'), Decimal(0))
        context = context.model_copy(update={'budget_cny': max(Decimal(0), body.budget_cny - fixed + received)})
        ids = set(section.activity_ids)
        local_plan = TravelPlan(activities=[a for a in previous.activities if a.id in ids],
                                activity_evidence={key: ref for key, ref in previous.activity_evidence.items() if key in ids},
                                arrival_at_return_station=section.station_arrival_at)
        scoped = trip.model_copy(update={
            'current_plan': trip.current_plan.model_copy(update={'plan': local_plan}),
            'constraints': TripConstraints(budget_cny=context.budget_cny,
                                           max_walking_minutes_per_leg=context.max_walking_minutes_per_leg,
                                           return_deadline=deadline),
            'locked_activity_ids': sorted(ids & history),
            'events': [event for event in active if event.activity_id in ids
                       or any(a.poi_id == event.poi_id for a in local_plan.activities)],
        })
        saved_days = {day['activity_id']: day for day in section.days}
        recorded = {leg['activity_id']: (saved_days[leg['activity_id']], leg) for leg in section.legs
                    if leg['activity_id'] in completed}
        segment['planning'] = engine.recommend(context, scoped, local_segment=True, requires_return=outbound is not None,
                                               station_deadline=deadline, journey_history=recorded)

    old_cost = {item.id: item.amount_cny for item in previous.charges}
    fixed = sum((amount for key, amount in old_cost.items() if key not in {
        city_charge_id(i) for i, section in enumerate(snapshot.sections) if section.stop_id in affected}), Decimal(0))
    fixed -= sum((r.amount_cny for r in previous.refunds if r.status == 'received'), Decimal(0))
    seen = set()
    for profile in ('balanced', 'less_walking', 'weather'):
        picked = [next((c for c in segment['planning']['candidates'] if c['profile'] == profile),
                       next(iter(segment['planning']['candidates']), None)) if segment['planning'] else None
                  for segment in base['segments']]
        selected = tuple(c['profile'] if c else None for c in picked)
        if selected in seen:
            continue
        seen.add(selected)
        known = fixed + sum((Decimal(c['known_cost_cny']) for c in picked if c), Decimal(0))
        base['candidates'].append({'profile': profile, 'selected': selected, 'label': '受影响城市的调整方案',
                                   'reason': '保留其他城市和跨城安排，重新核对受影响城市。',
                                   'known_cost_cny': format(known, '.2f'), 'budget_exceeded': known > body.budget_cny})
    return compose_journey_candidates(body, base, trip, affected)
