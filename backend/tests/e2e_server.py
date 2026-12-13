"""Browser E2E only: simulated provider facts, isolated DB, real B HTTP routes.
Never used by the normal application; no production mock switch is installed.
"""
from datetime import datetime, timedelta
from pathlib import Path
import os
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.main import app
from app.external_api import provider_http
from app.provider_http import ProviderFailure, ProviderHTTP, unknown
from app.recommendation_api import recommendation_engine
from test_recommendations import TZ, WeatherFixture, engine
from test_journey_lifecycle import JourneyMapFixture
from fastapi import Request
import httpx
import uvicorn


class BrowserWeatherFixture(WeatherFixture):
    def get_weather_risk(self, request):
        if request.on_date >= datetime.now(TZ).date() + timedelta(days=7):
            return unknown('qweather', None, ProviderFailure('forecast_out_of_range', '演示中的预报范围外日期'))
        return super().get_weather_risk(request)


def browser_engine(request: Request):
    fixture = engine()
    fixture.weather = BrowserWeatherFixture()
    if '/journey' in request.url.path:
        fixture.amap = JourneyMapFixture()
        forecast_for = fixture.weather.get_weather_risk

        def clear_weather(body):
            result = forecast_for(body)
            return result.model_copy(update={'data': result.data.model_copy(update={
                'conditions': ['晴'], 'risk_check': 'PASS', 'risk_factors': [],
            })}) if result.data else result

        fixture.weather.get_weather_risk = clear_weather
    return fixture


def fixture_places():
    def respond(request):
        if request.url.path == '/v3/config/district':
            return httpx.Response(200, json={'status': '1', 'districts': [
                {'name': '安徽省', 'level': 'province', 'center': '117.284,31.862'},
            ]})
        assert request.url.path == '/v3/assistant/inputtips'
        tips = [
            {'name': '阳朔县', 'district': '广西壮族自治区桂林市阳朔县', 'typecode': '190105', 'location': '110.496,24.778'},
            {'name': '阳朔站', 'district': '广西壮族自治区桂林市阳朔县', 'typecode': '150200', 'location': '110.643,24.963'},
        ]
        return httpx.Response(200, json={'status': '1', 'tips': [tip for tip in tips if request.url.params['keywords'] in tip['name']]})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        yield ProviderHTTP(client, data_type='simulated')


app.dependency_overrides[recommendation_engine] = browser_engine
app.dependency_overrides[provider_http] = fixture_places
if __name__ == '__main__':
    uvicorn.run(app,host='127.0.0.1',port=int(os.environ['E2E_BACKEND_PORT']),log_level='warning')
