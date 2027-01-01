from contextlib import asynccontextmanager
import asyncio
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.settings import Settings
from app.core.dependencies import AdminUser
from app.services.maintenance import MaintenanceWorker
from app.core.rate_limit import LoginLimiter
from app.database import make_database, DB
from app.routers import admin, auth, users, market, payments, notifications
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.services.configuration import initialize_database


def create_app(settings=None):
    settings = settings or Settings.load()
    engine, session_factory = make_database(settings.database_url)

    session_factory.configure(info={"email_enabled": settings.smtp_enabled})

    @asynccontextmanager
    async def lifespan(app):
        worker = None
        try:
            initialize_database(engine, session_factory)
            if settings.worker_enabled:
                worker = MaintenanceWorker(
                    session_factory, settings.worker_interval_seconds, settings.worker_batch_size, settings=settings
                )
                app.state.maintenance_worker = worker
                worker.start()
            yield
        finally:
            if worker is not None:
                # Stop and join before closing the pool; do not block the event loop.
                await asyncio.to_thread(worker.stop)
            engine.dispose()

    app = FastAPI(title="ParkShare API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.maintenance_worker = None
    app.state.session_factory = session_factory
    app.state.login_limiter = LoginLimiter(settings.login_attempts, settings.login_window_seconds)
    app.state.registration_limiter = LoginLimiter(10, 3600)
    app.state.access_limiter = LoginLimiter(5, 300)
    app.state.refresh_limiter = LoginLimiter(30, 60)
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "PUT"], allow_headers=["Authorization", "Content-Type", "X-ParkShare-Session", "X-ParkShare-Session-Id"], expose_headers=["X-Total-Count", "X-Limit", "X-Offset"])

    @app.middleware("http")
    async def response_security(request: Request, call_next):
        response=await call_next(request)
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Frame-Options"]="DENY"
        response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"]="camera=(self), geolocation=(self), microphone=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"]="no-store"
        if settings.is_production and request.url.scheme=="https":
            response.headers["Strict-Transport-Security"]="max-age=31536000"
        return response

    @app.exception_handler(RequestValidationError)
    async def safe_validation(_request, exc):
        # FastAPI/Pydantic validation errors can echo invalid input, including
        # passwords and payment/QR credentials. Return only actionable fields.
        details=[{"loc":list(err["loc"]),"msg":err["msg"],"type":err["type"]} for err in exc.errors()]
        return JSONResponse(status_code=422,content={"detail":details})

    @app.get("/api/health", tags=["System"])
    def health(db: DB):
        db.execute(text("SELECT 1"))
        worker = app.state.maintenance_worker
        return {"status": "ok", "database": "connected", "version": app.version,
                "maintenance": worker.snapshot()["status"] if worker is not None else "disabled"}

    @app.get("/api/admin/maintenance", tags=["System"])
    @app.get("/api/v1/admin/maintenance", tags=["System"])
    def maintenance_status(admin_user: AdminUser):
        worker = app.state.maintenance_worker
        return worker.snapshot() if worker is not None else {"status": "disabled"}

    for router in (auth.router, users.router, admin.router, market.router, payments.router, notifications.router):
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
