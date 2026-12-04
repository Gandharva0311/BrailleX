"""BrailleX FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import settings
from backend.database import init_db
from backend.dependencies import rate_limit_guard
from backend.routers import (
    admin,
    auth,
    dashboard,
    documents,
    history,
    image,
    keyboard,
    learning,
    pdf,
    settings as settings_router,
    translation,
    voice,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema, migrations, and default educational content on startup."""
    init_db()
    yield


app = FastAPI(
    title="BrailleX API",
    description="Breaking Barriers Through Braille — Assistive Communication REST API",
    version="1.0.0",
    lifespan=lifespan,
    dependencies=[Depends(rate_limit_guard)],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    """Ensure unexpected server errors return structured JSON without leaking internals."""
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred.", "error_type": type(exc).__name__},
    )


# Register modular API routers
for router_module in (
    auth,
    translation,
    keyboard,
    pdf,
    image,
    voice,
    learning,
    history,
    documents,
    dashboard,
    settings_router,
    admin,
):
    app.include_router(router_module.router)


@app.get("/api/health", tags=["Health"])
def public_health() -> dict:
    """Lightweight public health check for PWA offline/online connectivity detection."""
    return {"status": "ok", "app": settings.APP_NAME}


@app.get("/service-worker.js", include_in_schema=False)
def service_worker():
    """Serve service worker from root scope so PWA caching covers all pages."""
    return FileResponse(
        path=str(settings.FRONTEND_DIR / "service-worker.js"),
        media_type="application/javascript",
    )


@app.get("/manifest.json", include_in_schema=False)
def web_manifest():
    """Serve PWA Web App Manifest from root."""
    return FileResponse(
        path=str(settings.FRONTEND_DIR / "manifest.json"),
        media_type="application/manifest+json",
    )


# Mount frontend static site at root (after /api routes so API takes precedence)
if settings.FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(settings.FRONTEND_DIR), html=True), name="frontend")
