"""Pure business entities: no I/O, no SQL, no tkinter, no Flask.

Nothing in this package imports from ``services``, ``persistence`` or
``interfaces`` — the dependency rule points one way only, and a test in
``tests/test_architecture.py`` fails CI if that stops being true.

``__all__`` below is the curated public surface: ``from smartlms.domain import
Member`` works, while helpers such as ``smartlms.domain.base`` stay internal
detail that callers are not encouraged to reach for.
"""

from __future__ import annotations

from smartlms.domain.base import Entity, Identifiable
from smartlms.domain.book import ISBN, Book, Genre
from smartlms.domain.clock import Clock, FixedClock, SystemClock
from smartlms.domain.exceptions import (
    AuthenticationError,
    BookNotFoundError,
    BookUnavailableError,
    FineLimitExceededError,
    InvalidISBNError,
    InvalidStateError,
    MemberLimitExceededError,
    NotFoundError,
    PersistenceError,
    RequestNotFoundError,
    SmartLMSError,
    TransactionNotFoundError,
    UserAlreadyExistsError,
    UserNotFoundError,
    ValidationError,
    WaiverNotAllowedError,
)
from smartlms.domain.fine import FineCalculator, FinePolicy, Money
from smartlms.domain.library import Library
from smartlms.domain.protocols import SupportsNotification, SupportsSearch
from smartlms.domain.request import BookRequest, RequestStatus
from smartlms.domain.transaction import (
    DateRange,
    IssueTransaction,
    RenewTransaction,
    ReservationTransaction,
    ReturnTransaction,
    Transaction,
    TransactionStatus,
)
from smartlms.domain.user import (
    AuditableMixin,
    AuditLog,
    BorrowingRecord,
    HeadLibrarian,
    Librarian,
    Member,
    ReportingMixin,
    Staff,
    User,
)

__all__ = [
    "ISBN",
    "AuditLog",
    "AuditableMixin",
    "AuthenticationError",
    "Book",
    "BookNotFoundError",
    "BookRequest",
    "BookUnavailableError",
    "BorrowingRecord",
    "Clock",
    "DateRange",
    "Entity",
    "FineCalculator",
    "FineLimitExceededError",
    "FinePolicy",
    "FixedClock",
    "Genre",
    "HeadLibrarian",
    "Identifiable",
    "InvalidISBNError",
    "InvalidStateError",
    "IssueTransaction",
    "Librarian",
    "Library",
    "Member",
    "MemberLimitExceededError",
    "Money",
    "NotFoundError",
    "PersistenceError",
    "RenewTransaction",
    "ReportingMixin",
    "RequestNotFoundError",
    "RequestStatus",
    "ReservationTransaction",
    "ReturnTransaction",
    "SmartLMSError",
    "Staff",
    "SupportsNotification",
    "SupportsSearch",
    "SystemClock",
    "Transaction",
    "TransactionNotFoundError",
    "TransactionStatus",
    "User",
    "UserAlreadyExistsError",
    "UserNotFoundError",
    "ValidationError",
    "WaiverNotAllowedError",
]
