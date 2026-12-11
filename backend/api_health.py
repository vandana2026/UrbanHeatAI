"""API health-check utilities for UrbanHeatAI."""

from datetime import datetime, timezone
from typing import Any


class APIHealthService:
    """Track basic application and dependency health."""

    def __init__(self) -> None:
        self._started_at = datetime.now(timezone.utc)

    def check_service(
        self,
        service_name: str,
        is_healthy: bool,
        message: str = "",
    ) -> dict[str, Any]:
        """Create a standardized health result for one service."""

        if not isinstance(service_name, str) or not service_name.strip():
            raise ValueError("Service name must be a non-empty string.")

        if not isinstance(is_healthy, bool):
            raise ValueError("is_healthy must be a boolean.")

        if not isinstance(message, str):
            raise ValueError("Message must be a string.")

        return {
            "service": service_name.strip(),
            "status": "healthy" if is_healthy else "unhealthy",
            "healthy": is_healthy,
            "message": message.strip(),
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

    def build_health_report(
        self,
        services: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Summarize the health of multiple services."""

        if not isinstance(services, list):
            raise ValueError("Services must be provided as a list.")

        for service in services:
            if not isinstance(service, dict):
                raise ValueError("Every service result must be a dictionary.")

            if not isinstance(service.get("healthy"), bool):
                raise ValueError(
                    "Every service result must contain a boolean 'healthy'."
                )

        healthy_count = sum(
            1 for service in services if service["healthy"]
        )
        total_count = len(services)

        overall_status = (
            "healthy"
            if healthy_count == total_count
            else "unhealthy"
        )

        return {
            "status": overall_status,
            "total_services": total_count,
            "healthy_services": healthy_count,
            "unhealthy_services": total_count - healthy_count,
            "services": services,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

    def get_uptime_seconds(self) -> float:
        """Return elapsed time since this service instance was created."""

        elapsed = datetime.now(timezone.utc) - self._started_at
        return round(max(elapsed.total_seconds(), 0.0), 3)

    def get_health(self) -> dict[str, Any]:
        """Return basic health information for this utility."""

        return {
            "status": "healthy",
            "service": "UrbanHeatAI API",
            "uptime_seconds": self.get_uptime_seconds(),
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }