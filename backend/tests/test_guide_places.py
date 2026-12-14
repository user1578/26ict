import httpx

from app.amap_adapter import AmapAdapter
from app.provider_http import ProviderHTTP


def adapter(monkeypatch, respond):
    monkeypatch.setenv('AMAP_API_KEY', 'unit-test-key')
    return AmapAdapter(ProviderHTTP(httpx.Client(transport=httpx.MockTransport(respond))))


def test_place_suggestions_keep_accurate_scope_and_skip_unlocated_rows(monkeypatch):
    def respond(request):
        assert request.url.path == '/v3/assistant/inputtips'
        assert request.url.params['keywords'] == '阳朔'
        assert 'city' not in request.url.params
        return httpx.Response(200, json={'status': '1', 'tips': [
            {'name': '阳朔县', 'district': '广西壮族自治区桂林市阳朔县',
             'typecode': '190105', 'location': '110.496,24.778'},
            {'name': '阳朔站', 'district': '广西壮族自治区桂林市阳朔县',
             'typecode': '150200', 'location': '110.643,24.963'},
            {'name': '阳朔餐厅', 'district': [], 'location': []},
        ]})

    result = adapter(monkeypatch, respond).suggest_places('阳朔')

    assert result.status == 'PASS'
    assert [(p.name, p.planning_city, p.kind) for p in result.data] == [
        ('阳朔县', '阳朔县', 'area'), ('阳朔站', '桂林市', 'place'),
    ]
    assert result.data[1].location.longitude == 110.643
    assert result.evidence.source == 'amap'


def test_geocode_fallback_keeps_an_address_and_does_not_invent_locations(monkeypatch):
    def respond(request):
        if request.url.path.endswith('/inputtips'):
            return httpx.Response(200, json={'status': '1', 'tips': []})
        assert request.url.path == '/v3/geocode/geo'
        assert request.url.params['address'] == '杭州市某路'
        return httpx.Response(200, json={'status': '1', 'geocodes': [
            {'formatted_address': '浙江省杭州市某路', 'city': '杭州市', 'district': [],
             'level': '道路', 'location': '120.12,30.22'},
            {'formatted_address': '错误数据', 'city': '杭州市', 'location': 'invalid'},
        ]})

    result = adapter(monkeypatch, respond).suggest_places('杭州市某路')

    assert result.status == 'PASS'
    assert [place.name for place in result.data] == ['浙江省杭州市某路']
    assert result.data[0].planning_city == '杭州市'


def test_suggestions_without_provider_credentials_are_unknown(monkeypatch):
    def unexpected_request(_request):
        raise AssertionError('missing credentials should stop the provider request')

    amap = adapter(monkeypatch, unexpected_request)
    monkeypatch.delenv('AMAP_API_KEY')

    result = amap.suggest_places('杭州')

    assert result.status == 'UNKNOWN'
    assert result.code == 'missing_credentials'
    assert result.data is None
