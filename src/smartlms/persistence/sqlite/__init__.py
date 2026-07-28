"""SQLite adapter: connection handling, migrations and repositories."""

from __future__ import annotations

from smartlms.persistence.sqlite.database import SCHEMA_VERSION, Database
from smartlms.persistence.sqlite.repositories import (
    SQLiteBookRepository,
    SQLiteNotificationRepository,
    SQLiteRequestRepository,
    SQLiteTransactionRepository,
    SQLiteUnitOfWork,
    SQLiteUserRepository,
)

__all__ = [
    "SCHEMA_VERSION",
    "Database",
    "SQLiteBookRepository",
    "SQLiteNotificationRepository",
    "SQLiteRequestRepository",
    "SQLiteTransactionRepository",
    "SQLiteUnitOfWork",
    "SQLiteUserRepository",
]
