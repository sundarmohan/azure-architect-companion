from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api import router as api_router
from app.config import ConfigurationError, Settings
from app.correlation import CorrelationIdMiddleware
from app.db import Database
from app.health import router as health_router
from app.identity import EntraTokenVerifier
from app.inventory_api import router as inventory_router
from app.local_sessions import PasswordWork
from app.problem import install_problem_handlers
from app.request_log import RequestLogMiddleware
from app.static import SpaStaticFiles


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or Settings.from_environment()
    if resolved.require_identity and not (resolved.entra or resolved.local_auth):
        raise ConfigurationError("Configure Microsoft Entra ID or local authentication before starting this V3 web service")
    if resolved.local_auth and resolved.require_identity and (resolved.insecure_local_cookie or not resolved.public_origin):
        raise ConfigurationError("Required local authentication needs an HTTPS public origin and secure cookies")
    database = Database(resolved.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        await database.close()

    app = FastAPI(
        title="MonitorAI V3 API",
        version=__version__,
        openapi_url="/api/v3/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = resolved
    app.state.database = database
    app.state.identity_verifier = EntraTokenVerifier(resolved.entra) if resolved.entra else None
    app.state.password_work = PasswordWork()
    app.add_middleware(RequestLogMiddleware)
    app.add_middleware(CorrelationIdMiddleware)
    install_problem_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router)
    if resolved.enable_cloud_module:
        app.include_router(inventory_router, prefix="/api/v3")

    if resolved.frontend_dist is not None and (resolved.frontend_dist / "index.html").is_file():
        app.mount("/", SpaStaticFiles(resolved.frontend_dist), name="frontend")
    return app

