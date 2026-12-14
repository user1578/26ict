"""Multi-city rule candidates with explicit transfer and city boundaries."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from .external_schemas import Coordinates, Mode, RouteRequest
from .recommendations import MAX_TRIP_DAYS, PROFILES, TZ, RecommendationInput, Text, json_value
from .travel_schemas import Contract, EvidenceRef, Identifier


class JourneyPlace(Contract):
    name: Text
    city: Text
    location: Coordinates


class JourneyStop(JourneyPlace):
    stop_id: Identifier
    days: int = Field(ge=1, le=MAX_TRIP_DAYS, strict=True)
    arrival_place: Text
    departure_place: Text
    lodging_poi_id: Text | None = None
    lodging_name: Text | None = None

    @model_validator(mode='after')
    def lodging_pair(self):
        if (self.lodging_poi_id is None) != (self.lodging_name is None):
            raise ValueError('住宿选择须包含同一地点的名称和编号')
        return self


class JourneyTransfer(Contract):
    from_id: Identifier
    to_id: Identifier
    mode: Literal['rail', 'coach', 'driving', 'other'] | None = None
    departure_at: AwareDatetime | None = None
    arrival_at: AwareDatetime | None = None
    cost_cny: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    paid_evidence_ref: EvidenceRef | None = None

    @model_validator(mode='after')
    def payment_amount(self):
        if self.paid_evidence_ref and self.cost_cny is None:
            raise ValueError('记录已付款的跨城交通时须提供整团金额')
        return self


class JourneyInput(Contract):
    origin: JourneyPlace
    stops: list[JourneyStop] = Field(min_length=2, max_length=6)
    start_date: date
    end_date: date
    round_trip: bool = False
    transfers: list[JourneyTransfer] = Field(default_factory=list, max_length=7)
    party_size: int = Field(default=1, ge=1, le=10, strict=True)
    budget_cny: Decimal = Field(gt=0, decimal_places=2)
    other_costs_cny: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    keywords: Text = '风景名胜'
    allowed_modes: list[Mode] = Field(min_length=1, max_length=4)
    max_walking_minutes_per_leg: int | None = Field(default=20, ge=0, le=240)
    stay_together: bool = True

    @model_validator(mode='after')
    def itinerary(self):
        duration = sum(stop.days for stop in self.stops)
        if duration > MAX_TRIP_DAYS or duration != (self.end_date - self.start_date).days + 1:
            raise ValueError('各站天数须与旅行日期一致，全程最多30天')
        ids = [stop.stop_id for stop in self.stops]
        if len(set(ids)) != len(ids) or {'origin', 'return'}.intersection(ids):
            raise ValueError('请为每一站使用不同的编号')
        if len(set(self.allowed_modes)) != len(self.allowed_modes):
            raise ValueError('出行方式不得重复')
        valid = {(leg['from_id'], leg['to_id']): leg for leg in journey_edges(self)}
        known = {}
        for facts in self.transfers:
            key = (facts.from_id, facts.to_id)
            if key not in valid or key in known:
                raise ValueError('跨城交通资料与当前路线顺序不一致')
            edge = valid[key]
            depart = local(facts.departure_at)
            arrive = local(facts.arrival_at)
            if depart and not edge['first_departure'] <= depart.date() <= edge['on_date']:
                raise ValueError(f'{edge["from"].name}的出发日期须在对应跨城日或前一站最后一天')
            if arrive and arrive.date() != edge['on_date']:
                raise ValueError(f'抵达{edge["to"].name}的日期须与该站起始日或返程日一致')
            if depart and arrive and depart >= arrive:
                raise ValueError('跨城抵达时间须晚于出发时间')
            known[key] = (depart, arrive)
        previous_arrival = None
        for key in valid:
            depart, arrive = known.get(key, (None, None))
            if previous_arrival and depart and depart < previous_arrival:
                raise ValueError('相邻跨城交通时间重叠，请检查出发和抵达时间')
            previous_arrival = arrive
        return self


def local(value):
    return value.astimezone(TZ) if value else None


def stop_dates(body):
    day = body.start_date
    dates = []
    for stop in body.stops:
        end = day + timedelta(days=stop.days - 1)
        dates.append((day, end))
        day = end + timedelta(days=1)
    return dates


def journey_edges(body):
    edges = []
    previous_id, previous = 'origin', body.origin
    previous_end = body.start_date
    for stop, (start, end) in zip(body.stops, stop_dates(body)):
        edges.append({'from_id': previous_id, 'to_id': stop.stop_id, 'from': previous, 'to': stop,
                      'first_departure': previous_end, 'on_date': start})
        previous_id, previous, previous_end = stop.stop_id, stop, end
    if body.round_trip:
        edges.append({'from_id': previous_id, 'to_id': 'return', 'from': previous, 'to': body.origin,
                      'first_departure': body.end_date, 'on_date': body.end_date})
    return edges


def plan_transfers(body, engine):
    entries = {(facts.from_id, facts.to_id): facts for facts in body.transfers}
    result = []
    edges = journey_edges(body)
    for index, edge in enumerate(edges):
        facts = entries.get((edge['from_id'], edge['to_id']))
        depart = local(facts.departure_at) if facts else None
        arrive = local(facts.arrival_at) if facts else None
        mode = facts.mode if facts else None
        cost = facts.cost_cny if facts else None
        evidence = None
        if mode == 'driving' and depart and not arrive:
            query = engine.amap.get_route_options(RouteRequest(origin=edge['from'].location,
                destination=edge['to'].location, modes=['driving'], departure_at=depart))
            option = next((item for item in query.results if item.status == 'PASS' and item.data), None)
            if option:
                estimate = depart + timedelta(seconds=option.data[0].duration_seconds)
                following = edges[index + 1] if index + 1 < len(edges) else None
                following_facts = entries.get((following['from_id'], following['to_id'])) if following else None
                next_depart = local(following_facts.departure_at) if following_facts else None
                if estimate.date() == edge['on_date'] and (not next_depart or estimate <= next_depart):
                    arrive, evidence = estimate, json_value(option.evidence)
        status = 'map_estimate' if evidence else 'provided' if depart and arrive else 'pending'
        result.append({'from_id': edge['from_id'], 'to_id': edge['to_id'], 'from_name': edge['from'].name,
                       'to_name': edge['to'].name, 'on_date': edge['on_date'], 'mode': mode, 'departure_at': depart,
                       'departure_place': getattr(edge['from'], 'departure_place', edge['from'].name),
                       'arrival_place': getattr(edge['to'], 'arrival_place', edge['to'].name),
                       'arrival_at': arrive, 'cost_cny': format(cost, '.2f') if cost is not None else None,
                       'timing': status, 'evidence': evidence,
                       'paid_evidence_ref': facts.paid_evidence_ref if facts else None})
    return result


def allocate_budget(body, transfer_cost):
    # Split the remaining envelope, preserving every cent and counting shared costs once.
    shared = body.other_costs_cny or Decimal(0)
    available_cents = max(0, int((body.budget_cny - transfer_cost - shared) * 100))
    duration = sum(stop.days for stop in body.stops)
    cursor = 0
    for stop in body.stops:
        next_cursor = cursor + stop.days
        yield Decimal(available_cents * next_cursor // duration - available_cents * cursor // duration) / 100
        cursor = next_cursor


def time_for(clock):
    return clock.strftime('%H:%M')


def city_segment(body, engine, stop, dates, arrival, departure, budget, budget_limit):
    start, end = dates
    start_at = arrival['arrival_at']
    end_at = departure['departure_at'] if departure else None
    # An unconfirmed incoming leg occupies its transfer day. The same applies
    # to a last-day return without a recorded departure.
    visit_start = start if start_at else start + timedelta(days=1)
    visit_end = end
    if departure and not end_at and departure['on_date'] <= end:
        visit_end = end - timedelta(days=1)
    if end_at:
        visit_end = min(visit_end, end_at.date())
    if start_at and (start_at.second or start_at.microsecond):
        start_at = (start_at + timedelta(minutes=1)).replace(second=0, microsecond=0)
        visit_start = start_at.date()
    from_time = max(time(9), start_at.time()) if start_at and start_at.date() == visit_start else time(9)
    until_time = min(time(18), end_at.time()) if end_at and end_at.date() == visit_end else time(17)
    if from_time > time(16, 30):
        visit_start += timedelta(days=1)
        from_time = time(9)
    if until_time < time(10, 30):
        visit_end -= timedelta(days=1)
        until_time = time(17)
    bundle = None
    requires_return = end_at is not None
    if visit_start < visit_end or (visit_start == visit_end and from_time < until_time):
        local_days = (visit_end - visit_start).days + 1
        query = RecommendationInput(origin_city=arrival['from_name'], city=stop.city, arrival_station=stop.arrival_place,
            return_station=stop.departure_place, start_date=visit_start, end_date=visit_end,
            arrival_time=time_for(from_time), return_time=time_for(until_time), keywords=body.keywords,
            party_size=body.party_size, budget_cny=budget_limit, other_costs_cny=Decimal(0),
            allowed_modes=body.allowed_modes, max_walking_minutes_per_leg=body.max_walking_minutes_per_leg,
            stay_together=body.stay_together, lodging_poi_id=stop.lodging_poi_id, lodging_name=stop.lodging_name)
        # The three profiles use up to five slots/day, trying three venues per slot
        # before checking each chosen route and the departure-station connection.
        route_limit = ((20 * local_days + len(PROFILES)) * len(body.allowed_modes)
                       if local_days <= 4 else min(96, 18 + local_days * 6))
        bundle = engine.recommend(query, route_limit=route_limit, local_segment=True,
                                  requires_return=requires_return, station_deadline=end_at)
    transfer_days = []
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        if not visit_start <= day <= visit_end:
            forecast = engine.weather_on(day, stop)
            transfer_days.append({'date': day, 'weather': json_value(forecast) if forecast else None})
    return {'stop_id': stop.stop_id, 'start_date': start, 'end_date': end, 'visit_start': visit_start,
            'visit_end': visit_end, 'budget_cny': format(budget, '.2f'), 'planning': bundle,
            'requires_return': requires_return, 'transfer_days': transfer_days}


def recommend_journey(body, engine):
    transfers = plan_transfers(body, engine)
    transfer_cost = sum((Decimal(leg['cost_cny']) for leg in transfers if leg['cost_cny'] is not None), Decimal(0))
    budget_limit = max(Decimal(0), body.budget_cny - transfer_cost - (body.other_costs_cny or Decimal(0)))
    segments = []
    for index, (stop, dates, budget) in enumerate(zip(body.stops, stop_dates(body), allocate_budget(body, transfer_cost))):
        outbound = transfers[index + 1] if index + 1 < len(transfers) else None
        segments.append(city_segment(body, engine, stop, dates, transfers[index], outbound, budget, budget_limit))
    totals = []
    seen = set()
    for profile, label, description in [('overview', '均衡串联', '先比较各站的本地路线和跨城衔接'), *PROFILES]:
        selected = []
        for segment in segments:
            bundle = segment['planning']
            choices = bundle['candidates'] if bundle else []
            choice = next((option for option in choices if option['profile'] == profile), choices[0] if choices else None)
            selected.append(choice)
        signature = tuple(choice['profile'] if choice else None for choice in selected)
        if signature in seen:
            continue
        seen.add(signature)
        options = [choice for choice in selected if choice]
        local_cost = sum((Decimal(choice['known_cost_cny']) for choice in options), Decimal(0))
        known = local_cost + transfer_cost + (body.other_costs_cny or Decimal(0))
        full = (len(options) == len(segments) and all(choice['cost_complete'] for choice in options)
                and all(leg['cost_cny'] is not None for leg in transfers) and body.other_costs_cny is not None)
        hard_conflict = known > body.budget_cny or any(choice['feasibility'] == 'infeasible' for choice in options)
        totals.append({'profile': profile, 'label': label, 'reason': description, 'selected': signature,
                       'known_cost_cny': format(known, '.2f'), 'known_local_cny': format(local_cost, '.2f'),
                       'known_transfer_cny': format(transfer_cost, '.2f'), 'cost_complete': full,
                       'budget_exceeded': known > body.budget_cny, 'status': 'conflict' if hard_conflict else 'review'})
    totals.sort(key=lambda item: (item['status'] == 'conflict', item['selected'].count(None)))
    return {'generator': 'rules-journey-v1', 'agentarts_connected': False, 'input': json_value(body),
            'transfers': transfers, 'segments': segments, 'candidates': totals}
