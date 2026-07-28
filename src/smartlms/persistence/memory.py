"""In-memory adapters used by the tests.

These store *rows*, not objects, and rebuild entities on every read. Holding
live objects would be faster but would hide serialisation bugs and give tests
aliasing behaviour that SQLite does not have — a test that passes only because
it mutated the same object the "database" holds is a test that lies.
"""

from __future__ import annotations

import copy
import itertools
from datetime import datetime
from typing import Any, cast

from smartlms.domain.book import Book
from smartlms.domain.request import BookRequest, RequestStatus
from smartlms.domain.transaction import IssueTransaction, Transaction
from smartlms.domain.user import HeadLibrarian, Librarian, Member, Staff, User
from smartlms.persistence.repository import (
    BookRepository,
    NotificationRepository,
    RequestRepository,
    TransactionRepository,
    UnitOfWork,
    UserRepository,
)

_USER_CLASSES: dict[str, type[User]] = {
    "Member": Member,
    "Librarian": Librarian,
    "HeadLibrarian": HeadLibrarian,
    "Staff": Staff,
}


class MemoryStore:
    """The shared tables all in-memory repositories read and write."""

    def __init__(self) -> None:
        self.books: dict[str, dict[str, Any]] = {}
        self.users: dict[str, dict[str, Any]] = {}
        self.transactions: dict[str, dict[str, Any]] = {}
        self.requests: dict[str, dict[str, Any]] = {}
        self.notifications: list[dict[str, Any]] = []
        self._ids = itertools.count(1)

    def next_id(self) -> int:
        """Return the next sequence value."""
        return next(self._ids)

    def snapshot(self) -> dict[str, Any]:
        """Deep-copy every table for rollback."""
        return {
            "books": copy.deepcopy(self.books),
            "users": copy.deepcopy(self.users),
            "transactions": copy.deepcopy(self.transactions),
            "requests": copy.deepcopy(self.requests),
            "notifications": copy.deepcopy(self.notifications),
        }

    def restore(self, snap: dict[str, Any]) -> None:
        """Put the tables back to a snapshot."""
        self.books = snap["books"]
        self.users = snap["users"]
        self.transactions = snap["transactions"]
        self.requests = snap["requests"]
        self.notifications = snap["notifications"]


class MemoryBookRepository(BookRepository):
    """MemoryBookRepository."""

    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    def get(self, entity_id: str) -> Book | None:
        """Return the entity, or None."""
        row = self._store.books.get(entity_id)
        return Book.from_row(row) if row else None

    def find_by_isbn(self, isbn: str) -> Book | None:
        """Find by by isbn."""
        for row in self._store.books.values():
            if row["isbn"] == isbn:
                return Book.from_row(row)
        return None

    def list_all(self) -> list[Book]:
        """List all."""
        return sorted(Book.from_row(row) for row in self._store.books.values())

    def save(self, entity: Book) -> None:
        """Insert or update the entity."""
        row = entity.to_row()
        existing = self._store.books.get(entity.id)
        if existing and row.get("pdf_path") is None:
            row["pdf_path"] = existing.get("pdf_path")
        self._store.books[entity.id] = row

    def delete(self, entity_id: str) -> bool:
        """Remove the entity; True when something was removed."""
        return self._store.books.pop(entity_id, None) is not None

    def set_pdf_path(self, book_id: str, pdf_path: str) -> bool:
        """Set the pdf path."""
        row = self._store.books.get(book_id)
        if row is None:
            return False
        row["pdf_path"] = pdf_path
        return True


class MemoryUserRepository(UserRepository):
    """MemoryUserRepository."""

    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    @staticmethod
    def _to_user(row: dict[str, Any]) -> User:
        """To user."""
        cls = _USER_CLASSES.get(str(row.get("role")), Member)
        builder = getattr(cls, "from_row", Member.from_row)
        return cast("User", builder(row))

    def get(self, entity_id: str) -> User | None:
        """Return the entity, or None."""
        row = self._store.users.get(entity_id)
        return self._to_user(row) if row else None

    def list_all(self) -> list[User]:
        """List all."""
        return [self._to_user(row) for row in self._store.users.values()]

    def list_by_role(self, role: str) -> list[User]:
        """List by role."""
        return [self._to_user(r) for r in self._store.users.values() if r.get("role") == role]

    def save(self, entity: User) -> None:
        """Insert or update the entity."""
        self._store.users[entity.id] = entity.to_row()

    def delete(self, entity_id: str) -> bool:
        """Remove the entity; True when something was removed."""
        return self._store.users.pop(entity_id, None) is not None


