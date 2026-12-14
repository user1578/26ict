from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import runpy

import httpx
import pytest
from fastapi.testclient import TestClient

from app import agentarts_planning
from app.agentarts_client import invoke_agentarts
from app.external_api import provider_http
from app.main import app
from app.provider_http import ProviderHTTP
from app.recommendation_api import recommendation_engine


DAY = "2027-01-16"
INPUT = {
    "origin_city": "上海", "city": "杭州", "arrival_station": "杭州东站", "return_station": "杭州东站",
    "start_date": DAY, "end_date": DAY, "budget_cny": "55.00", "party_size": 2,
    "return_time": "17:00", "other_costs_cny": "4.00",
}


def timestamp(clock):
    return f"{DAY}T{clock}:00+08:00"


def activity(aid, poi, start, end, travel=None):
    return {
        "id": aid, "poi_id": poi, "start_at": timestamp(start), "end_at": timestamp(end),
        "opening_status": "confirmed_open", "booking_status": "unknown", "booking_required": False,
        "transport_minutes_from_previous": travel, "walking_minutes_from_previous": travel,
    }


def ledger_item(item_id, amount, status):
    return {"id": item_id, "amount_cny": amount, "status": status}


def mock_evidence(source):
    return {"data_type": "real", "verification_status": "verified", "source_ref": f"mock:{source}"}


def candidate(*activities):
    plan = {
        "activities": list(activities),
        "charges": [ledger_item("estimate-recommendation", "30.00", "planned")],
        "refunds": [], "activity_evidence": {a["id"]: "mock:rules" for a in activities},
        "financial_evidence": {"estimate-recommendation": "rules-v1:aggregate-estimate"},
        "arrival_at_return_station": timestamp("15:00"),
    }
    days = [
        {"activity_id": a["id"], "place": {"poi_id": a["poi_id"], "name": a["poi_id"]},
         "rules": {"status": "PASS", "data": {"ticket_price_cny": "5.00"}, "evidence": mock_evidence("rules")}}
        for a in activities
    ]
    legs = [
        {"activity_id": aid, "departure_at": timestamp("09:00"),
         "selected": {"mode": "walking", "duration_minutes": 15, "walking_minutes": 15,
                      "cost_cny": "1.00", "evidence": mock_evidence("route")}}
        for aid in [*(a["id"] for a in activities), None]
    ]
    return {
        "plan": plan, "days": days, "legs": legs, "known_cost_cny": "30.00",
        "rank": 1, "recommended": True, "cost_complete": True, "warnings": [],
        "validation": {"overall": "PASS", "checks": [], "note": "isolated test data"},
    }


def rule_bundle(*candidates):
    return {
        "generator": "rules-v1", "format_version": 2, "agentarts_connected": False,
        "candidates": list(candidates), "return_candidates": [{"poi_id": "station", "name": "杭州东站"}],
    }


def upstream_batch(query, *plans):
    replan = query["intent"] == "replan"
    batch = {
        "schema_version": f"travelguard.{query['intent']}.v1",
        "workflow": "WF_Replan" if replan else "WF_PlanPipeline",
        "request_id": query["request_id"], "data_mode": "real", "status": "ready_for_backend_verification",
        "requires_backend_verification": True, "requires_user_confirmation": True, "auto_submit": False,
        "options": [
            {"option_id": f"opt-{index}", "screening_status": "PASS", "plan": p}
            for index, p in enumerate(plans, 1)
        ],
    }
    if replan:
        batch.update(
            trip_id=query["trip_id"], base_version=query["formal_version"],
            event_revision=query["event_revision"], history_revision=query["history_revision"],
            event_ids=[e["event_id"] for e in query["active_events"]],
            locked_activity_ids=query["locked_activity_ids"], official_version_unchanged=True,
        )
    return batch


