"""SQLite implementations of the repository ports.

Every statement is parameterised with ``?`` placeholders. There is no
f-string, ``%`` or ``+`` anywhere near a SQL string in this module — the few
places that interpolate an identifier build it from a fixed whitelist.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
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
from smartlms.persistence.sqlite.database import Database, _loads

_USER_CLASSES: dict[str, type[User]] = {
    "Member": Member,
    "Librarian": Librarian,
    "HeadLibrarian": HeadLibrarian,
    "Staff": Staff,
}


class SQLiteBookRepository(BookRepository):
    """Books stored one row per title."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, entity_id: str) -> Book | None:
        """Return the entity, or None."""
        row = self._db.query_one("SELECT * FROM books WHERE book_id = ?", (entity_id,))
        return Book.from_row(dict(row)) if row else None

    def find_by_isbn(self, isbn: str) -> Book | None:
        """Look a title up by its ISBN."""
        row = self._db.query_one("SELECT * FROM books WHERE isbn = ?", (isbn,))
        return Book.from_row(dict(row)) if row else None

    def list_all(self) -> list[Book]:
        """Every entity in the store."""
        rows = self._db.query("SELECT * FROM books ORDER BY title")
        return [Book.from_row(dict(row)) for row in rows]

    def save(self, entity: Book) -> None:
        """Insert or update the entity."""
        row = entity.to_row()
        self._db.execute(
            """
            INSERT INTO books (book_id, title, author, isbn, genre, publication_year,
                               total_copies, available_copies, description, borrow_count,
                               rating, created_at, pdf_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(book_id) DO UPDATE SET
                title=excluded.title, author=excluded.author, isbn=excluded.isbn,
                genre=excluded.genre, publication_year=excluded.publication_year,
                total_copies=excluded.total_copies, available_copies=excluded.available_copies,
                description=excluded.description, borrow_count=excluded.borrow_count,
                rating=excluded.rating,
                pdf_path=COALESCE(excluded.pdf_path, books.pdf_path)
            """,
            (
                row["book_id"],
                row["title"],
                row["author"],
                row["isbn"],
                row["genre"],
                row["publication_year"],
                row["total_copies"],
                row["available_copies"],
                row["description"],
                row["borrow_count"],
                row["rating"],
                row["created_at"],
                row["pdf_path"],
            ),
        )

    def delete(self, entity_id: str) -> bool:
        """Remove the entity; True when something was removed."""
        return self._db.execute("DELETE FROM books WHERE book_id = ?", (entity_id,)).rowcount > 0

    def set_pdf_path(self, book_id: str, pdf_path: str) -> bool:
        """Set the pdf path."""
        cursor = self._db.execute(
            "UPDATE books SET pdf_path = ? WHERE book_id = ?", (pdf_path, book_id)
        )
        return cursor.rowcount > 0


