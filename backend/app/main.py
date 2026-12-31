from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.settings import Settings
from app.core.rate_limit import LoginLimiter
from app.database import make_database, DB
from app.routers import admin, auth, users, market
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.services.configuration import initialize_database


def create_app(settings=None):
    settings = settings or Settings.load()
    engine, session_factory = make_database(settings.database_url)

    @asynccontextmanager
    async def lifespan(app):
        initialize_database(engine, session_factory)
        yield
        engine.dispose()

    app = FastAPI(title="ParkShare API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.login_limiter = LoginLimiter(settings.login_attempts, settings.login_window_seconds)
    app.state.registration_limiter = LoginLimiter(10, 3600)
    app.state.access_limiter = LoginLimiter(5, 300)
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_methods=["GET", "POST", "PATCH", "PUT"], allow_headers=["Authorization", "Content-Type"], expose_headers=["X-Total-Count", "X-Limit", "X-Offset"])

    @app.get("/api/health", tags=["System"])
    def health(db: DB):
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected", "version": app.version}

    for router in (auth.router, users.router, admin.router, market.router):
        app.include_router(router, prefix="/api")
        app.include_router(router, prefix="/api/v1")
    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dist.exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
        @app.get("/{path:path}", include_in_schema=False)
        def ui(path: str):
            return FileResponse(dist / "index.html")
    return app


app = create_app()
