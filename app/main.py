import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.database import engine, Base
from app.redis_client import redis_client
from app.middleware.logging import RequestLoggingMiddleware
from app.routers import auth, users, tasks, websocket
from app.core.exceptions import http_exception_handler, validation_exception_handler, generic_exception_handler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)

# Rate limiter — keyed by client IP, default 100 req/min
limiter = Limiter(key_func=get_remote_address, default_limits=[settings.RATE_LIMIT])


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    # In production, replace this with `alembic upgrade head` in your CI/CD pipeline.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # --- Shutdown ---
    await engine.dispose()
    await redis_client.aclose()


app = FastAPI(
    title="Advanced Backend API",
    description=(
        "Task Management REST API demonstrating advanced backend concepts:\n"
        "JWT auth + token rotation, RBAC, async SQLAlchemy, Redis caching, "
        "Celery background tasks, rate limiting, WebSocket, soft deletes, "
        "pagination + filtering, file upload, Alembic migrations, and Docker."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# ── Middleware (order matters — outermost is evaluated first) ──────────────────
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Exception handlers ─────────────────────────────────────────────────────────
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# ── Routers ────────────────────────────────────────────────────────────────────
V1 = "/api/v1"
app.include_router(auth.router, prefix=V1)
app.include_router(users.router, prefix=V1)
app.include_router(tasks.router, prefix=V1)
app.include_router(websocket.router)


@app.get("/health", tags=["Health"])
async def health():
    """Liveness probe — checks Redis connectivity."""
    redis_ok = False
    try:
        await redis_client.ping()
        redis_ok = True
    except Exception:
        pass
    status = "healthy" if redis_ok else "degraded"
    return {"status": status, "redis": redis_ok, "version": app.version}
