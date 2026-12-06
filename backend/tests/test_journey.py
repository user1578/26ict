from datetime import date, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.journey import JourneyInput, recommend_journey
from app.provider_http import ProviderFailure, unknown
from app.recommendations import LONG_ROUTE_LOOKUPS, RecommendationInput
from app.schemas import Status
from test_recommendations import WeatherFixture, engine, request


class WindowedWeather(WeatherFixture):
    def __init__(self, start):
        self.start = start
        self.queries = []

    def get_weather_risk(self, body):
        self.queries.append((body.on_date, body.location.amap_value()))
        if not 0 <= (body.on_date - self.start).days < 7:
            return unknown('qweather', None, ProviderFailure('forecast_out_of_range', '预报范围外'))
        result = super().get_weather_risk(body)
        return result.model_copy(update={'data': result.data.model_copy(update={'risk_check': Status.PASS, 'risk_factors': []})})


@pytest.mark.parametrize('start,duration', [
    (date(2026, 11, 10), 1),
    (date(2026, 11, 10), 7),
    (date(2026, 11, 24), 16),
    (date(2026, 12, 20), 30),
])
def test_long_single_city_calendar_and_forecast_are_independent(start, duration):
    end = start + timedelta(days=duration - 1)
    body = RecommendationInput.model_validate({**request().model_dump(), 'start_date': start, 'end_date': end})
    subject = engine()
    subject.weather = WindowedWeather(start)
    result = subject.recommend(body)
    candidate = result['candidates'][0]
    assert [day['date'] for day in candidate['calendar']] == [(start + timedelta(days=i)).isoformat() for i in range(duration)]
    assert candidate['calendar'][0]['weather']['status'] == 'PASS'
    if duration > 7:
        assert candidate['calendar'][7]['weather']['code'] == 'forecast_out_of_range'
        assert 'flexible' in {day['kind'] for day in candidate['calendar']}
        assert candidate['validation']['overall'] == 'UNKNOWN'
        assert candidate['feasibility'] == 'unverified'
        assert candidate['plan']['arrival_at_return_station'] is None or candidate['plan']['arrival_at_return_station'].startswith(end.isoformat())
        assert sum(len(query.modes) for query in subject.amap.routes) <= LONG_ROUTE_LOOKUPS
    assert len(subject.weather.queries) == len(set(subject.weather.queries))
    visits = [item['poi_id'] for item in candidate['plan']['activities']]
    assert len(visits) == len(set(visits))


@pytest.mark.parametrize('end', ['2026-11-09', '2026-12-10'])
def test_single_city_rejects_reversed_or_over_30_day_window(end):
    with pytest.raises(ValidationError, match='1至30天'):
        RecommendationInput.model_validate({**request().model_dump(), 'end_date': end})


def journey_body(**overrides):
    def place(name, longitude, latitude):
        return {'name': name, 'city': name, 'location': {'longitude': longitude, 'latitude': latitude}}

    return {'origin': place('上海', 121.47, 31.23), 'stops': [
        dict(place('杭州', 120.15, 30.27), stop_id='hangzhou', days=8, arrival_place='杭州站', departure_place='杭州东站'),
        dict(place('黄山', 118.33, 29.71), stop_id='huangshan', days=7, arrival_place='黄山北站', departure_place='黄山站'),
        dict(place('景德镇', 117.17, 29.26), stop_id='jingdezhen', days=15, arrival_place='景德镇北站', departure_place='景德镇站'),
    ], 'start_date': '2026-12-21', 'end_date': '2027-01-19', 'round_trip': True,
        'budget_cny': '2000.01', 'other_costs_cny': '301.00', 'party_size': 2, 'allowed_modes': ['transit', 'walking'],
        'transfers': [{'from_id': 'origin', 'to_id': 'hangzhou', 'mode': 'rail', 'departure_at': '2026-12-21T07:10:00+08:00',
                       'arrival_at': '2026-12-21T09:00:01+08:00', 'cost_cny': '149.99'},
                      {'from_id': 'hangzhou', 'to_id': 'huangshan', 'departure_at': '2026-12-28T15:15:00+08:00',
                       'arrival_at': '2026-12-29T10:00:00+08:00', 'cost_cny': '110.01'}], **overrides}


