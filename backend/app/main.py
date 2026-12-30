import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.agents import router as agents_router
from app.api.analysis import router as analysis_router
from app.api.analytics import router as analytics_router
from app.api.auth import router as auth_router
from app.api.backtest import router as backtest_router
from app.api.journal import router as journal_router
from app.api.orders import router as orders_router
from app.api.proposals import router as proposals_router
from app.api.rules import router as rules_router
from app.api.settings import router as settings_router
from app.api.system import router as system_router
from app.api.watchlist import router as watchlist_router
from app.api.ws import router as ws_router
from app.core.clock import ist_now
from app.core.config import get_settings
from app.core.logging import configure_logging, correlation_id_var
from app.models.schemas import HealthResponse

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    settings = get_settings()
    logger.info("AlphaDesk API starting in env=%s mode=%s", settings.app_env, settings.mode)
    yield
    logger.info("AlphaDesk API shutting down")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="AlphaDesk AI API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def correlation_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        cid = request.headers.get("X-Correlation-ID", str(uuid.uuid4()))
        token = correlation_id_var.set(cid)
        try:
            response: Response = await call_next(request)
            response.headers["X-Correlation-ID"] = cid
            return response
        finally:
            correlation_id_var.reset(token)

    @app.get("/health", response_model=HealthResponse, tags=["health"])
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            env=settings.app_env,
            timestamp_ist=ist_now().isoformat(),
        )

    app.include_router(auth_router)
    app.include_router(system_router)
    app.include_router(watchlist_router)
    app.include_router(agents_router)
    app.include_router(analysis_router)
    app.include_router(proposals_router)
    app.include_router(orders_router)
    app.include_router(rules_router)
    app.include_router(journal_router)
    app.include_router(analytics_router)
    app.include_router(backtest_router)
    app.include_router(settings_router)
    app.include_router(ws_router)
    return app


app = create_app()
