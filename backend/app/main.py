from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.core.config import get_settings
from app.core.database import init_db
from app.core.logging import configure_logging
from app.core.security import check_rate_limit
from app.modules.alerts.router import router as alerts_router
from app.modules.approvals.router import router as approvals_router
from app.modules.auth.router import router as auth_router
from app.modules.environments.router import router as environments_router
from app.modules.incidents.router import router as incidents_router
from app.modules.knowledge.router import router as knowledge_router
from app.modules.reports.router import router as reports_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    await init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="OpsMind AI — Multi-Agent AIOps & Incident Response Platform",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["Health"])
    async def health():
        return {"status": "ok", "app": settings.app_name, "environment": settings.app_env}

    @app.get("/ready", tags=["Health"])
    async def ready():
        return {"status": "ready"}

    @app.get("/metrics", tags=["Observability"])
    async def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    api_prefix = "/api/v1"
    deps = [Depends(check_rate_limit)]
    app.include_router(auth_router, prefix=api_prefix, dependencies=deps)
    app.include_router(environments_router, prefix=api_prefix, dependencies=deps)
    app.include_router(alerts_router, prefix=api_prefix, dependencies=deps)
    app.include_router(incidents_router, prefix=api_prefix, dependencies=deps)
    app.include_router(approvals_router, prefix=api_prefix, dependencies=deps)
    app.include_router(knowledge_router, prefix=api_prefix, dependencies=deps)
    app.include_router(reports_router, prefix=api_prefix, dependencies=deps)

    return app


app = create_app()
