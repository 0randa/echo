"""Echo FastAPI entrypoint.

Privacy invariants enforced at the HTTP boundary:
- Access logging is disabled so client IP addresses are never written to logs.
- Request bodies are capped at 10 KB via Content-Length before parsing and never logged.
- Validation (422) and server (500) error handlers strip input values and stack details.
"""

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import config
from database import init_db
from routers import account, auth, resolution, thoughts
from services.anonymiser import close_anonymiser
from services.elastic import close_elasticsearch, init_elasticsearch

MAX_REQUEST_BYTES = 10 * 1024  # 10 KB


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    logging.getLogger("uvicorn.access").disabled = True
    for noisy in ("elasticsearch", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    logger = logging.getLogger("echo")
    missing = config.validate()
    if missing:
        logger.warning("Missing configuration: %s", ", ".join(missing))
    await init_db()
    await init_elasticsearch()
    yield
    await close_anonymiser()
    await close_elasticsearch()


app = FastAPI(
    title="Echo API",
    description="Privacy-preserving peer support through local anonymisation and semantic matching",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Accept", "Origin", "Cache-Control"],
    expose_headers=["X-Echo-Demo", "Content-Length", "Content-Type"],
    max_age=600,
)


@app.middleware("http")
async def enforce_request_size(request: Request, call_next):
    """Reject oversized payloads using Content-Length without reading or logging the body."""
    raw_length = request.headers.get("content-length")
    if raw_length is not None:
        try:
            size = int(raw_length)
        except ValueError:
            return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header"})
        if size > MAX_REQUEST_BYTES:
            return JSONResponse(
                status_code=413,
                content={"detail": f"Request body exceeds {MAX_REQUEST_BYTES} bytes."},
            )
    return await call_next(request)


@app.get("/health", tags=["health"])
async def health_check():
    return {"status": "healthy"}


@app.get("/", tags=["root"])
async def root():
    return {
        "name": "Echo API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
        "endpoints": {
            "thoughts": "/api/v1/thoughts",
            "resolution": "/api/v1/resolution",
            "auth": "/api/v1/auth",
            "account": "/api/v1/account",
        },
    }


app.include_router(thoughts.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(resolution.router, prefix="/api/v1")
app.include_router(account.router, prefix="/api/v1")


@app.exception_handler(404)
async def not_found_handler(_, __):
    return JSONResponse(status_code=404, content={"detail": "Endpoint not found"})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_, exc: RequestValidationError):
    # Return error categories only — Pydantic's default payload echoes raw inputs and passwords.
    return JSONResponse(
        status_code=422,
        content={"detail": [{"type": err["type"]} for err in exc.errors()]},
    )


@app.exception_handler(Exception)
async def internal_error_handler(_, exc: Exception):
    logging.getLogger("echo").error("Request failed (%s)", type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