class MemoryTransactionRepository(TransactionRepository):
    """MemoryTransactionRepository."""

    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    def _sorted(self, rows: list[dict[str, Any]]) -> list[Transaction]:
        """Sorted."""
        rows.sort(key=lambda r: str(r["transaction_date"]), reverse=True)
        return [Transaction.from_row(row) for row in rows]

    def get(self, entity_id: str) -> Transaction | None:
        """Return the entity, or None."""
        row = self._store.transactions.get(entity_id)
        return Transaction.from_row(row) if row else None

    def list_all(self) -> list[Transaction]:
        """List all."""
        return self._sorted(list(self._store.transactions.values()))

    def list_by_type(self, type_name: str) -> list[Transaction]:
        """List by type."""
        rows = [r for r in self._store.transactions.values() if r["transaction_type"] == type_name]
        return self._sorted(rows)

    def list_for_member(self, member_id: str, type_name: str | None = None) -> list[Transaction]:
        """List for member."""
        rows = [
            r
            for r in self._store.transactions.values()
            if r["user_id"] == member_id
            and (type_name is None or r["transaction_type"] == type_name)
        ]
        return self._sorted(rows)

    def find_open_issue(self, book_id: str, member_id: str) -> IssueTransaction | None:
        """Find by open issue."""
        for txn in self.list_open_issues(member_id):
            if txn.book_id == book_id:
                return txn
        return None

    def list_open_issues(self, member_id: str | None = None) -> list[IssueTransaction]:
        """List open issues."""
        rows = [
            r
            for r in self._store.transactions.values()
            if r["transaction_type"] == "Issue" and (member_id is None or r["user_id"] == member_id)
        ]
        issues = self._sorted(rows)
        return [t for t in issues if isinstance(t, IssueTransaction) and t.is_open]

    def save(self, entity: Transaction) -> None:
        """Insert or update the entity."""
        self._store.transactions[entity.id] = entity.to_row()

    def delete(self, entity_id: str) -> bool:
        """Remove the entity; True when something was removed."""
        return self._store.transactions.pop(entity_id, None) is not None


class MemoryRequestRepository(RequestRepository):
    """MemoryRequestRepository."""

    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    def _sorted(self, rows: list[dict[str, Any]]) -> list[BookRequest]:
        """Sorted."""
        rows.sort(key=lambda r: str(r["request_date"]), reverse=True)
        return [BookRequest.from_row(row) for row in rows]

    def get(self, entity_id: str) -> BookRequest | None:
        """Return the entity, or None."""
        row = self._store.requests.get(entity_id)
        return BookRequest.from_row(row) if row else None

    def list_all(self) -> list[BookRequest]:
        """List all."""
        return self._sorted(list(self._store.requests.values()))

    def list_by_status(self, status: RequestStatus | None = None) -> list[BookRequest]:
        """List by status."""
        rows = [
            r
            for r in self._store.requests.values()
            if status is None or r["status"] == status.value
        ]
        return self._sorted(rows)

    def list_for_member(
        self, member_id: str, status: RequestStatus | None = None
    ) -> list[BookRequest]:
        """List for member."""
        rows = [
            r
            for r in self._store.requests.values()
            if r["user_id"] == member_id and (status is None or r["status"] == status.value)
        ]
        return self._sorted(rows)

    def save(self, entity: BookRequest) -> None:
        """Insert or update the entity."""
        self._store.requests[entity.id] = entity.to_row()

    def delete(self, entity_id: str) -> bool:
        """Remove the entity; True when something was removed."""
        return self._store.requests.pop(entity_id, None) is not None


class MemoryNotificationRepository(NotificationRepository):
    """MemoryNotificationRepository."""

    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    def add(self, user_id: str, message: str, category: str, created_at: datetime) -> None:
        """Add an item."""
        self._store.notifications.append(
            {
                "id": self._store.next_id(),
                "user_id": user_id,
                "message": message,
                "category": category,
                "created_at": created_at.isoformat(),
                "is_read": 0,
            }
        )

    def list_for_user(self, user_id: str, unread_only: bool = False) -> list[dict[str, object]]:
        """List for user."""
        items = [
            dict(n)
            for n in self._store.notifications
            if n["user_id"] == user_id and (not unread_only or not n["is_read"])
        ]
        items.sort(key=lambda n: str(n["created_at"]), reverse=True)
        return items

    def mark_read(self, user_id: str) -> None:
        """Mark every notification as read."""
        for note in self._store.notifications:
            if note["user_id"] == user_id:
                note["is_read"] = 1

    def clear(self, user_id: str) -> None:
        """Remove every item."""
        self._store.notifications = [
            n for n in self._store.notifications if n["user_id"] != user_id
        ]


class MemoryUnitOfWork(UnitOfWork):
    """Snapshot/restore stands in for BEGIN/ROLLBACK.

    Cheap because the tables are small dicts of plain rows, and it gives tests
    the same all-or-nothing guarantee the SQLite adapter provides.
    """

    def __init__(self, store: MemoryStore | None = None) -> None:
        self.store = store or MemoryStore()
        self.books = MemoryBookRepository(self.store)
        self.users = MemoryUserRepository(self.store)
        self.transactions = MemoryTransactionRepository(self.store)
        self.requests = MemoryRequestRepository(self.store)
        self.notifications = MemoryNotificationRepository(self.store)
        self._snapshot: dict[str, Any] | None = None

    def __enter__(self) -> MemoryUnitOfWork:
        """Begin the transaction."""
        self._snapshot = self.store.snapshot()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        """Commit on success, roll back on failure."""
        if exc_type is not None and self._snapshot is not None:
            self.store.restore(self._snapshot)
        self._snapshot = None
