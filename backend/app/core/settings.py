"""Local defaults and environment-variable overrides."""
from dataclasses import dataclass
from pathlib import Path
import os
import secrets

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "backend" / "data"


def local_secret() -> str:
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / "jwt.key"
    try:
        with path.open("x", encoding="utf-8") as file:
            file.write(secrets.token_urlsafe(48))
        try:
            path.chmod(0o600)
        except OSError:
            pass
    except FileExistsError:
        pass
    return path.read_text(encoding="utf-8").strip()


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret: str
    jwt_minutes: int = 60
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
    login_attempts: int = 5
    login_window_seconds: int = 300
    worker_enabled: bool = True
    worker_interval_seconds: int = 30
    worker_batch_size: int = 100

    def __post_init__(self):
        if len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters.")
        if min(self.jwt_minutes, self.login_attempts, self.login_window_seconds) <= 0:
            raise ValueError("Authentication limits must be positive.")
        if not 1 <= self.worker_interval_seconds <= 3600:
            raise ValueError("Maintenance interval must be between 1 and 3600 seconds.")
        if not 1 <= self.worker_batch_size <= 500:
            raise ValueError("Maintenance batch size must be between 1 and 500.")

    @classmethod
    def load(cls):
        values = {**dotenv_values(ROOT / ".env"), **os.environ}
        DATA.mkdir(parents=True, exist_ok=True)
        url = values.get("DATABASE_URL") or f"sqlite:///{(DATA / 'parkshare.db').as_posix()}"
        # Accept the common PostgreSQL connection string and select psycopg 3.
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        enabled = (values.get("PARKSHARE_WORKER_ENABLED") or "true").strip().lower()
        if enabled not in ("true", "false", "1", "0", "yes", "no", "on", "off"):
            raise ValueError("PARKSHARE_WORKER_ENABLED must be a boolean.")
        return cls(
            database_url=url,
            jwt_secret=values.get("JWT_SECRET") or local_secret(),
            jwt_minutes=int(values.get("JWT_MINUTES") or 60),
            cors_origins=tuple(x.strip() for x in (values.get("CORS_ORIGINS") or "http://localhost:5173,http://127.0.0.1:5173").split(",") if x.strip()),
            login_attempts=int(values.get("LOGIN_ATTEMPTS") or 5),
            login_window_seconds=int(values.get("LOGIN_WINDOW_SECONDS") or 300),
            worker_enabled=enabled in ("true", "1", "yes", "on"),
            worker_interval_seconds=int(values.get("PARKSHARE_WORKER_INTERVAL_SECONDS") or 30),
            worker_batch_size=int(values.get("PARKSHARE_WORKER_BATCH_SIZE") or 100),
        )
