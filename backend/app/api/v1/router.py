from fastapi import APIRouter

from app.api.v1 import (
    auth,
    dashboard,
    exports,
    health,
    insights,
    issues,
    log_events,
    organizations,
    projects,
    reports,
    robots,
    saved_filters,
    sitemaps,
    uploads,
    verification,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(projects.router)
api_router.include_router(uploads.router)
api_router.include_router(dashboard.router)
api_router.include_router(log_events.router)
api_router.include_router(reports.router)
api_router.include_router(insights.router)
api_router.include_router(verification.router)
api_router.include_router(sitemaps.router)
api_router.include_router(robots.router)
api_router.include_router(issues.router)
api_router.include_router(saved_filters.router)
api_router.include_router(exports.router)
