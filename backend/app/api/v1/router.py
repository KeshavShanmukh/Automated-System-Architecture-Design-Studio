"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1 import analysis, auth, dashboard_admin, decisions, diagrams, docs_versions, projects

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(projects.router)
api_router.include_router(diagrams.router)
api_router.include_router(analysis.router)
api_router.include_router(docs_versions.router)
api_router.include_router(dashboard_admin.router)
api_router.include_router(decisions.router)
