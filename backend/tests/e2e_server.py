"""Browser E2E only: simulated provider facts, isolated DB, real B HTTP routes.
Never used by the normal application; no production mock switch is installed.
"""
from pathlib import Path
import os
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.main import app
from app.external_api import provider_http
from app.provider_http import ProviderHTTP
from app.recommendation_api import recommendation_engine
from test_recommendations import engine
import httpx
import uvicorn


def fixture_places():
    def respond(request):
        assert request.url.path == '/v3/assistant/inputtips'
        return httpx.Response(200, json={'status': '1', 'tips': [
            {'name': '阳朔县', 'district': '广西壮族自治区桂林市阳朔县', 'typecode': '190105', 'location': '110.496,24.778'},
            {'name': '阳朔站', 'district': '广西壮族自治区桂林市阳朔县', 'typecode': '150200', 'location': '110.643,24.963'},
        ]})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        yield ProviderHTTP(client, data_type='simulated')


app.dependency_overrides[recommendation_engine] = engine
app.dependency_overrides[provider_http] = fixture_places
if __name__ == '__main__':
    uvicorn.run(app,host='127.0.0.1',port=int(os.environ['E2E_BACKEND_PORT']),log_level='warning')