def install_upstream(monkeypatch, handler):
    def respond(request):
        query = json.loads(json.loads(request.content)["query"])
        batch = handler(query)
        events = (
            {"event": "task_start", "conversation_id": "test", "data": {"executionId": "fixture"}},
            {"event": "message", "data": {
                "node_type": "End", "node_id": "node_end",
                "workflow_name": batch["workflow"], "text": json.dumps(batch),
            }},
            {"event": "task_end", "conversation_id": "test", "data": {"executionId": "fixture"}},
            {"event": "end"},
        )
        content = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
        return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=content)

    def invoke(settings, query):
        return invoke_agentarts(settings, query, transport=httpx.MockTransport(respond))

    monkeypatch.setattr(agentarts_planning, "invoke_agentarts", invoke)


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("TRAVELGUARD_DB_PATH", str(tmp_path / "agentarts.sqlite3"))
    monkeypatch.setenv("TRAVELGUARD_TOOL_API_KEY", "test-b-key")
    monkeypatch.setenv("TRAVELGUARD_AGENTARTS_ENABLED", "true")
    monkeypatch.setenv("TRAVELGUARD_AGENTARTS_ENDPOINT", "https://agentarts.example.test")
    monkeypatch.setenv("TRAVELGUARD_AGENTARTS_RUNTIME_NAME", "travelguard-main")
    monkeypatch.setenv("TRAVELGUARD_AGENTARTS_API_KEY", "test-inbound-key")
    with TestClient(app, headers={"X-Tool-Key": "test-b-key"}) as http:
        yield http
    app.dependency_overrides.pop(recommendation_engine, None)


def provide_rules(bundle):
    class Rules:
        def recommend(self, *_):
            return deepcopy(bundle)

    app.dependency_overrides[recommendation_engine] = Rules


def test_existing_plan_route_uses_grounded_agentarts_selection_and_b_budget(client, monkeypatch):
    first = candidate(activity("rule-one", "museum", "10:00", "11:00"))
    second = candidate(activity("rule-two", "garden", "11:00", "12:00"))
    forecast = {"on_date": DAY, "conditions": ["小雨"], "risk_check": "PASS", "risk_factors": []}
    second["days"][0]["weather"] = {
        "status": "PASS", "evidence": mock_evidence("weather"), "data": forecast,
    }
    provide_rules(rule_bundle(first, second))

    def handler(query):
        assert query["intent"] == "plan" and query["data_mode"] == "real"
        assert {a["poi_id"] for a in query["optional_activities"]} == {"museum", "garden"}
        assert all(a["opening_evidence_ref"] in query["evidence"] for a in query["optional_activities"])
        activities_by_poi = {a["poi_id"]: a for a in query["optional_activities"]}
        assert "weather_evidence_ref" not in activities_by_poi["museum"]
        assert query["evidence"][activities_by_poi["garden"]["weather_evidence_ref"]] == {
            "activity_id": activities_by_poi["garden"]["activity_id"],
            "data_type": "real", "kind": "weather", "verification_status": "source_reported", "data": forecast,
        }
        proposal = deepcopy(second["plan"])
        proposal["activities"][0]["id"] = "candidate:opt-1:1"
        proposal["activity_evidence"] = {"candidate:opt-1:1": "untrusted-upstream-ref"}
        proposal["charges"][0]["amount_cny"] = "0.01"
        invented = deepcopy(first["plan"])
        invented["activities"][0]["poi_id"] = "invented-poi"
        return upstream_batch(query, proposal, invented)

    install_upstream(monkeypatch, handler)
    response = client.post("/api/recommendations", json=INPUT)
    assert response.status_code == 200
    body = response.json()
    assert body["generator"] == "rules-v1"
    assert body["agentarts_connected"] is True
    assert len(body["candidates"]) == 1
    chosen = body["candidates"][0]
    assert chosen["agentarts_option_id"] == "opt-1"
    assert chosen["plan"]["activities"][0]["id"] == "rule-two"
    assert chosen["plan"]["activity_evidence"] == {"rule-two": "mock:rules"}
    assert chosen["known_cost_cny"] == "30.00"
    assert chosen["validation"]["overall"] == "PASS"


