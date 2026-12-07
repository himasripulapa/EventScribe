"""EventScribe FastAPI application factory and entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import init_db
from app.routes.auth import router as auth_router
from app.routes.documents import router as documents_router
from app.routes.feedback import router as feedback_router
from app.routes.imports import router as imports_router
from app.routes.participants import router as participants_router
from app.routes.public_feedback import router as public_feedback_router
from app.routes.reports import router as reports_router
from app.routes.sessions import router as sessions_router
from app.routes.speakers import router as speakers_router
from app.routes.stats import router as stats_router
from app.routes.workshops import router as workshops_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema (and optional demo seed) on application startup."""
    init_db()
    if get_settings().SEED_DEMO:
        from scripts.seed_demo_data import seed_demo

        seed_demo()
    yield


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="EventScribe automatic workshop report generator REST API.",
        lifespan=lifespan,
    )

    allowed_origins = settings.cors_origins_list
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials="*" not in allowed_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health", tags=["Health"])
    def health_check() -> dict:
        """Simple service health endpoint."""
        return {"status": "ok", "service": settings.APP_NAME}

    application.include_router(auth_router)
    application.include_router(workshops_router)
    application.include_router(speakers_router)
    application.include_router(sessions_router)
    application.include_router(participants_router)
    application.include_router(feedback_router)
    application.include_router(imports_router)
    application.include_router(stats_router)
    application.include_router(public_feedback_router)
    application.include_router(documents_router)
    application.include_router(reports_router)

    return application


app = create_app()
