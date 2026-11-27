"""Single composition point for current and future versioned API modules."""

from fastapi import APIRouter

from backend.api.paths import API_V1_PREFIX
from backend.career.planner_routes import router as career_planner_router
from backend.career.learning_routes import router as career_learning_router
from backend.career.market_routes import router as career_market_router
from backend.career.market_intelligence_routes import router as career_market_observatory_router
from backend.career.mission_routes import router as career_mission_router
from backend.career.leetcode_routes import router as career_leetcode_router
from backend.career.github_routes import router as career_github_router
from backend.api.routes.system import router as system_router
from backend.career.routes import router as career_router
from backend.community.circle_routes import router as circle_router
from backend.community.routes import router as community_router
from backend.events.routes import router as events_router
from backend.profile.routes import router as profile_router
from backend.readiness.routes import router as readiness_router

api_router = APIRouter(prefix=API_V1_PREFIX)
api_router.include_router(system_router)
api_router.include_router(readiness_router)
api_router.include_router(profile_router)
api_router.include_router(circle_router)
api_router.include_router(community_router)
api_router.include_router(events_router)
api_router.include_router(career_router)
api_router.include_router(career_planner_router)
api_router.include_router(career_learning_router)
api_router.include_router(career_market_router)
api_router.include_router(career_market_observatory_router)
api_router.include_router(career_mission_router)
api_router.include_router(career_leetcode_router)
api_router.include_router(career_github_router)