@pytest.mark.parametrize("failure", ["wrong_request", "simulation", "auto_submit", "b_budget"])
def test_unusable_a_candidate_uses_rules_fallback(client, monkeypatch, failure):
    base = candidate(activity("rule-one", "museum", "10:00", "11:00"))
    if failure == "b_budget":
        base["plan"]["charges"][0]["amount_cny"] = "90.00"
    provide_rules(rule_bundle(base))

    def handler(query):
        batch = upstream_batch(query, base["plan"])
        if failure == "wrong_request":
            batch["request_id"] = "other request"
        if failure == "simulation":
            batch["data_mode"] = "simulation"
        if failure == "auto_submit":
            batch["auto_submit"] = True
        return batch

    install_upstream(monkeypatch, handler)
    response = client.post("/api/recommendations", json=INPUT)
    assert response.status_code == 200
    assert response.json()["agentarts_connected"] is False
    assert response.json()["candidates"] == [base]


def test_published_execution_error_keeps_rules_and_trace(client, monkeypatch):
    base = candidate(activity("rule-one", "museum", "10:00", "11:00"))
    provide_rules(rule_bundle(base))

    def respond(request):
        query = json.loads(json.loads(request.content)["query"])
        events = (
            {"event": "task_start", "conversation_id": "test", "data": {"executionId": "fixture"}},
            {"event": "workflow_start", "data": {"workflow_name": "WF_Plan"}},
            {"event": "message", "data": {
                "node_type": "End", "node_id": "legacy-end", "workflow_name": "WF_Plan",
                "text": json.dumps(upstream_batch(query, base["plan"])),
            }},
            {"event": "error", "data": {
                "code": "101563", "error_code": "AgentArts.101563", "error_msg": "LLM streaming output error",
                "message": "private upstream details",
            }},
            {"event": "end"},
        )
        content = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
        return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=content)

    transport = httpx.MockTransport(respond)

    def invoke(settings, query):
        return invoke_agentarts(settings, query, transport=transport)

    monkeypatch.setattr(agentarts_planning, "invoke_agentarts", invoke)
    response = client.post("/api/recommendations", json=INPUT)
    assert response.status_code == 200
    body = response.json()
    assert body["agentarts_status"] == "execution_failed"
    assert body["agentarts_connected"] is False
    assert body["agentarts_trace_id"]
    assert body["candidates"] == [base]
    assert "private upstream details" not in response.text


def test_simulated_evidence_does_not_trigger_a_paid_request(client, monkeypatch):
    base = candidate(activity("rule-one", "museum", "10:00", "11:00"))
    base["days"][0]["rules"]["evidence"]["data_type"] = "simulated"
    provide_rules(rule_bundle(base))
    install_upstream(monkeypatch, lambda _: pytest.fail("simulated evidence escaped to the runtime"))
    response = client.post("/api/recommendations", json=INPUT)
    assert response.json()["agentarts_connected"] is False


def setup_replan(client, **event_fields):
    first, delayed = activity("keep", "museum", "10:00", "11:00"), activity("train", "station", "11:30", "12:00", 15)
    original = candidate(first, delayed)["plan"]
    original["charges"] = [ledger_item("paid", "20.00", "paid")]
    original["charges"].append(ledger_item("estimate-recommendation", "25.00", "planned"))
    original["refunds"] = [ledger_item("pending", "5.00", "pending")]
    original["financial_evidence"].update(paid="mock:ticket", pending="mock:refund")
    create = client.post("/api/trips", json={
        "request_id": "create", "trip_id": "test-trip", "title": "Test",
        "city": INPUT["city"], "start_date": DAY, "end_date": DAY, "party_size": 2,
        "budget_cny": "55.00", "max_walking_minutes_per_leg": 20,
        "return_deadline": timestamp("17:00"), "locked_activity_ids": [first["id"]], "plan": original,
    })
    assert create.status_code == 201
    event = client.put("/api/trips/test-trip/events/delay", json={
        "request_id": "event", "expected_event_revision": 0, "kind": "train_delay",
        "activity_id": delayed["id"], "earliest_start_at": timestamp("12:15"),
        "source": "reported", "evidence_ref": "mock:verified-delay", "verification_status": "verified",
    } | event_fields)
    assert event.status_code == 200
    revised = candidate(first, {**delayed, "start_at": timestamp("12:30"), "end_at": timestamp("13:00")})
    revised["plan"]["charges"] = [original["charges"][0], *revised["plan"]["charges"]]
    revised["plan"]["refunds"] = original["refunds"]
    revised["plan"]["financial_evidence"].update(original["financial_evidence"])
    provide_rules(rule_bundle(revised))
    return revised


