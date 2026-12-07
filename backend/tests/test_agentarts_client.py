import json
import re

import httpx
import pytest

from app import agentarts_client
from app.agentarts_client import AgentArtsError, AgentArtsSettings, invoke_agentarts


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("TRAVELGUARD_AGENTARTS_ENDPOINT", "https://agentarts.example.test/")
    monkeypatch.setenv("TRAVELGUARD_AGENTARTS_RUNTIME_NAME", "travelguard-main")
    monkeypatch.setenv("TRAVELGUARD_AGENTARTS_API_KEY", "test-inbound-key")
    monkeypatch.delenv("TRAVELGUARD_AGENTARTS_TIMEOUT_SECONDS", raising=False)
    return AgentArtsSettings.from_env()


@pytest.mark.parametrize("intent", ["plan", "replan"])
def test_encodes_the_structured_query_and_returns_the_transport_response(settings, intent):
    payload = {
        "intent": intent, "request_id": "test-1", "data_mode": "simulation",
        "constraints": {"budget_cny": "35.00"}, "city": "武汉",
    }
    stream = b'data: {"event":"test-only"}\n\n'
    sent = []

    def upstream(request):
        sent.append(request)
        assert request.method == "POST"
        assert str(request.url) == "https://agentarts.example.test/runtimes/travelguard-main/invocations"
        assert request.headers["Authorization"] == "Bearer test-inbound-key"
        assert request.headers["X-Invoke-Mode"] == "published"
        assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request.headers["x-hw-agentarts-session-id"])
        assert request.headers["X-Request-Id"]
        body = json.loads(request.content)
        assert set(body) == {"query"}
        assert isinstance(body["query"], str)
        assert json.loads(body["query"]) == payload
        return httpx.Response(200, headers={"Content-Type": "text/event-stream; charset=utf-8"}, content=stream)

    result = invoke_agentarts(settings, payload, transport=httpx.MockTransport(upstream))

    assert result.body == stream
    assert result.content_type == "text/event-stream"
    assert result.trace_id == sent[0].headers["X-Request-Id"]
    assert result.session_id == sent[0].headers["x-hw-agentarts-session-id"]
    assert len(sent) == 1


@pytest.mark.parametrize("setting,value", [
    ("ENDPOINT", "http://agentarts.example.test"),
    ("ENDPOINT", "https://private-key@agentarts.example.test"),
    ("ENDPOINT", "https://agentarts.example.test/?private-key"),
    ("RUNTIME_NAME", "../not-a-runtime"),
    ("API_KEY", ""),
    ("API_KEY", "injected\r\nX-Header: private-key"),
    ("TIMEOUT_SECONDS", "NaN"),
])
def test_refuses_invalid_settings_without_echoing_them(settings, monkeypatch, setting, value):
    monkeypatch.setenv(f"TRAVELGUARD_AGENTARTS_{setting}", value)
    with pytest.raises(AgentArtsError) as error:
        AgentArtsSettings.from_env()
    assert setting in str(error.value)
    assert "private-key" not in str(error.value)
    assert "test-inbound-key" not in repr(settings)


def test_invalid_query_does_not_send_a_request(settings):
    def unexpected_request(_):
        pytest.fail("invalid payload reached the transport")

    for payload in [{"intent": "invented", "request_id": "test-1"},
                    {"intent": "plan", "request_id": ""},
                    {"intent": "plan", "request_id": "test-1", "cost": float("nan")}]:
        with pytest.raises(AgentArtsError):
            invoke_agentarts(settings, payload, transport=httpx.MockTransport(unexpected_request))


@pytest.mark.parametrize("status", [302, 401, 429, 503])
def test_http_error_is_redacted_and_never_retried_or_redirected(settings, status):
    calls = []

    def upstream(request):
        calls.append(request)
        return httpx.Response(status, headers={"Location": "https://other.example.test/"}, text="private-data")

    with pytest.raises(AgentArtsError, match=f"HTTP {status}") as error:
        invoke_agentarts(settings, {"intent": "replan", "request_id": "test-1"},
                         transport=httpx.MockTransport(upstream))
    assert "private-data" not in str(error.value)
    assert "test-inbound-key" not in str(error.value)
    assert len(calls) == 1


def test_timeout_does_not_echo_upstream_details(settings):
    def upstream(request):
        raise httpx.ReadTimeout("private-data", request=request)

    with pytest.raises(AgentArtsError, match="超时") as error:
        invoke_agentarts(settings, {"intent": "plan", "request_id": "test-1"},
                         transport=httpx.MockTransport(upstream))
    assert "private-data" not in str(error.value)


@pytest.mark.parametrize("media_type,body", [
    ("text/html", b"not an invocation"),
    ("text/event-stream", b""),
    ("application/json", b" " * (2 * 1024 * 1024 + 1)),
], ids=["html", "empty", "oversize"])
def test_unusable_transport_bodies_fail_closed(settings, media_type, body):
    transport = httpx.MockTransport(
        lambda _: httpx.Response(200, headers={"Content-Type": media_type}, content=body)
    )
    with pytest.raises(AgentArtsError):
        invoke_agentarts(settings, {"intent": "plan", "request_id": "test-1"}, transport=transport)


def test_cli_config_check_never_invokes_a_runtime(settings, monkeypatch, capsys):
    monkeypatch.setattr(agentarts_client, "load_local_env", lambda: None)
    monkeypatch.setattr(agentarts_client, "invoke_agentarts", lambda *a, **kw: pytest.fail("unexpected call"))

    assert agentarts_client.main([]) == 0
    output = capsys.readouterr().out
    assert "仅检查本地配置" in output
    assert "test-inbound-key" not in output
