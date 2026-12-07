"""Read-only planning boundary with an optional AgentArts call."""
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query
from .amap_adapter import AmapAdapter
from .agentarts_planning import recommend_with_agentarts
from .qweather_adapter import QWeatherAdapter
from .place_rules import LocalRuleStore
from .external_api import HTTP
from .external_schemas import PlaceSuggestion, ToolResult
from .recommendations import RecommendationEngine, RecommendationInput, stamp
from .travel_api import Store, PathId
from .travel_schemas import TripView
from .travel_guide import GuideRequest, build_guide
from .journey import JourneyInput, recommend_journey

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
def recommend_multi_city(body: JourneyInput, engine: Engine):
    return recommend_journey(body, engine)


@router.post('/api/trips/{trip_id}/recommendations')
def replan(trip_id: PathId, body: RecommendationInput, state: Store, engine: Engine):
    trip = TripView.model_validate(state.get_trip(trip_id))
    if (trip.city != body.city or trip.start_date != body.start_date or trip.end_date != body.end_date
            or (trip.party_size is not None and trip.party_size != body.party_size)
            or trip.constraints.budget_cny != body.budget_cny
            or trip.constraints.max_walking_minutes_per_leg != body.max_walking_minutes_per_leg
            or trip.constraints.return_deadline is None
            or trip.constraints.return_deadline.isoformat() != stamp(body.end_date,body.return_time).isoformat()):
        raise HTTPException(409, detail={'code':'planning_context_conflict','message':'旅行与规划输入不一致，不能更改正式约束'})
    return recommend_with_agentarts(body, engine.recommend(body, trip), trip=trip, store=state)
