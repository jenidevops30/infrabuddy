"""
Unified FastAPI application for health checks and ChatOps webhooks.
Protected API routes require Authorization: Bearer <API_KEY>.
Slack and Teams webhook routes rely on their provider-specific signature/token validation.
"""

from __future__ import annotations

import hmac
import logging
from contextlib import asynccontextmanager

from agent.config import get_settings

logger = logging.getLogger(__name__)

try:
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
except ImportError:
    FastAPI = None  # type: ignore
    Request = None  # type: ignore
    CORSMiddleware = None  # type: ignore
    JSONResponse = None  # type: ignore


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info("Starting InfraBuddy ChatOps Server...")
    logger.info("AWS Region: %s | Model Provider: %s", settings.aws_region, settings.model_provider)
    yield
    logger.info("Shutting down InfraBuddy ChatOps Server...")


def create_app() -> FastAPI:
    if FastAPI is None:
        raise RuntimeError("FastAPI is not installed. Install with `uv sync --extra chatops`.")

    settings = get_settings()
    app = FastAPI(
        title="InfraBuddy ChatOps API",
        description="Unified ChatOps server for Slack & Microsoft Teams AWS diagnostics",
        version="0.2.0",
        lifespan=lifespan,
    )

    if CORSMiddleware and settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        )

    @app.middleware("http")
    async def require_api_key(request: Request, call_next):
        path = request.url.path
        if request.method == "OPTIONS" or path == "/health" or path.startswith("/slack/") or path.startswith("/teams/"):
            return await call_next(request)

        configured_key = get_settings().api_key
        if not configured_key:
            return JSONResponse(
                status_code=503,
                content={"detail": "API authentication is not configured."},
            )
        authorization = request.headers.get("Authorization", "")
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token or not hmac.compare_digest(token, configured_key):
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
        return await call_next(request)

    @app.get("/health", tags=["System"])
    async def health():
        return {
            "status": "healthy",
            "service": "infrabuddy-chatops",
            "region": settings.aws_region,
            "provider": settings.model_provider,
        }

    try:
        from chatops.slack.server import get_slack_router
        slack_router = get_slack_router()
        if slack_router:
            app.include_router(slack_router)
            logger.info("Slack ChatOps router mounted at /slack")
    except Exception:
        logger.exception("Could not mount Slack router")

    try:
        from chatops.teams.server import get_teams_router
        teams_router = get_teams_router()
        if teams_router:
            app.include_router(teams_router)
            logger.info("Teams ChatOps router mounted at /teams")
    except Exception:
        logger.exception("Could not mount Teams router")

    return app


app = create_app() if FastAPI is not None else None

try:
    from mangum import Mangum
    handler = Mangum(app, lifespan="off") if app else None
except ImportError:
    handler = None  # type: ignore


def run():
    import uvicorn
    settings = get_settings()
    uvicorn.run(
        "server:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
        workers=settings.api_workers,
    )


if __name__ == "__main__":
    run()
