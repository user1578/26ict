"""Use AgentArts proposals only where the recommendation engine has grounded facts."""

from datetime import datetime, timedelta
from decimal import Decimal
import os
import re
from uuid import uuid4

from pydantic import ValidationError

from .agentarts_client import AgentArtsError, AgentArtsSettings, invoke_agentarts
from .agentarts_response import AgentArtsExecutionError, parse_agentarts_response
from .logic import calculate_budget
from .recommendations import RECOMMENDATION_ESTIMATE_REF, RecommendationInput, stamp
from .schemas import Status
from .travel_schemas import TravelPlan, TripConstraints, TripView
from .travel_store import TravelStore
from .travel_validation import budget_input, validate_snapshot


def _real_source(source: dict) -> bool:
    ref = source.get("source_ref")
    return (
        source.get("data_type") == "real"
        and source.get("verification_status") in ("verified", "source_reported")
        and isinstance(ref, str) and bool(ref) and not ref.startswith("simulation:")
    )


def _eligible(candidate: dict, trip: TripView | None, locked_ids: set[str]) -> bool:
    status = candidate["validation"]["overall"]
    if status == "FAIL" or (trip is None and (status != "PASS" or not candidate["cost_complete"])):
        return False
    if not candidate["plan"]["arrival_at_return_station"]:
        return False
    if trip:
        previous = {a.id: a.poi_id for a in trip.current_plan.plan.activities}
        replacements = {a["id"] for a in candidate["plan"]["activities"] if previous.get(a["id"]) != a["poi_id"]}
        for day in candidate["days"]:
            forecast = day.get("weather") or {}
            if day["activity_id"] in replacements and (
                forecast.get("status") != "PASS" or (forecast.get("data") or {}).get("risk_check") != "PASS"
            ):
                return False
    return all(
        (day.get("weather") is None or _real_source(day["weather"]["evidence"]))
        and (day["activity_id"] in locked_ids or (
            day["rules"]["status"] == "PASS"
            and _real_source(day["rules"]["evidence"])
            and day["rules"]["data"]["ticket_price_cny"] is not None
        ))
        for day in candidate["days"]
    ) and all(
        leg["selected"] and leg["selected"]["cost_cny"] is not None
        and leg["selected"]["walking_minutes"] is not None and _real_source(leg["selected"]["evidence"])
        for leg in candidate["legs"]
    )


def _activity_slot(activity) -> tuple:
    return (activity.poi_id, activity.start_at, activity.end_at)


def _signature(plan: TravelPlan, existing_ids: set[str]) -> tuple:
    return tuple(
        (a.id if a.id in existing_ids else None, *_activity_slot(a))
        for a in plan.activities
    )


def _route(origin: str, destination: str, leg: dict, party_size: int) -> dict:
    selected = leg["selected"]
    departure = leg.get("departure_at")
    duration = selected["duration_minutes"]
    return {
        "from_id": origin, "to_id": destination, "mode": selected["mode"],
        "kind": "return_station" if leg["activity_id"] is None else "local",
        "travel_minutes": duration, "walking_minutes": selected["walking_minutes"], "departure_at": departure,
        "arrival_at": (datetime.fromisoformat(departure) + timedelta(minutes=duration)).isoformat() if departure else None,
        "cost_cny": format(Decimal(selected["cost_cny"]) * party_size, ".2f"),
    }


def _replan_schedule(plan: TravelPlan, previous: dict, sources: list[str]) -> dict:
    schedule = []
    changes = []
    for activity, source in zip(plan.activities, sources, strict=True):
        old = previous.get(activity.id)
        action = "new_candidate"
        if old:
            action = "keep" if _activity_slot(old) == _activity_slot(activity) else "reschedule"
        activity_id = activity.id if old else source
        schedule.append({
            "activity_id": activity_id,
            "candidate_activity_id": source if old is None else None,
            "source_activity_id": source, "action": action, "poi_id": activity.poi_id,
            "start_time": activity.start_at.isoformat(), "end_time": activity.end_at.isoformat(),
            "booking_required": activity.booking_required,
        })
        if action != "keep":
            changes.append({"activity_id": activity_id, "action": action})
    removed = previous.keys() - {activity.id for activity in plan.activities}
    changes.extend({"activity_id": key, "action": "remove"} for key in sorted(removed))
    return {"proposed_schedule": schedule, "changes": changes}