class SQLiteUserRepository(UserRepository):
    """Users, with role-specific fields in a JSON ``data`` column."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _to_user(row: sqlite3.Row | Mapping[str, Any]) -> User:
        """To user."""
        record = dict(row)
        payload = _loads(record.get("data"))
        merged: dict[str, Any] = {**payload, **record}
        merged.pop("data", None)
        cls = _USER_CLASSES.get(str(record.get("role")), Member)
        builder = getattr(cls, "from_row", None)
        if builder is None:  # pragma: no cover - Staff has no bespoke builder
            return Member.from_row(merged)
        return cast("User", builder(merged))

    def get(self, entity_id: str) -> User | None:
        """Return the entity, or None."""
        row = self._db.query_one("SELECT * FROM users WHERE user_id = ?", (entity_id,))
        return self._to_user(row) if row else None

    def list_all(self) -> list[User]:
        """Every entity in the store."""
        return [self._to_user(row) for row in self._db.query("SELECT * FROM users ORDER BY name")]

    def list_by_role(self, role: str) -> list[User]:
        """Every user with the given role."""
        rows = self._db.query("SELECT * FROM users WHERE role = ? ORDER BY name", (role,))
        return [self._to_user(row) for row in rows]

    def save(self, entity: User) -> None:
        """Insert or update the entity."""
        row = entity.to_row()
        core = {
            "user_id",
            "name",
            "email",
            "password_hash",
            "role",
            "created_at",
            "theme_preference",
            "must_change_password",
        }
        extra = {k: v for k, v in row.items() if k not in core}
        self._db.execute(
            """
            INSERT INTO users (user_id, name, email, password_hash, role,
                               must_change_password, theme_preference, data, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                name=excluded.name, email=excluded.email,
                password_hash=excluded.password_hash, role=excluded.role,
                must_change_password=excluded.must_change_password,
                theme_preference=excluded.theme_preference, data=excluded.data
            """,
            (
                row["user_id"],
                row["name"],
                row["email"],
                row["password_hash"],
                row["role"],
                int(row["must_change_password"]),
                row["theme_preference"],
                json.dumps(extra),
                row["created_at"],
            ),
        )

    def delete(self, entity_id: str) -> bool:
        """Remove the entity; True when something was removed."""
        return self._db.execute("DELETE FROM users WHERE user_id = ?", (entity_id,)).rowcount > 0


class SQLiteTransactionRepository(TransactionRepository):
    """The transaction ledger; subclass is chosen by ``transaction_type``."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _to_transaction(row: sqlite3.Row) -> Transaction:
        """To transaction."""
        record = dict(row)
        record["payload"] = _loads(record.get("payload"))
        return Transaction.from_row(record)

    def get(self, entity_id: str) -> Transaction | None:
        """Return the entity, or None."""
        row = self._db.query_one(
            "SELECT * FROM transactions WHERE transaction_id = ?", (entity_id,)
        )
        return self._to_transaction(row) if row else None

    def list_all(self) -> list[Transaction]:
        """Every entity in the store."""
        rows = self._db.query("SELECT * FROM transactions ORDER BY transaction_date DESC")
        return [self._to_transaction(row) for row in rows]

    def list_by_type(self, type_name: str) -> list[Transaction]:
        """Every transaction of one kind, newest first."""
        rows = self._db.query(
            "SELECT * FROM transactions WHERE transaction_type = ? ORDER BY transaction_date DESC",
            (type_name,),
        )
        return [self._to_transaction(row) for row in rows]

    def list_for_member(self, member_id: str, type_name: str | None = None) -> list[Transaction]:
        """One member's records, newest first."""
        if type_name:
            rows = self._db.query(
                "SELECT * FROM transactions WHERE user_id = ? AND transaction_type = ?"
                " ORDER BY transaction_date DESC",
                (member_id, type_name),
            )
        else:
            rows = self._db.query(
                "SELECT * FROM transactions WHERE user_id = ? ORDER BY transaction_date DESC",
                (member_id,),
            )
        return [self._to_transaction(row) for row in rows]

    def find_open_issue(self, book_id: str, member_id: str) -> IssueTransaction | None:
        """Find by open issue."""
        rows = self._db.query(
            "SELECT * FROM transactions WHERE transaction_type = 'Issue' AND book_id = ?"
            " AND user_id = ? ORDER BY transaction_date DESC",
            (book_id, member_id),
        )
        for row in rows:
            txn = self._to_transaction(row)
            if isinstance(txn, IssueTransaction) and txn.is_open:
                return txn
        return None

    def list_open_issues(self, member_id: str | None = None) -> list[IssueTransaction]:
        """Every loan still outstanding."""
        if member_id:
            rows = self._db.query(
                "SELECT * FROM transactions WHERE transaction_type = 'Issue' AND user_id = ?"
                " ORDER BY transaction_date DESC",
                (member_id,),
            )
        else:
            rows = self._db.query(
                "SELECT * FROM transactions WHERE transaction_type = 'Issue'"
                " ORDER BY transaction_date DESC"
            )
        issues = (self._to_transaction(row) for row in rows)
        return [t for t in issues if isinstance(t, IssueTransaction) and t.is_open]

    def save(self, entity: Transaction) -> None:
        """Insert or update the entity."""
        row = entity.to_row()
        self._db.execute(
            """
            INSERT INTO transactions (transaction_id, book_id, user_id, transaction_type,
                                      transaction_date, status, payload)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(transaction_id) DO UPDATE SET
                status=excluded.status, payload=excluded.payload
            """,
            (
                row["transaction_id"],
                row["book_id"],
                row["user_id"],
                row["transaction_type"],
                row["transaction_date"],
                row["status"],
                json.dumps(row["payload"]),
            ),
        )

    def delete(self, entity_id: str) -> bool:
        """Remove the entity; True when something was removed."""
        return (
            self._db.execute(
                "DELETE FROM transactions WHERE transaction_id = ?", (entity_id,)
            ).rowcount
            > 0
        )


class SQLiteRequestRepository(RequestRepository):
    """Book requests."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, entity_id: str) -> BookRequest | None:
        """Return the entity, or None."""
        row = self._db.query_one("SELECT * FROM requests WHERE request_id = ?", (entity_id,))
        return BookRequest.from_row(dict(row)) if row else None

    def list_all(self) -> list[BookRequest]:
        """Every entity in the store."""
        rows = self._db.query("SELECT * FROM requests ORDER BY request_date DESC")
        return [BookRequest.from_row(dict(row)) for row in rows]

    def list_by_status(self, status: RequestStatus | None = None) -> list[BookRequest]:
        """Requests filtered by status, newest first."""
        if status is None:
            return self.list_all()
        rows = self._db.query(
            "SELECT * FROM requests WHERE status = ? ORDER BY request_date DESC", (status.value,)
        )
        return [BookRequest.from_row(dict(row)) for row in rows]

    def list_for_member(
        self, member_id: str, status: RequestStatus | None = None
    ) -> list[BookRequest]:
        """One member's records, newest first."""
        if status is None:
            rows = self._db.query(
                "SELECT * FROM requests WHERE user_id = ? ORDER BY request_date DESC",
                (member_id,),
            )
        else:
            rows = self._db.query(
                "SELECT * FROM requests WHERE user_id = ? AND status = ?"
                " ORDER BY request_date DESC",
                (member_id, status.value),
            )
        return [BookRequest.from_row(dict(row)) for row in rows]

    def save(self, entity: BookRequest) -> None:
        """Insert or update the entity."""
        row = entity.to_row()
        self._db.execute(
            """
            INSERT INTO requests (request_id, book_id, user_id, request_date, status,
                                  approval_date, approved_by, rejection_reason, transaction_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(request_id) DO UPDATE SET
                status=excluded.status, approval_date=excluded.approval_date,
                approved_by=excluded.approved_by, rejection_reason=excluded.rejection_reason,
                transaction_id=excluded.transaction_id
            """,
            (
                row["request_id"],
                row["book_id"],
                row["user_id"],
                row["request_date"],
                row["status"],
                row["approval_date"],
                row["approved_by"],
                row["rejection_reason"],
                row["transaction_id"],
            ),
        )

    def delete(self, entity_id: str) -> bool:
        """Remove the entity; True when something was removed."""
        return (
            self._db.execute("DELETE FROM requests WHERE request_id = ?", (entity_id,)).rowcount > 0
        )


class SQLiteNotificationRepository(NotificationRepository):
    """Durable notifications — they now survive a restart."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def add(self, user_id: str, message: str, category: str, created_at: datetime) -> None:
        """Add an item."""
        self._db.execute(
            "INSERT INTO notifications (user_id, message, category, created_at)"
            " VALUES (?, ?, ?, ?)",
            (user_id, message, category, created_at.isoformat()),
        )

    def list_for_user(self, user_id: str, unread_only: bool = False) -> list[dict[str, object]]:
        """A user's notifications, newest first."""
        if unread_only:
            rows = self._db.query(
                "SELECT * FROM notifications WHERE user_id = ? AND is_read = 0"
                " ORDER BY created_at DESC",
                (user_id,),
            )
        else:
            rows = self._db.query(
                "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            )
        return [dict(row) for row in rows]

    def mark_read(self, user_id: str) -> None:
        """Mark every notification as read."""
        self._db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))

    def clear(self, user_id: str) -> None:
        """Remove every item."""
        self._db.execute("DELETE FROM notifications WHERE user_id = ?", (user_id,))


class SQLiteUnitOfWork(UnitOfWork):
    """One SQLite transaction per service operation.

    Used as a context manager::

        with uow:
            uow.books.save(book)
            uow.users.save(member)
            uow.transactions.save(txn)

    Either all three land or none do.
    """

    def __init__(self, db: Database) -> None:
        self._db = db
        self.books = SQLiteBookRepository(db)
        self.users = SQLiteUserRepository(db)
        self.transactions = SQLiteTransactionRepository(db)
        self.requests = SQLiteRequestRepository(db)
        self.notifications = SQLiteNotificationRepository(db)

    @property
    def database(self) -> Database:
        """The database."""
        return self._db

    def __enter__(self) -> SQLiteUnitOfWork:
        """Begin the transaction."""
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        """Commit on success, roll back on failure."""
        if exc_type is None:
            self._db.commit()
        else:
            self._db.rollback()
