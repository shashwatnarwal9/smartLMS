"""Ports and adapters for storage.

``repository`` holds the abstractions (ports) that services depend on;
``sqlite`` and ``memory`` are interchangeable adapters. Services import the
ports — never a concrete adapter — which is what lets the same code run
against SQLite in production and dictionaries in tests.
"""

from __future__ import annotations

from smartlms.persistence.memory import MemoryStore, MemoryUnitOfWork
from smartlms.persistence.repository import (
    BookRepository,
    NotificationRepository,
    Repository,
    RequestRepository,
    TransactionRepository,
    UnitOfWork,
    UserRepository,
)
from smartlms.persistence.sqlite import Database, SQLiteUnitOfWork

__all__ = [
    "BookRepository",
    "Database",
    "MemoryStore",
    "MemoryUnitOfWork",
    "NotificationRepository",
    "Repository",
    "RequestRepository",
    "SQLiteUnitOfWork",
    "TransactionRepository",
    "UnitOfWork",
    "UserRepository",
]
