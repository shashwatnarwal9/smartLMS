"""Settings, read from the environment with sane defaults.

Every tunable that used to be a magic number in the middle of a function
(``5.0``, ``500.0``, ``14``, ``"smartlms.db"``, a hardcoded Flask secret) lives
here. Nothing in this module reads a file or opens a connection, so importing
it is free and tests can build a ``Settings`` directly.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

ENV_PREFIX = "SMARTLMS_"


def _env(name: str, default: str) -> str:
    return os.environ.get(f"{ENV_PREFIX}{name}", default)


def _env_decimal(name: str, default: str) -> Decimal:
    raw = _env(name, default)
    try:
        value = Decimal(raw)
    except (InvalidOperation, ValueError):
        return Decimal(default)
    return value if value >= 0 else Decimal(default)


def _env_int(name: str, default: int) -> int:
    try:
        return int(_env(name, str(default)))
    except ValueError:
        return default


def _env_bool(name: str, default: bool = False) -> bool:
    return _env(name, "1" if default else "0").strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True, slots=True)
class Settings:
    """Immutable application configuration."""

    db_path: str = "smartlms.db"
    fine_rate: Decimal = Decimal("5.00")
    max_fine: Decimal = Decimal("500.00")
    fine_cutoff: Decimal = Decimal("100.00")
    loan_days: int = 14
    renewal_days: int = 7
    max_books_per_member: int = 5
    secret_key: str = field(default="", repr=False)
    log_level: str = "INFO"
    log_file: str | None = None
    upload_dir: str = "uploads/pdfs"
    max_upload_bytes: int = 16 * 1024 * 1024
    session_lifetime_minutes: int = 60
    session_cookie_secure: bool = False
    web_host: str = "127.0.0.1"
    web_port: int = 5000
    debug: bool = False

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings from ``SMARTLMS_*`` environment variables.

        A missing ``SMARTLMS_SECRET_KEY`` yields a fresh random key rather than
        a hardcoded one: sessions then simply do not survive a restart, which
        is a nuisance in development and a locked door in production. The old
        code shipped its key in source, so anyone with the repository could
        forge an admin session.
        """
        return cls(
            db_path=_env("DB_PATH", "smartlms.db"),
            fine_rate=_env_decimal("FINE_RATE", "5.00"),
            max_fine=_env_decimal("MAX_FINE", "500.00"),
            fine_cutoff=_env_decimal("FINE_CUTOFF", "100.00"),
            loan_days=_env_int("LOAN_DAYS", 14),
            renewal_days=_env_int("RENEWAL_DAYS", 7),
            max_books_per_member=_env_int("MAX_BOOKS", 5),
            secret_key=os.environ.get(f"{ENV_PREFIX}SECRET_KEY") or secrets.token_hex(32),
            log_level=_env("LOG_LEVEL", "INFO").upper(),
            log_file=os.environ.get(f"{ENV_PREFIX}LOG_FILE"),
            upload_dir=_env("UPLOAD_DIR", "uploads/pdfs"),
            max_upload_bytes=_env_int("MAX_UPLOAD_BYTES", 16 * 1024 * 1024),
            session_lifetime_minutes=_env_int("SESSION_MINUTES", 60),
            session_cookie_secure=_env_bool("COOKIE_SECURE", False),
            web_host=_env("WEB_HOST", "127.0.0.1"),
            web_port=_env_int("WEB_PORT", 5000),
            debug=_env_bool("DEBUG", False),
        )

    @property
    def secret_key_from_env(self) -> bool:
        """True when the secret key was supplied rather than generated."""
        return bool(os.environ.get(f"{ENV_PREFIX}SECRET_KEY"))

    @property
    def upload_path(self) -> Path:
        """Upload directory as an absolute path."""
        return Path(self.upload_dir).expanduser().resolve()


def get_settings() -> Settings:
    """Read settings from the environment (call once at start-up)."""
    return Settings.from_env()