def _build_query(
    body: RecommendationInput, base: dict, rows: list[tuple], trip: TripView | None, constraints: TripConstraints,
    data_mode: str = "real",
) -> dict:
    station = base["return_candidates"][0]["poi_id"]
    plan_before = trip.current_plan.plan if trip else None
    previous = {a.id: a for a in plan_before.activities} if plan_before else {}
    old_charges = {charge.id: charge for charge in plan_before.charges} if plan_before else {}
    replaceable = [key for key, charge in old_charges.items() if charge.status == "planned"
                   and plan_before.financial_evidence.get(key) == RECOMMENDATION_ESTIMATE_REF]
    arrivals = base.get("arrival_candidates") or []
    facts, routes, evidence = {}, {}, {}
    charges = {}
    arrival_costs = []
    itineraries = []

    def proof(kind: str, key: str) -> str:
        ref = f"{kind}:{key}"
        evidence[ref] = {"data_type": "real", "kind": kind, "verification_status": "source_reported"}
        return ref

    for profile_number, (row, plan) in enumerate(rows, 1):
        day_by_id = {day["activity_id"]: day for day in row["days"]}
        leg_by_id = {leg["activity_id"]: leg for leg in row["legs"]}
        arrival_costs.append(Decimal(leg_by_id[plan.activities[0].id]["selected"]["cost_cny"]) * body.party_size)
        last_id = arrivals[0]["poi_id"] if trip and arrivals else None
        activity_ids = []
        for a in plan.activities:
            day = day_by_id[a.id]
            key = _activity_slot(a)
            retained = a.id in previous and _activity_slot(previous[a.id]) == key
            if retained:
                source_id = a.id
            else:
                if key not in facts:
                    prefix = "b-fact"
                    if trip:
                        prefix = "b-reschedule" if a.id in previous else "b-new-candidate"
                    source_id = f"{prefix}-{len(facts) + 1}"
                    rule = day["rules"]["data"]
                    cost = Decimal(rule["ticket_price_cny"]) * body.party_size
                    opening_ref = proof("opening", source_id)
                    facts[key] = {
                        **a.model_dump(mode="json"), "id": source_id, "activity_id": source_id,
                        "name": (day.get("place") or {}).get("name") or a.poi_id,
                        "cost_cny": format(cost, ".2f"), "opening_evidence_ref": opening_ref,
                        "cost_evidence_ref": proof("cost", source_id),
                    }
                    if trip:
                        evidence[opening_ref]["data"] = rule
                        existing = a.id in previous
                        facts[key].update(action="reschedule" if existing else "new_candidate",
                                          official_activity_id=a.id if existing else None,
                                          candidate_activity_id=None if existing else source_id,
                                          weather_required=True, weather_status="UNKNOWN")
                        if a.booking_required is False:
                            facts[key]["booking_check"] = "NOT_APPLICABLE"
                source_id = facts[key]["id"]
            weather = day.get("weather")
            if weather and weather.get("data") is not None:
                forecast_ref = proof("weather", source_id)
                evidence[forecast_ref].update(activity_id=source_id, data=weather["data"])
                if not retained:
                    facts[key]["weather_evidence_ref"] = forecast_ref
                    if trip:
                        facts[key]["weather_status"] = weather["data"].get("risk_check", "UNKNOWN")
            if last_id is not None and (last_id, source_id) not in routes:
                key = f"leg-{len(routes) + 1}"
                routes[last_id, source_id] = {
                    **_route(last_id, source_id, leg_by_id[a.id], body.party_size),
                    "leg_id": key, "route_evidence_ref": proof("route", key),
                    "cost_evidence_ref": proof("cost", key),
                }
            last_id = source_id
            activity_ids.append(source_id)
        if (last_id, station) not in routes:
            key = f"leg-{len(routes) + 1}"
            routes[last_id, station] = {
                **_route(last_id, station, leg_by_id[None], body.party_size),
                "leg_id": key, "route_evidence_ref": proof("route", key),
                "cost_evidence_ref": proof("cost", key),
                "arrival_at": plan.arrival_at_return_station.isoformat(),
            }
        itinerary = {"activity_ids": activity_ids, "return_leg_id": routes[last_id, station]["leg_id"]}
        if plan_before:
            # Each B-derived estimate is a separate allowed charge; B rechecks the full final ledger.
            charge_ids = []
            itinerary_charges = []
            for charge in plan.charges:
                if charge.status != "planned" or (charge == old_charges.get(charge.id) and charge.id not in replaceable):
                    itinerary_charges.append(charge.model_dump(mode="json"))
                    continue
                key = f"b-cost-{profile_number}-{len(charges) + 1}"
                cost_ref = proof("cost", key)
                if not row["cost_complete"]:
                    evidence[cost_ref]["verification_status"] = "unverified"
                charges[key] = {
                    "id": key, "status": "planned", "amount_cny": format(charge.amount_cny, ".2f"),
                    "cost_evidence_ref": cost_ref, "activity_ids": activity_ids,
                }
                charge_ids.append(key)
                itinerary_charges.append({**charge.model_dump(mode="json"), "id": key})
            itinerary.update(_replan_schedule(plan, previous, activity_ids),
                             planned_charge_ids=charge_ids,
                             charges=itinerary_charges,
                             refunds=[refund.model_dump(mode="json") for refund in plan.refunds],
                             travel_leg_ids=[routes[pair]["leg_id"] for pair in zip(activity_ids, activity_ids[1:])]
                             + [itinerary["return_leg_id"]],
                             backend_validation=row["validation"]["overall"])
        # Keep together the exact activity slots, return leg and estimate prepared by B.
        itineraries.append(itinerary)

    query = {
        "intent": "replan" if trip else "plan", "request_id": uuid4().hex, "data_mode": data_mode,
        "start_date": body.start_date.isoformat(), "end_date": body.end_date.isoformat(), "timezone": "+08:00",
        "city": body.city, "party_size": body.party_size, "allowed_modes": body.allowed_modes,
        "constraints": {**constraints.model_dump(mode="json"), "return_station_id": station,
                        "return_deadline_kind": "station_arrival"},
        "travel_legs": list(routes.values()), "evidence": evidence, "grounded_itineraries": itineraries,
    }
    if trip:
        before = plan_before.model_dump(mode="json")
        for field, kind in (("activity_evidence", "opening"), ("financial_evidence", "cost")):
            # The cloud only needs matching aliases for stored proofs, not the original references.
            before[field] = {
                key: f"history-{kind}-{index}" for index, key in enumerate(before[field], 1)
            }
        event_prefix = "simulation:" if data_mode == "simulation" else ""
        events = [
            {**event.model_dump(mode="json"), "evidence_ref": f"{event_prefix}active-event-{index}"}
            for index, event in enumerate((e for e in trip.events if e.active), 1)
        ]
        query.update(
            trip_id=trip.trip_id, formal_version=trip.current_version, event_revision=trip.event_revision,
            history_revision=trip.history_revision, locked_activity_ids=trip.locked_activity_ids,
            fixed_activity_ids=[a.id for a in plan_before.activities if a.booking_status == "confirmed"],
            current_plan=before, active_events=events,
            available_activities=list(facts.values()), planned_charge_options=list(charges.values()),
            replaceable_planned_charge_ids=replaceable,
            required_visit_dates=[(body.start_date + timedelta(days=i)).isoformat()
                                  for i in range((body.end_date - body.start_date).days + 1)],
        )
    else:
        query.update(
            origin={"name": body.origin_city}, budget_cny=str(body.budget_cny), fixed_activities=[],
            stops=[{"stop_id": "stop-1", "city": body.city, "days": (body.end_date - body.start_date).days + 1}],
            optional_activities=list(facts.values()), required_places=[], transfers=[],
        )
        # A's plan workflow lacks a per-candidate arrival leg in its ledger.
        # Use the conservative bound here. B retains the amount for the selected route.
        query["other_charges"] = [{
            "cost_cny": format(max(arrival_costs) + (body.other_costs_cny or Decimal(0)), ".2f"),
            "cost_evidence_ref": proof("cost", "arrival-and-other-costs"),
        }]
    return query


