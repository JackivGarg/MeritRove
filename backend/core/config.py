"""Environment-backed settings shared by the API and database layers.

Keep product-specific configuration out of this module. New platform areas can
depend on these settings without importing the interview runtime.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _as_bool(value: str | None, *, default: bool) -> bool:
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(value: str | None, *, default: int, minimum: int = 0) -> int:
    if value is None or not value.strip():
        return default
    try:
        return max(minimum, int(value))
    except ValueError:
        return default


def _as_origins(value: str | None) -> tuple[str, ...]:
    raw = value.strip() if value else "*"
    origins = tuple(origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip())
    return origins or ("*",)


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_version: str
    environment: str
    api_v1_prefix: str
    cors_origins: tuple[str, ...]
    database_auto_create_schema: bool
    database_seed_defaults: bool
    database_pool_size: int
    database_max_overflow: int
    database_pool_timeout_seconds: int
    database_pool_recycle_seconds: int
    database_connect_timeout_seconds: int
    performance_telemetry_enabled: bool
    maintenance_loop_enabled: bool
    maintenance_interval_seconds: int

    @property
    def cors_allow_credentials(self) -> bool:
        # Credentialed CORS cannot safely use a wildcard origin. The current
        # frontend authenticates with a bearer token, so wildcard development
        # access remains compatible without enabling credentialed requests.
        return "*" not in self.cors_origins


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    environment = (os.getenv("APP_ENV") or "development").strip().lower()
    is_production = environment == "production"
    return Settings(
        app_name=(os.getenv("APP_NAME") or "The Interviewer - Candidate Practice API").strip(),
        app_version=(os.getenv("APP_VERSION") or "0.3.0").strip(),
        environment=environment,
        api_v1_prefix="/api/v1",
        cors_origins=_as_origins(os.getenv("CORS_ORIGINS")),
        database_auto_create_schema=_as_bool(
            os.getenv("DATABASE_AUTO_CREATE_SCHEMA"),
            default=not is_production,
        ),
        database_seed_defaults=_as_bool(
            os.getenv("DATABASE_SEED_DEFAULTS"),
            default=not is_production,
        ),
        database_pool_size=_as_int(os.getenv("DATABASE_POOL_SIZE"), default=5, minimum=1),
        database_max_overflow=_as_int(os.getenv("DATABASE_MAX_OVERFLOW"), default=5),
        database_pool_timeout_seconds=_as_int(os.getenv("DATABASE_POOL_TIMEOUT_SECONDS"), default=30, minimum=1),
        database_pool_recycle_seconds=_as_int(os.getenv("DATABASE_POOL_RECYCLE_SECONDS"), default=1800, minimum=30),
        database_connect_timeout_seconds=_as_int(os.getenv("DATABASE_CONNECT_TIMEOUT_SECONDS"), default=10, minimum=1),
        performance_telemetry_enabled=_as_bool(os.getenv("PERFORMANCE_TELEMETRY_ENABLED"), default=False),
        maintenance_loop_enabled=_as_bool(os.getenv("MAINTENANCE_LOOP_ENABLED"), default=True),
        maintenance_interval_seconds=_as_int(os.getenv("MAINTENANCE_INTERVAL_SECONDS"), default=900, minimum=60),
    )


settings = get_settings()
