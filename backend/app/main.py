from __future__ import annotations

import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import api_router
from app.config import get_settings
from app.database import init_db

settings = get_settings()
_requests: dict[str, deque[float]] = defaultdict(deque)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Production uses Alembic before deployment; this creates a clean local database.
    init_db()
    yield


app = FastAPI(
    title="Yer6Bot API", version="1.0.0", lifespan=lifespan,
    docs_url="/api/docs" if settings.environment != "production" else None,
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.web_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_and_rate_limits(request: Request, call_next):
    ip = request.client.host if request.client else "unknown"
    window, ceiling = (60, 12) if request.url.path.startswith("/api/auth/") else (60, 120)
    now = time.monotonic()
    bucket = _requests[f"{ip}:{request.url.path.split('/')[2] if request.url.path.startswith('/api/') else 'web'}"]
    while bucket and bucket[0] <= now - window:
        bucket.popleft()
    if len(bucket) >= ceiling:
        return JSONResponse(status_code=429, content={"detail": "Çok fazla istek gönderildi. Lütfen biraz bekleyin."})
    bucket.append(now)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = "default-src 'self' https://telegram.org; style-src 'self' 'unsafe-inline'; script-src 'self' https://telegram.org; img-src 'self' data: https:; connect-src 'self'"
    return response


@app.get("/health", tags=["Sistem"])
def health() -> dict:
    return {"status": "ok", "service": "yer6bot-api", "environment": settings.environment}


app.include_router(api_router)
frontend_directory = Path(__file__).resolve().parents[2] / "frontend"
upload_directory = frontend_directory / "uploads"
upload_directory.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=upload_directory), name="uploads")
app.mount("/", StaticFiles(directory=frontend_directory, html=True), name="frontend")
