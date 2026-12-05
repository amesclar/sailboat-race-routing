"""HTTP entry point for the race planner API.

The skeleton serves one thing a supervisor can check: a health endpoint. Course,
conditions and routing arrive in later increments (SCRUM-599 onwards).
"""

from fastapi import FastAPI

from app.config import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Tests pass their own settings."""
    config = settings or get_settings()
    application = FastAPI(title="Sailboat race routing", version=config.version)

    @application.get("/health")
    def health() -> dict[str, str]:
        """Report that the process is up, and where it thinks it is running."""
        return {
            "status": "ok",
            "service": "api",
            "environment": config.environment,
            "version": config.version,
        }

    return application


app = create_app()
