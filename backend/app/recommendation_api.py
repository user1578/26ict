"""Read-only planning boundary with an optional AgentArts call."""
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query
from .amap_adapter import AmapAdapter
from .agentarts_planning import recommend_with_agentarts
from .agentarts_journey import recommend_journey_with_agentarts
from .qweather_adapter import QWeatherAdapter
from .place_rules import LocalRuleStore
from .external_api import HTTP
from .external_schemas import PlaceSuggestion, ToolResult
from .recommendations import RecommendationEngine, RecommendationInput, stamp
from .travel_api import Store, PathId
from .travel_schemas import TripView
from .travel_guide import GuideRequest, build_guide
from .journey import JourneyInput, recommend_journey
from .journey_plans import compose_journey_candidates, replan_journey

router = APIRouter(tags=['规则推荐'])


def recommendation_engine(http: HTTP):
    return RecommendationEngine(AmapAdapter(http), QWeatherAdapter(http), LocalRuleStore())


Engine = Annotated[RecommendationEngine, Depends(recommendation_engine)]


@router.get('/api/guide/places', response_model=ToolResult[list[PlaceSuggestion]])
def guide_places(q: Annotated[str, Query(pattern=r'\S', max_length=100)], http: HTTP):
    return AmapAdapter(http).suggest_places(q.strip())


@router.post('/api/guide/nearby')
def guide(body: GuideRequest, engine: Engine):
    return build_guide(body, engine)


@router.post('/api/recommendations')
def recommend(body: RecommendationInput, engine: Engine):
    return recommend_with_agentarts(body, engine.recommend(body))


@router.post('/api/journeys/recommendations')
def recommend_multi_city(body: JourneyInput, engine: Engine, state: Store):
    bundle = compose_journey_candidates(body, recommend_journey(body, engine))
    bundle = recommend_journey_with_agentarts(bundle)
    state.issue_journey_proposals(bundle['candidates'])
    return bundle


@router.post('/api/trips/{trip_id}/journey/recommendations')
def replan_multi_city(trip_id: PathId, state: Store, engine: Engine):
    trip = TripView.model_validate(state.get_trip(trip_id))
    if not trip.current_plan.plan.journey:
        raise HTTPException(409, detail={'code': 'planning_context_conflict', 'message': '该旅行没有已保存的多城安排'})
    bundle = recommend_journey_with_agentarts(replan_journey(trip, engine), trip)
    state.issue_journey_proposals(bundle['candidates'], trip)
    if bundle['agentarts_connected'] and not any(c.get('agentarts_option_id') for c in bundle['candidates']):
        bundle.update(agentarts_connected=False, agentarts_status='needs_verification')
    return bundle


@router.post('/api/trips/{trip_id}/recommendations')
def replan(trip_id: PathId, body: RecommendationInput, state: Store, engine: Engine):
    trip = TripView.model_validate(state.get_trip(trip_id))
    if (trip.current_plan.plan.journey or trip.city != body.city or trip.start_date != body.start_date or trip.end_date != body.end_date
            or (trip.party_size is not None and trip.party_size != body.party_size)
            or trip.constraints.budget_cny != body.budget_cny
            or trip.constraints.max_walking_minutes_per_leg != body.max_walking_minutes_per_leg
            or trip.constraints.return_deadline is None
            or trip.constraints.return_deadline.isoformat() != stamp(body.end_date,body.return_time).isoformat()):
        raise HTTPException(409, detail={'code':'planning_context_conflict','message':'旅行与规划输入不一致，不能更改正式约束'})
    return recommend_with_agentarts(body, engine.recommend(body, trip), trip=trip, store=state)