def test_real_composition_respects_30_day_windows_and_global_costs():
    body = JourneyInput.model_validate(journey_body())
    subject = engine()
    subject.weather = WindowedWeather(body.start_date)
    result = recommend_journey(body, subject)
    assert [x['to_name'] for x in result['transfers']] == ['杭州', '黄山', '景德镇', '上海']
    hangzhou, huangshan, jingdezhen = result['segments']
    assert hangzhou['planning']['input']['arrival_time'] == '09:01'
    assert hangzhou['planning']['input']['return_time'] == '15:15'
    assert hangzhou['requires_return'] is True
    assert huangshan['visit_start'] == date(2026, 12, 29)
    assert jingdezhen['visit_start'] == date(2027, 1, 6)
    assert jingdezhen['visit_end'] == date(2027, 1, 18)
    assert [day['date'] for day in jingdezhen['transfer_days']] == [date(2027, 1, 5), date(2027, 1, 19)]
    assert all(day['weather']['code'] == 'forecast_out_of_range' for day in jingdezhen['transfer_days'])
    assert sum(Decimal(segment['budget_cny']) for segment in result['segments']) == Decimal('1439.01')
    assert result['candidates'] and len({tuple(choice['selected']) for choice in result['candidates']}) == len(result['candidates'])
    for choice in result['candidates']:
        assert choice['cost_complete'] is False
        assert choice['known_transfer_cny'] == '260.00'
        assert Decimal(choice['known_cost_cny']) == Decimal(choice['known_local_cny']) + Decimal('561.00')
    assert len(subject.amap.queries) <= 12


def test_open_journey_keeps_last_day_and_reports_shared_budget_conflict():
    body = JourneyInput.model_validate(journey_body(round_trip=False, budget_cny='200'))
    result = recommend_journey(body, engine())
    last = result['segments'][-1]
    assert last['visit_end'] == body.end_date
    assert last['requires_return'] is False
    assert all(leg['activity_id'] is not None for candidate in last['planning']['candidates'] for leg in candidate['legs'])
    assert sum(Decimal(segment['budget_cny']) for segment in result['segments']) == 0
    assert all(candidate['budget_exceeded'] and candidate['status'] == 'conflict' for candidate in result['candidates'])


def test_driving_estimate_uses_real_adapter_response_without_overlapping_next_leg():
    data = journey_body()
    data['transfers'] = [{'from_id': 'origin', 'to_id': 'hangzhou', 'mode': 'driving', 'departure_at': '2026-12-21T08:00:00+08:00'}]
    with_estimate = recommend_journey(JourneyInput.model_validate(data), engine())['transfers'][0]
    assert with_estimate['timing'] == 'map_estimate'
    assert with_estimate['arrival_at'].minute == 10
    data['stops'][0]['days'] = 1
    data['end_date'] = '2027-01-12'
    data['transfers'].append({'from_id': 'hangzhou', 'to_id': 'huangshan', 'departure_at': '2026-12-21T08:05:00+08:00'})
    conflicting = recommend_journey(JourneyInput.model_validate(data), engine())['transfers'][0]
    assert conflicting['timing'] == 'pending'
    assert conflicting['arrival_at'] is None


@pytest.mark.parametrize('changes', [
    {'to_id': 'jingdezhen'}, {'arrival_at': '2026-12-22T09:00:00+08:00'}, {'departure_at': '2026-12-21T10:00:00+08:00'},
])
def test_transfer_facts_follow_the_current_adjacency_and_dates(changes):
    data = journey_body()
    data['transfers'][0].update(changes)
    with pytest.raises(ValidationError):
        JourneyInput.model_validate(data)