@pytest.mark.parametrize("scenario", ["disabled", "unverified", "mixed", "mislabeled"])
def test_replan_simulation_does_not_weaken_the_live_evidence_gate(client, monkeypatch, scenario):
    monkeypatch.setenv("TRAVELGUARD_AGENTARTS_SIMULATION_ENABLED", str(scenario != "disabled").lower())
    setup_replan(
        client, source="simulation" if scenario != "mislabeled" else "reported",
        verification_status="unverified" if scenario == "unverified" else "verified",
        evidence_ref="simulation:delay",
    )
    if scenario == "mixed":
        response = client.put("/api/trips/test-trip/events/closure", json={
            "request_id": "second-event", "expected_event_revision": 1, "kind": "poi_closed",
            "poi_id": "park", "effective_at": timestamp("13:00"), "source": "reported",
            "evidence_ref": "mock:verified-closure", "verification_status": "verified",
        })
        assert response.status_code == 200
    install_upstream(monkeypatch, lambda _: pytest.fail("ineligible event reached AgentArts"))
    response = client.post("/api/trips/test-trip/recommendations", json=INPUT)
    assert response.status_code == 200
    assert response.json()["agentarts_status"] == "insufficient_evidence"


@pytest.mark.parametrize("scenario", [
    "accepted", "stale_reply", "concurrent_event", "tampered_lock", "invalid_then_valid", "uncertain_ledger",
    "simulation", "wrong_simulation_mode",
])
def test_replan_only_uses_matching_current_snapshot_without_writes(client, monkeypatch, scenario):
    simulated = scenario in ("simulation", "wrong_simulation_mode")
    if simulated:
        monkeypatch.setenv("TRAVELGUARD_AGENTARTS_SIMULATION_ENABLED", "true")
    base = setup_replan(client, **({"source": "simulation", "evidence_ref": "simulation:delay"} if simulated else {}))
    store = app.state.travel_store
    initial = store.get_trip("test-trip")
    forecast = {"on_date": DAY, "conditions": ["小雨"], "risk_check": "PASS", "risk_factors": []}
    base["days"][0]["weather"] = {
        "status": "PASS", "evidence": mock_evidence("weather"), "data": forecast,
    }
    if scenario == "uncertain_ledger":
        base["cost_complete"] = False
        base["validation"]["overall"] = "UNKNOWN"
        provide_rules(rule_bundle(base))

    def handler(query):
        assert query["intent"] == "replan"
        assert query["data_mode"] == ("simulation" if simulated else "real")
        if simulated:
            assert query["active_events"][0]["source"] == "simulation"
            assert query["active_events"][0]["evidence_ref"] == "simulation:active-event-1"
        assert [query["formal_version"], query["event_revision"], query["history_revision"]] == [1, 1, 0]
        assert query["locked_activity_ids"] == ["keep"]
        assert [event["event_id"] for event in query["active_events"]] == ["delay"]
        assert query["evidence"]["weather:keep"]["activity_id"] == "keep"
        assert query["evidence"]["weather:keep"]["data"] == forecast
        assert query["replaceable_planned_charge_ids"] == ["estimate-recommendation"]
        assert "mock:verified-delay" not in json.dumps(query)
        assert "mock:ticket" not in json.dumps(query)
        before = query["current_plan"]
        moved = next(a for a in query["available_activities"] if a["start_at"] == timestamp("12:30"))
        assert any(leg["from_id"] == "keep" and leg["to_id"] == moved["activity_id"] for leg in query["travel_legs"])
        added = query["planned_charge_options"][0]
        assert added["id"] != "estimate-recommendation" and added["amount_cny"] == "30.00"
        assert query["evidence"][added["cost_evidence_ref"]]["verification_status"] == (
            "unverified" if scenario == "uncertain_ledger" else "source_reported"
        )
        plan = {
            **before, "activities": [
                before["activities"][0],
                {**before["activities"][1], "start_at": moved["start_at"], "end_at": moved["end_at"]},
            ],
            "charges": [before["charges"][0], ledger_item(added["id"], added["amount_cny"], "planned")],
            "financial_evidence": {key: before["financial_evidence"][key] for key in ("paid", "pending")}
            | {added["id"]: added["cost_evidence_ref"]},
        }
        if scenario == "tampered_lock":
            plan["activity_evidence"]["keep"] = "invented-proof"
        batch = upstream_batch(query, plan)
        if scenario == "simulation":
            batch["data_mode"] = "simulation"
        if scenario == "invalid_then_valid":
            wrong = deepcopy(plan)
            wrong["activity_evidence"]["keep"] = "invented-proof"
            batch = upstream_batch(query, wrong, plan)
            batch["recommended_option_id"] = "opt-1"
        if scenario == "stale_reply":
            batch["event_revision"] = 0
        if scenario == "concurrent_event":
            from app.travel_schemas import PutEvent
            store.put_event("test-trip", "closure", PutEvent(
                request_id="later-event", expected_event_revision=1, kind="poi_closed", poi_id="garden",
                effective_at=timestamp("13:30"), source="reported", evidence_ref="mock:verified-closure",
                verification_status="verified",
            ))
        return batch

    install_upstream(monkeypatch, handler)
    response = client.post("/api/trips/test-trip/recommendations", json=INPUT)
    if scenario == "concurrent_event":
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "revision_conflict"
    else:
        assert response.status_code == 200
        assert response.json()["agentarts_connected"] is (scenario in ("accepted", "invalid_then_valid", "simulation"))
        if scenario in ("accepted", "invalid_then_valid", "simulation"):
            chosen = response.json()["candidates"][0]
            assert chosen["known_cost_cny"] == "50.00"
            assert chosen["plan"]["refunds"] == initial["current_plan"]["plan"]["refunds"]
            assert chosen["plan"]["financial_evidence"]["paid"] == "mock:ticket"
        if scenario == "simulation":
            assert response.json()["agentarts_data_mode"] == "simulation"
        if scenario == "uncertain_ledger":
            assert response.json()["agentarts_status"] == "needs_verification"
            assert response.json()["candidates"][0]["validation"]["overall"] == "UNKNOWN"
    current = store.get_trip("test-trip")
    assert current["current_version"] == initial["current_version"]
    assert current["history_revision"] == initial["history_revision"]
    assert store.get_drafts("test-trip") == []