def _same_ids(values: object, expected: list[str]) -> bool:
    return (
        isinstance(values, list) and all(isinstance(value, str) for value in values)
        and sorted(values) == sorted(expected)
    )


def _matches_request(batch: dict, query: dict) -> bool:
    expected_workflow = "WF_Replan" if query["intent"] == "replan" else "WF_PlanPipeline"
    if (
        batch.get("workflow") != expected_workflow or batch.get("request_id") != query["request_id"]
        or batch.get("data_mode") != query["data_mode"] or batch.get("auto_submit") is not False
        or batch.get("requires_backend_verification") is not True
        or batch.get("requires_user_confirmation") is not True
    ):
        return False
    if query["intent"] == "plan":
        return True
    return (
        batch.get("trip_id") == query["trip_id"] and batch.get("official_version_unchanged") is True
        and all(type(batch.get(key)) is int and batch[key] == query[expected] for key, expected in (
            ("base_version", "formal_version"), ("event_revision", "event_revision"),
            ("history_revision", "history_revision"),
        ))
        and _same_ids(batch.get("event_ids"), [e["event_id"] for e in query["active_events"]])
        and _same_ids(batch.get("locked_activity_ids"), query["locked_activity_ids"])
    )


def _protects_history(proposal: TravelPlan, trip: TripView, outbound_plan: dict) -> bool:
    previous = trip.current_plan.plan
    locks = set(trip.locked_activity_ids)
    # Reject changed history claims before using the independently grounded plan.
    return (
        {a.id: a for a in proposal.activities if a.id in locks}
        == {a.id: a for a in previous.activities if a.id in locks}
        and all(proposal.activity_evidence.get(a) == outbound_plan["activity_evidence"].get(a) for a in locks)
        and {r.id: r for r in proposal.refunds} == {r.id: r for r in previous.refunds}
        and {c.id: c for c in proposal.charges if c.status == "paid"}
        == {c.id: c for c in previous.charges if c.status == "paid"}
        and all(
            proposal.financial_evidence.get(item.id) == outbound_plan["financial_evidence"].get(item.id)
            for item in [*previous.refunds, *(c for c in previous.charges if c.status == "paid")]
        )
    )


