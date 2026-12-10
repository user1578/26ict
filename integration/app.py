"""Add a read-only integration route to the existing TravelGuard backend."""

import os
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal

import httpx
from fastapi import Depends, HTTPException

from backend.app.logic import calculate_budget
from backend.app.main import app, require_tool_key
from backend.app.travel_schemas import TravelPlan, TripConstraints
from backend.app.travel_validation import budget_input, validate_snapshot

from .provider import fixture, invoke, sample_result


def money(value):
    return f"{value:.2f}"


def ledger(charges):
    return Counter((Decimal(str(item["amount_cny"])), item["status"]) for item in charges)


def check_plan(candidate, query):
    reference = fixture("plan-evidence")["candidate"]
    activities = candidate["activities"]
    facts = query["fixed_activities"] + query["optional_activities"]
    if [item["activity_id"] for item in activities] != [item["activity_id"] for item in facts]:
        raise ValueError("候选活动与武汉演示用例不匹配")
    if candidate["refunds"] or ledger(candidate["charges"]) != ledger(reference["charges"]):
        raise ValueError("候选费用与演示费用明细不匹配")

    routes = {(item["from"], item["to"]): item for item in query["travel_legs"]}
    mapped = []
    prior_id = None
    for activity, fact in zip(activities, facts, strict=True):
        identity = activity["activity_id"]
        for name in ("start_at", "end_at"):
            if datetime.fromisoformat(activity[name]) != datetime.fromisoformat(fact[name]):
                raise ValueError("候选时间与本次演示的已知活动时间不匹配")
        route = routes[(prior_id, identity)] if prior_id else {}
        mapped.append({
            "id": identity, "poi_id": f"simulation:{identity}",
            "start_at": fact["start_at"], "end_at": fact["end_at"],
            "opening_status": fact["opening_status"],
            "booking_required": fact["booking_required"],
            "booking_status": "confirmed" if fact["booking_status"] == "confirmed" else "unknown",
            "transport_minutes_from_previous": route.get("travel_minutes"),
            "walking_minutes_from_previous": route.get("walking_minutes"),
        })
        prior_id = identity

    limits = query["constraints"]
    final_leg = routes[(prior_id, limits["return_station_id"])]
    arrival = datetime.fromisoformat(mapped[-1]["end_at"]) + timedelta(minutes=final_leg["travel_minutes"])
    if arrival != datetime.fromisoformat(candidate["arrival_at_return_station"]):
        raise ValueError("候选到站时间与原始路段计算不一致")
    if final_leg["walking_minutes"] > limits["max_walking_minutes_per_leg"]:
        raise ValueError("末段步行超过本次演示的限制")

    plan = TravelPlan.model_validate({
        "activities": mapped, "charges": reference["charges"], "refunds": [],
        "arrival_at_return_station": arrival,
        "activity_evidence": {item["id"]: f"simulation:wuhan:{item['id']}" for item in mapped},
    })
    constraints = TripConstraints(
        budget_cny=query["budget_cny"],
        max_walking_minutes_per_leg=limits["max_walking_minutes_per_leg"],
        return_deadline=limits["return_deadline"],
    )
    result = calculate_budget(budget_input(plan, constraints))
    checks = validate_snapshot(plan, constraints, [], [])
    return result, checks, arrival


def plan_summary(result, query):
    if result["status"] in {"UNKNOWN", "FAIL"}:
        return {"status": result["status"], "workflow": "WF_PlanPipeline",
                "warnings": result.get("missing_information", [])}
    if (result["status"] != "PASS" or result["draft_status"] != "awaiting_user_confirmation"
            or result.get("auto_submit") is not False):
        raise ValueError("规划结果缺少正确的待人工确认状态")

    candidate, cloud_budget, cloud_verify = result["draft"], result["budget_result"], result["verify_result"]
    if (candidate["option_id"] != result["selected_option_id"]
            or cloud_budget["option_id"] != candidate["option_id"]
            or cloud_verify["option_id"] != candidate["option_id"]
            or cloud_budget["status"] != "PASS" or cloud_budget["cost_complete"] is not True
            or cloud_verify["status"] != "PASS"):
        raise ValueError("规划、预算和核验结果没有绑定到同一候选")
    budget, checks, arrival = check_plan(candidate, query)
    if (budget.conservative_total_cny != Decimal(str(cloud_budget["total_cost_cny"]))
            or budget.remaining_cny != Decimal(str(cloud_budget["remaining_budget_cny"]))):
        raise ValueError("AgentArts 的费用结果与 B 后端复算不一致")
    return {
        "status": checks.overall, "workflow": "WF_PlanPipeline", "draft_status": result["draft_status"],
        "budget_cny": money(budget.budget_cny), "total_cost_cny": money(budget.conservative_total_cny),
        "remaining_cny": money(budget.remaining_cny), "arrival_at_return_station": arrival.isoformat(),
        "return_deadline": query["constraints"]["return_deadline"],
        "backend_checks": [check.model_dump(mode="json") for check in checks.checks],
    }


def replan_summary(result, query):
    ids = [item["event_id"] for item in query["active_events"]]
    if (result["base_version"] != query["formal_version"] or sorted(result["event_ids"]) != sorted(ids)
            or result["official_version_unchanged"] is not True):
        raise ValueError("应急结果与正式版本或异常列表不匹配")
    if result["draft_status"] != "needs_information" or result["options"]:
        raise ValueError("本双异常用例缺少替代路线证据，应返回待补信息和空候选")
    return {"workflow": "WF_Replan", "status": "UNKNOWN", "draft_status": "needs_information",
            "base_version": result["base_version"], "event_ids": ids, "candidate_count": 0,
            "warnings": result["warnings"]}


@app.post("/api/agentarts/integration/{scenario}", dependencies=[Depends(require_tool_key)])
def run_demo(scenario: Literal["plan", "replan"]):
    query = fixture(scenario)
    source = os.getenv("TRAVELGUARD_AGENTARTS_MODE", "fixture")
    if source not in {"fixture", "cloud"}:
        raise HTTPException(503, detail="AgentArts 联调模式配置错误")
    if source == "cloud" and not all(os.getenv(name, "").strip() for name in (
        "TRAVELGUARD_AGENTARTS_URL", "TRAVELGUARD_AGENTARTS_API_KEY",
    )):
        raise HTTPException(503, detail="请先配置经授权的 AgentArts API 地址与后端调用凭证")

    def expected(result):
        if scenario == "plan":
            return result.get("workflow") == "WF_PlanPipeline" and result.get("data_mode") == "simulation"
        return result.get("trip_id") == query["trip_id"] and "draft_status" in result

    try:
        result = invoke(query, expected) if source == "cloud" else sample_result(scenario, query)
        summary = plan_summary(result, query) if scenario == "plan" else replan_summary(result, query)
    except httpx.TimeoutException:
        raise HTTPException(504, detail="AgentArts 调用超时") from None
    except httpx.HTTPError:
        raise HTTPException(502, detail="AgentArts 调用失败，请检查部署状态与调用配置") from None
    except (ArithmeticError, KeyError, TypeError, ValueError, AttributeError):
        raise HTTPException(502, detail="AgentArts 结果与联调用例约定不匹配，未采纳该结果") from None
    return {"scenario": scenario, "source": source, "data_mode": "simulation", **summary}
