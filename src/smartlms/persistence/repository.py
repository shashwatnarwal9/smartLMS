"""Repository ports — the abstractions services depend on.

This is the Dependency Inversion rule made concrete: ``services`` import
*these* ABCs, never ``persistence.sqlite``. Swapping SQLite for an in-memory
store (tests) or Postgres (later) touches nothing above this file.

``Repository[T]`` is generic: ``Repository[Book]`` and ``Repository[Member]``
share one contract without duplicating it.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Generic, TypeVar

from smartlms.domain.book import Book
from smartlms.domain.request import BookRequest, RequestStatus
from smartlms.domain.transaction import IssueTransaction, Transaction
from smartlms.domain.user import Member, User

T = TypeVar("T")


class Repository(Generic[T], ABC):
    """Minimum contract every store satisfies: get, list, save, delete."""

    @abstractmethod
    def get(self, entity_id: str) -> T | None:
        """Return the entity, or ``None`` when it does not exist."""

    @abstractmethod
    def list_all(self) -> list[T]:
        """Every entity in the store."""

    @abstractmethod
    def save(self, entity: T) -> None:
        """Insert or update ``entity``."""

    @abstractmethod
    def delete(self, entity_id: str) -> bool:
        """Remove the entity; True when something was removed."""

    def exists(self, entity_id: str) -> bool:
        """Convenience built on :meth:`get` — subclasses may optimise it."""
        return self.get(entity_id) is not None


class BookRepository(Repository[Book], ABC):
    """Books, plus the lookups the catalogue needs."""

    @abstractmethod
    def find_by_isbn(self, isbn: str) -> Book | None:
        """Look a title up by its ISBN."""

    @abstractmethod
    def set_pdf_path(self, book_id: str, pdf_path: str) -> bool:
        """Attach an uploaded PDF to a title."""


class UserRepository(Repository[User], ABC):
    """Users of every role."""

    @abstractmethod
    def list_by_role(self, role: str) -> list[User]:
        """Every user with the given role."""

    def list_members(self) -> list[Member]:
        """Only the members (typed convenience over :meth:`list_by_role`)."""
        return [u for u in self.list_by_role("Member") if isinstance(u, Member)]


class TransactionRepository(Repository[Transaction], ABC):
    """The ledger of everything that happened to a book."""

    @abstractmethod
    def list_for_member(self, member_id: str, type_name: str | None = None) -> list[Transaction]:
        """A member's transactions, newest first, optionally filtered by type."""

    @abstractmethod
    def list_by_type(self, type_name: str) -> list[Transaction]:
        """Every transaction of one kind, newest first."""

    @abstractmethod
    def find_open_issue(self, book_id: str, member_id: str) -> IssueTransaction | None:
        """The unreturned issue transaction for this book/member, if any."""

    @abstractmethod
    def list_open_issues(self, member_id: str | None = None) -> list[IssueTransaction]:
        """Every loan still outstanding, optionally for one member."""


class RequestRepository(Repository[BookRequest], ABC):
    """Member requests awaiting librarian action."""

    @abstractmethod
    def list_by_status(self, status: RequestStatus | None = None) -> list[BookRequest]:
        """Requests filtered by status, newest first."""

    @abstractmethod
    def list_for_member(
        self, member_id: str, status: RequestStatus | None = None
    ) -> list[BookRequest]:
        """One member's requests, newest first."""


class NotificationRepository(ABC):
    """Durable notifications.

    Not a ``Repository[T]``: notifications have no domain entity of their own
    and are only ever read per user, so forcing them into the generic
    contract would add a fake id and two unused methods.
    """

    @abstractmethod
    def add(self, user_id: str, message: str, category: str, created_at: datetime) -> None:
        """Store a notification for a user."""

    @abstractmethod
    def list_for_user(self, user_id: str, unread_only: bool = False) -> list[dict[str, object]]:
        """A user's notifications, newest first."""

    @abstractmethod
    def mark_read(self, user_id: str) -> None:
        """Mark every notification for this user as read."""

    @abstractmethod
    def clear(self, user_id: str) -> None:
        """Delete this user's notifications."""


class UnitOfWork(ABC):
    """Groups repository writes so a failure cannot half-apply an operation.

    ``issue_book`` used to commit the book, the member and the transaction as
    three independent writes; a crash between them left a copy borrowed by
    nobody. Every service operation now runs inside one of these.
    """

    books: BookRepository
    users: UserRepository
    transactions: TransactionRepository
    requests: RequestRepository
    notifications: NotificationRepository

    @abstractmethod
    def __enter__(self) -> UnitOfWork:
        """Begin a transaction."""

    @abstractmethod
    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        """Commit on success, roll back on exception."""
