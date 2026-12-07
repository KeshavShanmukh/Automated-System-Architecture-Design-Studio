"""Centralized configuration management for ASADS."""

from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Automated System Architecture Design Studio"
    app_env: str = "development"
    debug: bool = True

    secret_key: str = Field(default_factory=lambda: secrets.token_hex(32))
    csrf_secret: str = Field(default_factory=lambda: secrets.token_hex(32))
    field_encryption_key: str = ""

    database_url: str = "sqlite+aiosqlite:///./asads_dev.db"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    frontend_origin: str = "http://localhost:5173"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # WebAuthn / Passkey Relying Party Configuration (100% local, zero external APIs)
    webauthn_rp_id: str = "localhost"
    webauthn_rp_name: str = "Automated System Architecture Design Studio"
    webauthn_origin: str = "http://localhost:5173"

    # Session & Security Policy
    session_cookie_name: str = "asads_session"
    session_ttl_minutes: int = 480
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    max_failed_login_attempts: int = 5
    account_lockout_minutes: int = 15
    password_min_length: int = 12
    rate_limit_requests_per_minute: int = 240

    # Local Storage & Safe ZIP Upload Limits
    storage_dir: str = "./storage"
    max_upload_zip_bytes: int = 52_428_800
    max_extracted_zip_bytes: int = 262_144_000
    max_zip_file_count: int = 10_000

    # Optional Local SMTP Relay
    smtp_enabled: bool = False
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@asads.local"
    smtp_use_tls: bool = False

    @field_validator("secret_key", "csrf_secret")
    @classmethod
    def validate_prod_secrets(cls, v: str) -> str:
        env = os.getenv("APP_ENV", "development").lower()
        if env == "production" and ("CHANGE_ME" in v or len(v) < 32):
            raise ValueError("Production secrets must be explicitly set and at least 32 characters.")
        return v

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        p = Path(self.storage_dir).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
