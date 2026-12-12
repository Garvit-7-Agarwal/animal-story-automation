"""FastAPI Application Entrypoint with Security, Rate Limiting, Scheduler & Static Media."""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api.routes import router
from backend.hindi_series import series_router
from backend.mouse.studio import router as mouse_router
from backend.character_manager import CharacterManager
from backend.config import settings
from backend.database import db_session, init_db
from backend.scheduler import scheduler_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(settings.logs_dir / "app.log", encoding="utf-8"),
    ],
)

_rate_buckets: Dict[str, List[float]] = defaultdict(list)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with db_session() as db:
        CharacterManager(db).seed_universe()
    scheduler_service.start()
    yield
    scheduler_service.shutdown()


app = FastAPI(title=settings.APP_NAME, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            ip = forwarded.split(",")[0].strip()
        elif request.client:
            ip = request.client.host
        else:
            ip = "local"

        now = time.time()
        bucket = [t for t in _rate_buckets[ip] if now - t < 60.0]
        if len(bucket) >= 180:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Please wait a moment."})
        bucket.append(now)
        _rate_buckets[ip] = bucket
    return await call_next(request)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logging.getLogger("uvicorn.error").exception("Unhandled error on %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": f"Server error: {str(exc)}"},
    )


app.include_router(router)
app.include_router(series_router)
app.include_router(mouse_router)

# Serve generated videos, thumbnails, scenes, audio, and character reference images
app.mount("/media/generated", StaticFiles(directory=str(settings.generated_dir)), name="generated_media")
app.mount("/media/assets", StaticFiles(directory=str(settings.assets_dir)), name="assets_media")

# Serve built React frontend assets & SPA fallback
frontend_dist = settings.base_dir / "frontend" / "dist"
frontend_assets = frontend_dist / "assets"
if frontend_assets.is_dir():
    app.mount("/assets", StaticFiles(directory=str(frontend_assets)), name="frontend_assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_spa(full_path: str):
    # Do not intercept API or media routes that were not matched
    if full_path.startswith("api/") or full_path.startswith("media/"):
        raise HTTPException(status_code=404, detail="Not Found")

    # If a specific static file inside frontend/dist exists (e.g. favicon, vite.svg)
    file_path = frontend_dist / full_path
    if full_path and file_path.is_file():
        return FileResponse(str(file_path))

    # SPA index fallback
    index_file = frontend_dist / "index.html"
    if index_file.is_file():
        from fastapi.responses import HTMLResponse
        html = index_file.read_text(encoding="utf-8")
        return HTMLResponse(html.replace("</body>", '<script defer src="/hindi-studio.js"></script></body>'))

    return JSONResponse(status_code=404, content={"detail": "Frontend build not found. Run 'npm run build' in frontend/"})
