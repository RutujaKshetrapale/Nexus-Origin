"""Standard liveness and readiness endpoints for microservices."""

from fastapi import APIRouter, Response, status

from nexus_common.db import DatabaseManager


def create_health_router(
    service_name: str,
    db_manager: DatabaseManager,
    *,
    require_database: bool = True,
) -> APIRouter:
    """Create /health/live and /health/ready routes for a service."""
    router = APIRouter(prefix="/health", tags=["Health"])

    @router.get("/live", status_code=status.HTTP_200_OK)
    async def liveness() -> dict[str, str]:
        return {"status": "live", "service": service_name}

    @router.get("/ready")
    async def readiness(response: Response) -> dict[str, object]:
        if not db_manager.is_configured:
            if require_database:
                response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
                return {
                    "status": "not_ready",
                    "service": service_name,
                    "checks": {"database": "not_configured"},
                }
            return {
                "status": "ready",
                "service": service_name,
                "checks": {"database": "skipped_in_test"},
            }

        db_ok = await db_manager.check_health()
        if not db_ok:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return {
                "status": "not_ready",
                "service": service_name,
                "checks": {"database": "down"},
            }

        return {
            "status": "ready",
            "service": service_name,
            "checks": {"database": "up"},
        }

    return router
