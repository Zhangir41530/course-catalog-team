"""Settings come only from environment variables (DEP-04).

A missing required variable stops the process with a clear message instead of
a stack trace somewhere deep inside the app.
"""

import os
import sys
from dataclasses import dataclass
from pathlib import Path


class ConfigError(RuntimeError):
    pass


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ConfigError(f"Environment variable {name} is required (see .env.example)")
    return value


def _int(name: str, default: int, low: int, high: int) -> int:
    raw = os.environ.get(name, "").strip() or str(default)
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if not low <= value <= high:
        raise ConfigError(f"{name} must be between {low} and {high}, got {value}")
    return value


def _float(name: str, default: float, low: float, high: float) -> float:
    raw = os.environ.get(name, "").strip() or str(default)
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number, got {raw!r}") from exc
    if not low <= value <= high:
        raise ConfigError(f"{name} must be between {low} and {high}, got {value}")
    return value


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    database_url: str
    secret_key: str
    access_token_minutes: int
    env: str
    frontend_origin: str
    graphql_introspection: bool
    admin_email: str
    admin_password: str
    video_dir: Path
    max_video_mb: int
    ai_mode: str
    openai_api_key: str
    openai_base_url: str
    openai_model: str
    openai_embedding_model: str
    embedding_dimensions: int
    search_min_score: float

    @property
    def max_video_bytes(self) -> int:
        return self.max_video_mb * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.env == "production"


def load_settings() -> Settings:
    secret_key = _required("SECRET_KEY")
    if len(secret_key) < 32:
        raise ConfigError("SECRET_KEY must be at least 32 characters long")

    env = os.environ.get("ENV", "development").strip() or "development"
    if env not in {"development", "production"}:
        raise ConfigError("ENV must be 'development' or 'production'")

    ai_mode = os.environ.get("AI_MODE", "mock").strip().lower() or "mock"
    if ai_mode not in {"mock", "live"}:
        raise ConfigError("AI_MODE must be 'mock' or 'live'")

    database_url = _required("DATABASE_URL")
    # Always use the psycopg 3 driver, whatever scheme the platform gives us.
    for prefix in ("postgresql://", "postgres://"):
        if database_url.startswith(prefix):
            database_url = "postgresql+psycopg://" + database_url[len(prefix) :]

    return Settings(
        database_url=database_url,
        secret_key=secret_key,
        access_token_minutes=_int("ACCESS_TOKEN_MINUTES", 15, 1, 24 * 60),
        env=env,
        frontend_origin=_required("FRONTEND_ORIGIN").rstrip("/"),
        graphql_introspection=_bool("GRAPHQL_INTROSPECTION", env != "production"),
        admin_email=os.environ.get("ADMIN_EMAIL", "").strip().lower(),
        admin_password=os.environ.get("ADMIN_PASSWORD", ""),
        video_dir=Path(os.environ.get("VIDEO_DIR", "").strip() or "/data/videos"),
        max_video_mb=_int("MAX_VIDEO_MB", 50, 1, 2048),
        # AI-01: live without a key still starts; the AI routes then answer 503
        ai_mode=ai_mode,
        openai_api_key=os.environ.get("OPENAI_API_KEY", "").strip(),
        openai_base_url=os.environ.get("OPENAI_BASE_URL", "").strip(),
        openai_model=os.environ.get("OPENAI_MODEL", "").strip() or "gpt-4.1-mini",
        openai_embedding_model=os.environ.get("OPENAI_EMBEDDING_MODEL", "").strip() or "text-embedding-3-small",
        embedding_dimensions=_int("EMBEDDING_DIMENSIONS", 256, 8, 3072),
        search_min_score=_float("SEARCH_MIN_SCORE", 0.2, 0.0, 1.0),
    )


def get_settings() -> Settings:
    try:
        return load_settings()
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        raise SystemExit(1) from None


settings = get_settings()
