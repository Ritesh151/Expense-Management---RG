import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.database.connection import db_manager
from app.database.indexes import ensure_indexes
from app.middleware.csrf import CSRFMiddleware
from app.middleware.request_id import RequestIDMiddleware
from app.workers.recurring_worker import run_recurring_income_scheduler

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application startup and shutdown lifecycle."""
    settings: Settings = app.state.settings
    await db_manager.connect(settings)
    if await db_manager.ping():
        await ensure_indexes(db_manager.get_database())
    else:
        logger.warning("MongoDB unreachable during startup; continuing with degraded DB health")

    stop_event = asyncio.Event()
    scheduler_task: asyncio.Task[None] | None = None
    if settings.APP_ENV != "test":
        scheduler_task = asyncio.create_task(
            run_recurring_income_scheduler(stop_event, interval_seconds=60)
        )

    yield

    stop_event.set()
    if scheduler_task is not None:
        scheduler_task.cancel()
        with suppress(asyncio.CancelledError):
            await scheduler_task

    await db_manager.close()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.LOG_LEVEL)

    app = FastAPI(
        title=resolved_settings.APP_NAME,
        version="0.1.0",
        docs_url=None if resolved_settings.is_production else "/docs",
        redoc_url=None if resolved_settings.is_production else "/redoc",
        openapi_url=None if resolved_settings.is_production else "/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings

    prefix = resolved_settings.API_V1_PREFIX.rstrip("/")
    csrf_exempt = {
        f"{prefix}/auth/login",
        f"{prefix}/auth/register",
        f"{prefix}/auth/forgot-password",
        f"{prefix}/auth/reset-password",
        f"{prefix}/auth/verify-email",
        f"{prefix}/auth/resend-verification",
    }

    app.add_middleware(CSRFMiddleware, exempt_paths=csrf_exempt)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Request-ID"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=resolved_settings.API_V1_PREFIX)

    @app.get("/", tags=["System"])
    async def root_info(request: Request) -> dict[str, object]:
        """Root API information endpoint."""
        return {
            "success": True,
            "data": {
                "name": resolved_settings.APP_NAME,
                "version": "0.1.0",
                "environment": resolved_settings.APP_ENV,
                "api_prefix": resolved_settings.API_V1_PREFIX,
            },
            "meta": {"request_id": getattr(request.state, "request_id", None)},
            "error": None,
        }

    @app.get("/health", tags=["Health"])
    async def health_check(request: Request) -> dict[str, object]:
        """Application liveness health check."""
        return {
            "success": True,
            "data": {
                "status": "ok",
                "service": resolved_settings.APP_NAME,
                "environment": resolved_settings.APP_ENV,
            },
            "meta": {"request_id": getattr(request.state, "request_id", None)},
            "error": None,
        }

    @app.get("/health/database", tags=["Health"])
    async def database_health_check(request: Request) -> JSONResponse:
        """Database readiness check using an actual MongoDB ping."""
        request_id = getattr(request.state, "request_id", None)
        is_healthy = await db_manager.ping()
        if not is_healthy:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "success": False,
                    "data": {
                        "status": "unavailable",
                        "database": resolved_settings.MONGODB_DATABASE,
                    },
                    "meta": {"request_id": request_id},
                    "error": {
                        "code": "DATABASE_UNAVAILABLE",
                        "message": "MongoDB connection check failed",
                        "details": [],
                    },
                },
            )
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "success": True,
                "data": {
                    "status": "ok",
                    "database": resolved_settings.MONGODB_DATABASE,
                },
                "meta": {"request_id": request_id},
                "error": None,
            },
        )

    return app


app = create_app()