def _match_proposals(batch: dict, rows: list[tuple], trip: TripView | None, query: dict) -> list[tuple]:
    existing = {a.id for a in trip.current_plan.plan.activities} if trip else set()
    grounded = {}
    for row, plan in rows:
        grounded.setdefault(_signature(plan, existing), (row, plan))
    matched = []
    options = batch["options"]
    ids = [option.get("option_id") for option in options]
    if any(not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value) for value in ids):
        return matched
    if len(options) > 3 or len(set(ids)) != len(ids):
        return matched
    preferred = batch.get("recommended_option_id")
    for option in sorted(options, key=lambda x: x["option_id"] != preferred):
        if option.get("screening_status") != "PASS" or option.get("requires_external_actions"):
            continue
        try:
            proposal = TravelPlan.model_validate(option.get("plan"))
        except ValidationError:
            continue
        if trip is not None and not _protects_history(proposal, trip, query["current_plan"]):
            continue
        pair = grounded.pop(_signature(proposal, existing), None)
        if pair:
            matched.append((option["option_id"], *pair))
    return matched


def recommend_with_agentarts(
    body: RecommendationInput, base: dict, *, trip: TripView | None = None, store: TravelStore | None = None,
) -> dict:
    """Use one opt-in call. Rules remain the source of factual plans and the fallback."""
    if os.getenv("TRAVELGUARD_AGENTARTS_ENABLED", "").strip().lower() != "true":
        return base
    try:
        settings = AgentArtsSettings.from_env()
    except AgentArtsError:
        return {**base, "agentarts_status": "not_configured"}

    data_mode = "real"
    if trip:
        events = [event for event in trip.events if event.active]
        previous = trip.current_plan.plan
        refs = [*previous.activity_evidence.values(), *previous.financial_evidence.values()]
        if (not events or any(event.verification_status != "verified" for event in events)
                or any(ref.startswith("simulation:") for ref in refs)):
            return {**base, "agentarts_status": "insufficient_evidence"}
        if (os.getenv("TRAVELGUARD_AGENTARTS_SIMULATION_ENABLED", "").strip().lower() == "true"
                and all(event.source == "simulation" and event.evidence_ref.startswith("simulation:") for event in events)):
            data_mode = "simulation"
        elif any(event.source != "reported" or event.evidence_ref.startswith("simulation:") for event in events):
            return {**base, "agentarts_status": "insufficient_evidence"}
    locked_ids = set(trip.locked_activity_ids) if trip else set()
    rows = [
        (row, TravelPlan.model_validate(row["plan"])) for row in base["candidates"]
        if _eligible(row, trip, locked_ids)
    ]
    if not rows or not base["return_candidates"]:
        return {**base, "agentarts_status": "insufficient_evidence"}
    verified_rows = [pair for pair in rows if pair[0]["validation"]["overall"] == "PASS" and pair[0]["cost_complete"]]
    rows = verified_rows or rows

    constraints = trip.constraints if trip else TripConstraints(
        budget_cny=body.budget_cny, max_walking_minutes_per_leg=body.max_walking_minutes_per_leg,
        return_deadline=stamp(body.end_date, body.return_time),
    )
    query = _build_query(body, base, rows, trip, constraints, data_mode=data_mode)
    matched = []
    trace_id = None
    fallback_status = "no_usable_candidate"
    try:
        invocation = invoke_agentarts(settings, query)
        trace_id = invocation.trace_id
        batch = parse_agentarts_response(invocation.content_type, invocation.body)
        if _matches_request(batch, query):
            matched = _match_proposals(batch, rows, trip, query)
    except AgentArtsExecutionError:
        fallback_status = "execution_failed"
    except AgentArtsError:
        pass

    plans = [plan for _, _, plan in matched]
    if trip:
        assert store is not None
        validations = store.validate_recommendation_plans(trip, plans)
    else:
        validations = [validate_snapshot(plan, constraints, [], []) for plan in plans]

    converted = []
    for (option_id, row, plan), validation in zip(matched, validations, strict=True):
        if validation.overall != Status.PASS or row["validation"]["overall"] != "PASS" or not row["cost_complete"]:
            continue
        # Keep route, time-window, source and weather checks from B's original result.
        result = validation.model_dump(mode="json")
        names = {check["name"] for check in result["checks"]}
        result["checks"].extend(check for check in row["validation"]["checks"] if check["name"] not in names)
        budget = calculate_budget(budget_input(plan, constraints))
        rank = len(converted) + 1
        converted.append({
            **row, "plan": plan.model_dump(mode="json"), "validation": result,
            "agentarts_option_id": option_id, "rank": rank, "recommended": rank == 1,
            "ranking_note": "AgentArts 从 B 提供的日程中排序，费用与约束由 B 重新核验。",
            "known_cost_cny": format(budget.conservative_total_cny, ".2f"),
            "remaining_cny": format(budget.remaining_cny, ".2f"),
            "available_balance_cny": format(budget.remaining_cny, ".2f"),
            "paid_cny": format(budget.paid_cny, ".2f"), "estimated_cny": format(budget.planned_cny, ".2f"),
        })

    if not converted:
        status = "needs_verification" if matched else fallback_status
        return {**base, "agentarts_status": status, "agentarts_trace_id": trace_id}
    # The generator field is also C's local-storage format discriminator.
    return {
        **base, "agentarts_connected": True, "agentarts_status": "validated",
        "agentarts_trace_id": trace_id, "agentarts_data_mode": data_mode,
        "candidates": converted, "distinct_shortfall": 3 - len(converted),
    }
