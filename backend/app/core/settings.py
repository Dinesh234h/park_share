"""Local defaults and environment-variable overrides."""
from dataclasses import dataclass, field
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
    jwt_secret: str = field(repr=False)
    jwt_minutes: int = 15
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
    login_attempts: int = 5
    login_window_seconds: int = 300
    worker_enabled: bool = True
    worker_interval_seconds: int = 30
    worker_batch_size: int = 100
    environment: str = "development"
    demo_enabled: bool = True
    cookie_secure: bool = False
    session_days: int = 7
    session_idle_minutes: int = 1440
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_sender: str = ""
    smtp_username: str = field(default="", repr=False)
    smtp_password: str = field(default="", repr=False)
    smtp_recipients: tuple[str, ...] = field(default=(), repr=False)
    payment_mode: str = "local_demo"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = field(default="", repr=False)
    razorpay_webhook_secret: str = field(default="", repr=False)

    @property
    def is_production(self):
        return self.environment == "production" or os.getenv("PARKSHARE_ENV") == "production"

    @property
    def demos_allowed(self):
        return self.demo_enabled and not self.is_production

    def __post_init__(self):
        if self.smtp_enabled:
            if not (self.smtp_host and self.smtp_sender and self.smtp_recipients and 1 <= self.smtp_port <= 65535):
                raise ValueError("Set SMTP host, port, sender and allowed recipients.")
            if bool(self.smtp_username) != bool(self.smtp_password):
                raise ValueError("Configure both SMTP username and password or neither.")
        if len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters.")
        if min(self.jwt_minutes, self.login_attempts, self.login_window_seconds) <= 0:
            raise ValueError("Authentication limits must be positive.")
        if not 1 <= self.jwt_minutes <= 60 or not 1 <= self.session_days <= 30:
            raise ValueError("JWT lifetime must be 1–60 minutes; session lifetime 1–30 days.")
        if not self.jwt_minutes <= self.session_idle_minutes <= self.session_days * 1440:
            raise ValueError("Session inactivity limit must be between JWT and absolute session lifetime.")
        if self.environment not in ("development", "production"):
            raise ValueError("PARKSHARE_ENV must be development or production.")
        if any(origin == "*" or not origin.startswith(("https://", "http://")) or origin.endswith("/") for origin in self.cors_origins):
            raise ValueError("CORS_ORIGINS must contain explicit origin URLs (no wildcard/trailing slash).")
        if self.is_production and (not self.cookie_secure or self.demo_enabled or self.jwt_minutes > 15 or
                                   any(not origin.startswith("https://") for origin in self.cors_origins)):
            raise ValueError("Production requires Secure cookies, disabled demos, HTTPS origins and JWT lifetime <= 15 minutes.")
        if not 1 <= self.worker_interval_seconds <= 3600:
            raise ValueError("Maintenance interval must be between 1 and 3600 seconds.")
        if not 1 <= self.worker_batch_size <= 500:
            raise ValueError("Maintenance batch size must be between 1 and 500.")

        if self.payment_mode not in ("local_demo", "razorpay_test"):
            raise ValueError("PARKSHARE_PAYMENT_MODE must be local_demo or razorpay_test.")
        if self.payment_mode == "razorpay_test":
            if self.is_production:
                raise ValueError("Razorpay test payments are disabled in production.")
            if (not self.razorpay_key_id.startswith("rzp_test_") or
                    not self.razorpay_key_secret or not self.razorpay_webhook_secret or
                    self.razorpay_key_secret == self.razorpay_webhook_secret):
                raise ValueError("Use a Razorpay test key ID, test secret and separate webhook secret.")

    @classmethod
    def load(cls):
        values = {**dotenv_values(ROOT / ".env"), **os.environ}
        environment=(values.get("PARKSHARE_ENV") or "development").strip()
        production=environment=="production"
        if production and not values.get("JWT_SECRET"):
            raise ValueError("Set an explicit strong JWT_SECRET in production.")
        def boolean(key, default):
            value=(values.get(key) or default).strip().lower()
            if value not in ("true","false","1","0","yes","no","on","off"):
                raise ValueError(f"{key} must be a boolean.")
            return value in ("true","1","yes","on")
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
            jwt_minutes=int(values.get("JWT_MINUTES") or 15),
            cors_origins=tuple(x.strip() for x in (values.get("CORS_ORIGINS") if values.get("CORS_ORIGINS") is not None else ("" if production else "http://localhost:5173,http://127.0.0.1:5173")).split(",") if x.strip()),
            login_attempts=int(values.get("LOGIN_ATTEMPTS") or 5),
            login_window_seconds=int(values.get("LOGIN_WINDOW_SECONDS") or 300),
            worker_enabled=enabled in ("true", "1", "yes", "on"),
            worker_interval_seconds=int(values.get("PARKSHARE_WORKER_INTERVAL_SECONDS") or 30),
            worker_batch_size=int(values.get("PARKSHARE_WORKER_BATCH_SIZE") or 100),
            environment=environment,
            demo_enabled=boolean("PARKSHARE_DEMO_ENABLED","false" if production else "true"),
            cookie_secure=boolean("PARKSHARE_COOKIE_SECURE","true" if production else "false"),
            session_days=int(values.get("PARKSHARE_SESSION_DAYS") or 7),
            session_idle_minutes=int(values.get("PARKSHARE_SESSION_IDLE_MINUTES") or 1440),
            smtp_enabled=boolean("PARKSHARE_SMTP_ENABLED", "false"),
            smtp_host=(values.get("SMTP_HOST") or "").strip(),
            smtp_port=int(values.get("SMTP_PORT") or 587),
            smtp_sender=(values.get("SMTP_SENDER") or "").strip(),
            smtp_username=values.get("SMTP_USERNAME") or "",
            smtp_password=values.get("SMTP_PASSWORD") or "",
            smtp_recipients=tuple(x.strip().casefold() for x in
                                  (values.get("SMTP_ALLOWED_RECIPIENTS") or "").split(",") if x.strip()),
            payment_mode=(values.get("PARKSHARE_PAYMENT_MODE") or "local_demo").strip(),
            razorpay_key_id=(values.get("RAZORPAY_KEY_ID") or "").strip(),
            razorpay_key_secret=(values.get("RAZORPAY_KEY_SECRET") or "").strip(),
            razorpay_webhook_secret=(values.get("RAZORPAY_WEBHOOK_SECRET") or "").strip(),
        )