def test_replan_rejects_party_size_conflict_before_sending_to_a(client, monkeypatch):
    setup_replan(client)
    install_upstream(monkeypatch, lambda _: pytest.fail("conflicting party size escaped to the runtime"))
    response = client.post("/api/trips/test-trip/recommendations", json={**INPUT, "party_size": 1})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "planning_context_conflict"


@pytest.mark.parametrize("scenario", ["replacement", "late_connection", "unverified_rule", "unknown_weather",
                                      "missing_fare", "over_budget", "unverified_event"])
def test_double_event_replan_discovers_grounded_replacement_and_confirms_only_latest_draft(
    client, monkeypatch, tmp_path, scenario,
):
    # Transport fixtures exercise the adapters and the published deterministic nodes with no network calls.
    station, history, delayed, closed, unknown, booked, expensive, replacement = (
        "B000000000", "B000000001", "B000000002", "B000000003", "B000000004", "B000000005", "B000000006", "B000000007",
    )
    places = {key: {"id": key, "name": f"地点{index}", "location": f"120.{index:03d},30.000", "type": "博物馆"}
              for index, key in enumerate((station, history, delayed, closed, unknown, booked, expensive, replacement))}
    places[replacement]["location"] = "120.007,30.012"
    forecast_date = date.fromisoformat(DAY)
    next_day = forecast_date + timedelta(days=1)
    now = datetime.fromisoformat(timestamp("08:00")).astimezone(timezone.utc)
    weather = {"condition": {"text": "晴", "code": "100"}, "wind": {"speed": {"value": 2, "unit": "m/s"}},
               "precipitation": {"amount": {"value": 0, "unit": "mm"}}}
    calls = []

    def provider_response(request):
        path, params = request.url.path, request.url.params
        calls.append((path, params))
        if path == "/v3/place/text":
            ids = [station] if params["keywords"] == INPUT["arrival_station"] else [history, delayed]
        elif path == "/v3/place/detail":
            ids = [params["id"]]
        elif path == "/v3/place/around":
            assert params["location"] == "120.003000,30.000000"
            ids = [closed, unknown, booked, expensive, replacement]
        elif path == "/v3/direction/transit/integrated":
            route = {"duration": "600", "distance": "900", "segments": [{"walking": {"duration": "120"}}]}
            if scenario != "missing_fare" or params["origin"] != "120.007000,30.012000":
                route["cost"] = "2.00"
            return httpx.Response(200, json={"status": "1", "route": {"transits": [route]}})
        elif path.startswith("/weather/v1/daily/"):
            if scenario == "unknown_weather" and "/30.01/" in path:
                return httpx.Response(200, json={"metadata": {"attributions": []}, "days": []})
            return httpx.Response(200, json={"metadata": {"attributions": []}, "days": [{
                "forecastStartTime": timestamp("00:00"), "forecastEndTime": f"{next_day}T00:00:00+08:00",
                "temperatureMax": {"value": 26, "unit": "°C"}, "temperatureMin": {"value": 18, "unit": "°C"},
                "daytime": {**weather, "forecastStartTime": timestamp("07:00"), "forecastEndTime": timestamp("19:00")},
                "nighttime": {**weather, "forecastStartTime": timestamp("19:00"),
                              "forecastEndTime": f"{next_day}T07:00:00+08:00"},
            }]})
        else:
            pytest.fail(f"unexpected fixture provider path: {path}")
        return httpx.Response(200, json={"status": "1", "pois": [places[key] for key in ids]})

    records = [
        {"poi_id": f"amap:{key}", "opening_status": "confirmed_open", "booking_required": key == booked,
         "booking_note": "须另行预约" if key == booked else None,
         "ticket_price_cny": "60.00" if key == expensive or (key == replacement and scenario == "over_budget") else "2.50",
         "valid_from": timestamp("09:00"), "valid_until": timestamp("17:00"), "retrieved_at": now.isoformat(),
         "source_ref": f"https://rules.example.test/{key}", "data_type": "real",
         "verification_status": "unverified" if key == replacement and scenario == "unverified_rule" else "verified"}
        for key in (history, delayed, closed, booked, expensive, replacement)
    ]
    rules_path = tmp_path / "places.json"
    rules_path.write_text(json.dumps({"records": records}), encoding="utf-8")
    monkeypatch.setenv("TRAVELGUARD_RULES_PATH", str(rules_path))
    monkeypatch.setenv("AMAP_API_KEY", "fixture-map-key")
    monkeypatch.setenv("QWEATHER_API_KEY", "fixture-weather-key")
    monkeypatch.setenv("QWEATHER_API_HOST", "test.qweatherapi.com")
    for module in ("app.qweather_adapter", "app.place_rules", "app.provider_http"):
        monkeypatch.setattr(f"{module}.utc_now", lambda: now)

    def fixture_provider():
        with httpx.Client(transport=httpx.MockTransport(provider_response)) as http:
            yield ProviderHTTP(http)

    monkeypatch.setitem(app.dependency_overrides, provider_http, fixture_provider)
    activities = [activity("history", f"amap:{history}", "09:30", "10:00"),
                  activity("delayed", f"amap:{delayed}", "10:30", "11:00", 10),
                  activity("closed", f"amap:{closed}", "12:30", "13:00", 10)]
    original = candidate(*activities)["plan"]
    original["charges"][0]["amount_cny"] = "35.00"
    original["refunds"] = [ledger_item("pending", "5.00", "pending")]
    original["financial_evidence"]["pending"] = "https://receipts.example.test/pending"
    trip = "/api/trips/closure-replan"
    created = client.post("/api/trips", json={
        "request_id": "create-closure-trip", "trip_id": "closure-replan", "title": "fixture",
        "city": INPUT["city"], "start_date": DAY, "end_date": DAY, "party_size": 2,
        "budget_cny": "55.00", "max_walking_minutes_per_leg": 20, "return_deadline": timestamp("17:00"),
        "locked_activity_ids": ["history"], "plan": original,
    })
    assert created.status_code == 201, created.text
    delay_start, delay_end = ("12:05", "12:35") if scenario == "late_connection" else ("11:00", "11:30")
    assert client.put(f"{trip}/events/delay", json={
        "request_id": "delay-report", "expected_event_revision": 0, "kind": "train_delay", "activity_id": "delayed",
        "earliest_start_at": timestamp(delay_start), "source": "reported", "verification_status": "verified",
        "evidence_ref": "https://events.example.test/delay",
    }).status_code == 200
    old_plan = deepcopy(original)
    old_plan["activities"][1].update(start_at=timestamp(delay_start), end_at=timestamp(delay_end))
    if scenario == "late_connection":
        old_plan["activities"][2].update(start_at=timestamp("12:45"), end_at=timestamp("13:15"))
    old_tokens = {"base_version": 1, "event_revision": 1, "history_revision": 0}
    old_draft = client.post(f"{trip}/drafts", json={
        **old_tokens, "request_id": "old-draft", "draft_id": "old", "handled_event_ids": ["delay"], "plan": old_plan,
    })
    assert old_draft.json()["validation"]["overall"] == "PASS"
    assert client.put(f"{trip}/events/closure", json={
        "request_id": "closure-report", "expected_event_revision": 1, "kind": "poi_closed", "poi_id": f"amap:{closed}",
        "effective_at": timestamp("12:00"), "source": "reported",
        "verification_status": "unverified" if scenario == "unverified_event" else "verified",
        "evidence_ref": "https://events.example.test/closure",
    }).status_code == 200
    rejected = client.post(f"{trip}/drafts/old/confirm", json={
        **old_tokens, "request_id": "confirm-old", "confirmed_by": "fixture", "user_confirmed": True,
    })
    assert rejected.status_code == 409
    assert client.get(f"{trip}/drafts/old").json()["status"] == "stale"

    screening = runpy.run_path(str(Path(__file__).resolve().parents[2] / "tests/test_agentarts_backup_acceptance.py"))["run_screening"]

    def handler(query):
        assert scenario != "unverified_event", "待核实事件不能触发正式模型调用"
        assert query["data_mode"] == "real" and query["event_revision"] == 2
        assert {e["event_id"] for e in query["active_events"]} == {"delay", "closure"}
        facts = {a["poi_id"]: a for a in query["available_activities"]}
        assert not {f"amap:{p}" for p in (unknown, booked, expensive)} & facts.keys()
        if scenario not in ("replacement", "late_connection"):
            assert f"amap:{replacement}" not in facts
            return {**upstream_batch(query), "status": "needs_information"}
        assert f"amap:{replacement}" in facts
        new = facts[f"amap:{replacement}"]
        moved = facts[f"amap:{delayed}"]
        assert new["start_at"] == timestamp("12:45" if scenario == "late_connection" else "12:30")
        assert new["opening_status"] == "confirmed_open" and new["booking_required"] is False
        assert new["action"] == "new_candidate" and new["official_activity_id"] is None
        assert new["candidate_activity_id"] == new["id"] and new["id"].startswith("b-new-candidate-")
        assert moved["action"] == "reschedule" and moved["official_activity_id"] == "delayed"
        assert new["cost_cny"] == "5.00"
        assert new["weather_required"] is True and new["weather_status"] == "PASS"
        assert query["evidence"][new["weather_evidence_ref"]]["data"]["risk_check"] == "PASS"
        assert new["opening_evidence_ref"] in query["evidence"] and new["cost_evidence_ref"] in query["evidence"]
        edges = {(leg["from_id"], leg["to_id"]): leg for leg in query["travel_legs"]}
        for edge in ((moved["id"], new["id"]), (new["id"], f"amap:{station}")):
            leg = edges[edge]
            assert leg["departure_at"] and leg["arrival_at"] and leg["cost_cny"] == "4.00"
            assert leg["route_evidence_ref"] in query["evidence"] and leg["cost_evidence_ref"] in query["evidence"]
        assert query["replaceable_planned_charge_ids"] == ["estimate-recommendation"]
        fee = next(item for item in query["planned_charge_options"] if new["id"] in item["activity_ids"])
        assert fee["amount_cny"] == "35.00"
        prior = query["current_plan"]
        assert query["required_visit_dates"] == [DAY]
        prepared = next(row for row in query["grounded_itineraries"] if new["id"] in row["activity_ids"])
        assert prepared["backend_validation"] == "PASS"
        assert prepared["return_leg_id"] == edges[new["id"], f"amap:{station}"]["leg_id"]
        assert prepared["travel_leg_ids"][-2:] == [edges[moved["id"], new["id"]]["leg_id"], prepared["return_leg_id"]]
        assert [(s["activity_id"], s["source_activity_id"], s["action"], s["booking_required"])
                for s in prepared["proposed_schedule"]] == [
            ("history", "history", "keep", False), ("delayed", moved["id"], "reschedule", False),
            (new["id"], new["id"], "new_candidate", False),
        ]
        assert prepared["changes"] == [{"action": "reschedule", "activity_id": "delayed"},
                                       {"action": "new_candidate", "activity_id": new["id"]},
                                       {"action": "remove", "activity_id": "closed"}]
        assert prepared["charges"] == [ledger_item(fee["id"], fee["amount_cny"], "planned")]
        assert prepared["refunds"] == prior["refunds"]
        proposal = {
            "trip_id": query["trip_id"], "base_version": 1, "event_revision": 2, "history_revision": 0,
            "data_mode": "real", "draft_status": "awaiting_confirmation", "event_ids": ["closure", "delay"],
            "options": [{"option_id": "grounded", **prepared}],
        }
        result = screening("WF_Replan", query, proposal, "proposal")
        assert result["status"] == "ready_for_backend_verification", result
        assert result["options"][0]["budget"]["total_cost_cny"] == "35.00"
        return result

    install_upstream(monkeypatch, handler)
    response = client.post(f"{trip}/recommendations", json={**INPUT, "allowed_modes": ["transit"]})
    assert response.status_code == 200
    result = response.json()
    if scenario not in ("replacement", "late_connection"):
        assert result["agentarts_connected"] is False
        assert result["agentarts_status"] == ("insufficient_evidence" if scenario == "unverified_event" else "no_usable_candidate")
        if scenario == "unverified_event":
            assert all(c["validation"]["overall"] != "PASS" for c in result["candidates"])
        else:
            assert all(f"amap:{replacement}" not in [a["poi_id"] for a in c["plan"]["activities"]]
                       for c in result["candidates"])
        assert client.get(trip).json()["current_version"] == 1
        return
    assert result["agentarts_status"] == "validated"
    plan = result["candidates"][0]["plan"]
    assert [a["poi_id"] for a in plan["activities"]] == [f"amap:{p}" for p in (history, delayed, replacement)]
    assert plan["activities"][0] == original["activities"][0]
    assert plan["activity_evidence"]["history"] == original["activity_evidence"]["history"]
    assert plan["refunds"] == original["refunds"]
    assert result["candidates"][0]["known_cost_cny"] == "35.00"
    assert any(path == "/v3/place/detail" and params["id"] == closed for path, params in calls)
    assert len([1 for path, _ in calls if path == "/v3/place/around"]) <= 2
    new_tokens = {**old_tokens, "event_revision": 2}
    draft = client.post(f"{trip}/drafts", json={
        **new_tokens, "request_id": "new-draft", "draft_id": "new", "handled_event_ids": ["closure", "delay"], "plan": plan,
    })
    assert draft.json()["validation"]["overall"] == "PASS"
    assert client.get(trip).json()["current_version"] == 1
    confirmed = client.post(f"{trip}/drafts/new/confirm", json={
        **new_tokens, "request_id": "confirm-new", "confirmed_by": "fixture", "user_confirmed": True,
    })
    assert confirmed.status_code == 200
    assert confirmed.json()["version"] == 2
    versions = client.get(f"{trip}/versions").json()
    assert [version["version"] for version in versions] == [1, 2]
    assert versions[0]["plan"] == original
