"""Transaction hierarchy — hierarchical inheritance and real polymorphism.

::

    Transaction (ABC)
      ├── IssueTransaction        takes a copy off the shelf, opens a loan
      ├── ReturnTransaction       puts it back, charges any fine
      ├── RenewTransaction        moves the due date forward
      └── ReservationTransaction  queues for a title that is fully out

Every subclass implements ``execute(book, member)`` with genuinely different
behaviour, so ``for txn in transactions: txn.execute(book, member)`` dispatches
polymorphically. (In the version this replaces, both ``execute`` methods just
set ``status = "Completed"`` and returned ``True`` — polymorphism in name only.)
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, ClassVar, TypeVar

from smartlms.domain.base import Entity
from smartlms.domain.book import Book
from smartlms.domain.exceptions import InvalidStateError
from smartlms.domain.fine import FinePolicy, Money
from smartlms.domain.user import Member

TxnT = TypeVar("TxnT", bound="Transaction")


class TransactionStatus(str, Enum):
    """Lifecycle of a transaction."""

    PENDING = "Pending"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"

    def __str__(self) -> str:
        """Human-readable description."""
        return self.value


@dataclass(frozen=True, slots=True)
class DateRange:
    """A closed period of time — a value object owned by the transaction.

    Composition: an ``IssueTransaction`` creates its ``DateRange`` and the
    range has no independent existence. ``slots=True`` for the same reason as
    ``Money``: many of these exist per report and none needs a ``__dict__``.
    """

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        """Validate and normalise after dataclass construction."""
        if self.end < self.start:
            raise InvalidStateError(f"DateRange ends ({self.end}) before it starts ({self.start})")

    @property
    def days(self) -> int:
        """Whole days spanned."""
        return (self.end.date() - self.start.date()).days

    def __contains__(self, moment: object) -> bool:
        """``some_datetime in date_range``."""
        if not isinstance(moment, datetime):
            return False
        return self.start <= moment <= self.end

    def is_expired_at(self, moment: datetime) -> bool:
        """True when ``moment`` is past the end of the range."""
        return moment.date() > self.end.date()

    def extended_by(self, days: int) -> DateRange:
        """A new range with a later end — value objects never mutate."""
        return DateRange(self.start, self.end + timedelta(days=days))

    def __str__(self) -> str:
        """Human-readable description."""
        return f"{self.start:%Y-%m-%d} to {self.end:%Y-%m-%d}"


class Transaction(Entity):
    """Abstract base for everything that happens to a book.

    ``_status`` is **protected**: subclasses set it as part of ``execute``,
    outside code reads it through the ``status`` property.
    """

    #: Registry filled by ``__init_subclass__`` so rows can be rebuilt into the
    #: right class without an if/elif ladder.
    _registry: ClassVar[dict[str, type[Transaction]]] = {}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Auto-register each concrete subclass under its type name."""
        super().__init_subclass__(**kwargs)
        if not getattr(cls, "__abstractmethods__", None):
            Transaction._registry[cls.type_name()] = cls

    def __init__(
        self,
        transaction_id: str,
        book_id: str,
        member_id: str,
        occurred_at: datetime,
        status: TransactionStatus = TransactionStatus.PENDING,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        if not transaction_id.strip():
            raise InvalidStateError("Transaction id cannot be blank")
        self._transaction_id = transaction_id
        self._book_id = book_id
        self._member_id = member_id
        self._occurred_at = occurred_at
        self._status = status
        self._cancel_reason = ""

    # --- identity ---------------------------------------------------------------------
    @property
    def id(self) -> str:
        """The id."""
        return self._transaction_id

    @property
    def transaction_id(self) -> str:
        """The transaction id."""
        return self._transaction_id

    @property
    def book_id(self) -> str:
        """The book id."""
        return self._book_id

    @property
    def member_id(self) -> str:
        """The member id."""
        return self._member_id

    @property
    def occurred_at(self) -> datetime:
        """The occurred at."""
        return self._occurred_at

    @property
    def status(self) -> TransactionStatus:
        """The status."""
        return self._status

    # --- the polymorphic contract ------------------------------------------------------
    @classmethod
    def type_name(cls) -> str:
        """Storage discriminator, e.g. ``"Issue"``. Derived from the class name."""
        return cls.__name__.removesuffix("Transaction")

    @property
    def transaction_type(self) -> str:
        """Human/storage name of this transaction kind."""
        return type(self).type_name()

    @abstractmethod
    def execute(self, book: Book, member: Member) -> None:
        """Apply this transaction to the given book and member.

        Implementations mutate domain state and set ``_status``. They raise
        domain exceptions (``BookUnavailableError``, ``MemberLimitExceededError``…)
        rather than returning False, so callers cannot ignore a failure.
        """

    def cancel(self, reason: str = "") -> None:
        """Mark a pending transaction cancelled."""
        if self._status is TransactionStatus.COMPLETED:
            raise InvalidStateError("Completed transactions cannot be cancelled")
        self._status = TransactionStatus.CANCELLED
        self._cancel_reason = reason

    # --- serialisation ------------------------------------------------------------------
    def to_row(self) -> dict[str, Any]:
        """Flatten to the storage shape; subclasses extend ``payload``."""
        return {
            "transaction_id": self._transaction_id,
            "book_id": self._book_id,
            "user_id": self._member_id,
            "transaction_type": self.transaction_type,
            "transaction_date": self._occurred_at.isoformat(),
            "status": self._status.value,
            "payload": self._payload(),
        }

    def _payload(self) -> dict[str, Any]:
        """Subclass-specific fields (protected hook)."""
        return {}

    @staticmethod
    def _parse(value: Any) -> datetime | None:
        """Parse an ISO timestamp that may already be a datetime, or None."""
        if value is None:
            return None
        return datetime.fromisoformat(value) if isinstance(value, str) else value

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> Transaction:
        """Rebuild the right subclass from a stored row.

        Dispatches through ``_registry`` — adding a fifth transaction type
        needs no edit here, which is the Open/Closed principle in practice.
        """
        type_name = str(row.get("transaction_type") or "")
        target = cls._registry.get(type_name)
        if target is None:
            raise InvalidStateError(f"Unknown transaction type {type_name!r}")
        return target._from_row(row)

    @classmethod
    def _from_row(cls, row: Mapping[str, Any]) -> Transaction:
        """Subclass hook: rebuild this concrete type from a stored row."""
        raise NotImplementedError

    @classmethod
    def _base_kwargs(cls, row: Mapping[str, Any]) -> dict[str, Any]:
        """Base kwargs."""
        occurred = cls._parse(row.get("transaction_date"))
        return {
            "transaction_id": str(row["transaction_id"]),
            "book_id": str(row["book_id"]),
            "member_id": str(row.get("user_id") or row.get("member_id")),
            "occurred_at": occurred or datetime(2024, 1, 1),
            "status": TransactionStatus(str(row.get("status") or "Pending")),
        }

    def __str__(self) -> str:
        """Human-readable description."""
        return (
            f"{self.transaction_type} {self._transaction_id}: "
            f"book {self._book_id} / member {self._member_id}"
        )

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return (
            f"{type(self).__name__}(id={self._transaction_id!r}, book={self._book_id!r}, "
            f"member={self._member_id!r}, status={self._status.value!r})"
        )


class IssueTransaction(Transaction):
    """Lending a copy out. Composes the loan ``DateRange``."""

    DEFAULT_LOAN_DAYS = 14

    def __init__(
        self,
        transaction_id: str,
        book_id: str,
        member_id: str,
        occurred_at: datetime,
        period: DateRange,
        returned_on: datetime | None = None,
        fine: Money | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            transaction_id=transaction_id,
            book_id=book_id,
            member_id=member_id,
            occurred_at=occurred_at,
            **kwargs,
        )
        self._period = period  # composition: owned, lifetime-bound
        self._returned_on = returned_on
        self._fine = fine or Money.zero()

    @classmethod
    def create(
        cls: type[TxnT],
        transaction_id: str,
        book_id: str,
        member_id: str,
        *,
        now: datetime,
        loan_days: int = DEFAULT_LOAN_DAYS,
    ) -> TxnT:
        """Alternative constructor: build the loan period from a loan length.

        Callers say "issue this for 14 days"; the class works out the dates,
        so no caller ever hand-rolls ``now + timedelta(days=...)`` again.
        """
        return cls(
            transaction_id=transaction_id,
            book_id=book_id,
            member_id=member_id,
            occurred_at=now,
            period=DateRange(now, now + timedelta(days=loan_days)),
        )

    @property
    def period(self) -> DateRange:
        """The period."""
        return self._period

    @property
    def due_date(self) -> datetime:
        """The due date."""
        return self._period.end

    @property
    def returned_on(self) -> datetime | None:
        """The returned on."""
        return self._returned_on

    @property
    def fine(self) -> Money:
        """The fine."""
        return self._fine

    @property
    def is_open(self) -> bool:
        """True while the book is still out."""
        return self._returned_on is None

    def is_overdue(self, as_of: datetime) -> bool:
        """True when the loan is open and past its due date."""
        return self.is_open and self._period.is_expired_at(as_of)

    def execute(self, book: Book, member: Member) -> None:
        """Take a copy off the shelf and open the loan.

        Raises:
            BookUnavailableError: no copies on the shelf.
            MemberLimitExceededError: member already at the loan limit.
            FineLimitExceededError: member owes too much to borrow.
        """
        member.assert_can_borrow()
        book.borrow()
        member.borrowing_record.start_loan(book.id, self._period.end)
        member.note_genre(str(book.genre))
        self._status = TransactionStatus.COMPLETED

    def close(self, returned_on: datetime, fine: Money) -> None:
        """Record that this loan ended (called by the matching return)."""
        self._returned_on = returned_on
        self._fine = fine

    def renew_to(self, new_due: datetime) -> None:
        """Move the due date forward (called by a RenewTransaction)."""
        if not self.is_open:
            raise InvalidStateError("Cannot renew a closed loan", transaction_id=self.id)
        self._period = DateRange(self._period.start, new_due)

    def _payload(self) -> dict[str, Any]:
        """Payload."""
        return {
            "start_date": self._period.start.isoformat(),
            "due_date": self._period.end.isoformat(),
            "return_date": self._returned_on.isoformat() if self._returned_on else None,
            "fine_amount": str(self._fine.amount),
        }

    @classmethod
    def _from_row(cls: type[TxnT], row: Mapping[str, Any]) -> TxnT:
        """From row."""
        payload = row.get("payload") or {}
        base = cls._base_kwargs(row)
        start = cls._parse(payload.get("start_date")) or base["occurred_at"]
        due = cls._parse(payload.get("due_date")) or start + timedelta(
            days=IssueTransaction.DEFAULT_LOAN_DAYS
        )
        return cls(
            period=DateRange(start, due),
            returned_on=cls._parse(payload.get("return_date")),
            fine=Money.of(payload.get("fine_amount") or 0),
            **base,
        )


class ReturnTransaction(Transaction):
    """Taking a copy back, charging whatever the fine policy says is owed."""

    def __init__(
        self,
        transaction_id: str,
        book_id: str,
        member_id: str,
        occurred_at: datetime,
        issue_transaction_id: str,
        due_date: datetime,
        fine: Money | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            transaction_id=transaction_id,
            book_id=book_id,
            member_id=member_id,
            occurred_at=occurred_at,
            **kwargs,
        )
        self._issue_transaction_id = issue_transaction_id
        self._due_date = due_date
        self._fine = fine or Money.zero()

    @classmethod
    def create(
        cls: type[TxnT],
        transaction_id: str,
        issue: IssueTransaction,
        *,
        now: datetime,
        policy: FinePolicy | None = None,
    ) -> TxnT:
        """Alternative constructor: derive the fine from the loan being closed.

        The fine is computed against the *actual return moment*, not
        ``datetime.now()`` read a second time somewhere else — the old code
        used two different clocks for one event.
        """
        fine_policy = policy or FinePolicy()
        days_late = max(0, (now.date() - issue.due_date.date()).days)
        return cls(
            transaction_id=transaction_id,
            book_id=issue.book_id,
            member_id=issue.member_id,
            occurred_at=now,
            issue_transaction_id=issue.id,
            due_date=issue.due_date,
            fine=fine_policy.for_days(days_late),
        )

    @property
    def issue_transaction_id(self) -> str:
        """The issue transaction id."""
        return self._issue_transaction_id

    @property
    def due_date(self) -> datetime:
        """The due date."""
        return self._due_date

    @property
    def fine(self) -> Money:
        """The fine."""
        return self._fine

    @property
    def days_late(self) -> int:
        """The days late."""
        return max(0, (self._occurred_at.date() - self._due_date.date()).days)

    def execute(self, book: Book, member: Member) -> None:
        """Shelve the copy, close the loan, and charge any fine."""
        member.borrowing_record.end_loan(book.id)
        book.return_copy()
        if self._fine:
            member.apply_fine(self._fine)
        self._status = TransactionStatus.COMPLETED

    def _payload(self) -> dict[str, Any]:
        """Payload."""
        return {
            "issue_transaction_id": self._issue_transaction_id,
            "due_date": self._due_date.isoformat(),
            "return_date": self._occurred_at.isoformat(),
            "fine_amount": str(self._fine.amount),
        }

    @classmethod
    def _from_row(cls, row: Mapping[str, Any]) -> ReturnTransaction:
        """Rebuild a ReturnTransaction from a stored row."""
        payload = row.get("payload") or {}
        base = cls._base_kwargs(row)
        return cls(
            issue_transaction_id=str(payload.get("issue_transaction_id") or ""),
            due_date=cls._parse(payload.get("due_date")) or base["occurred_at"],
            fine=Money.of(payload.get("fine_amount") or 0),
            **base,
        )


class RenewTransaction(Transaction):
    """Extending a loan the member already has."""

    DEFAULT_EXTENSION_DAYS = 7
    MAX_RENEWALS = 2

    def __init__(
        self,
        transaction_id: str,
        book_id: str,
        member_id: str,
        occurred_at: datetime,
        issue_transaction_id: str,
        new_due_date: datetime,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            transaction_id=transaction_id,
            book_id=book_id,
            member_id=member_id,
            occurred_at=occurred_at,
            **kwargs,
        )
        self._issue_transaction_id = issue_transaction_id
        self._new_due_date = new_due_date

    @classmethod
    def create(
        cls: type[TxnT],
        transaction_id: str,
        issue: IssueTransaction,
        *,
        now: datetime,
        extension_days: int = DEFAULT_EXTENSION_DAYS,
    ) -> TxnT:
        """Alternative constructor: extend an open loan from its current due date."""
        if not issue.is_open:
            raise InvalidStateError("Cannot renew a returned book", book_id=issue.book_id)
        if issue.is_overdue(now):
            raise InvalidStateError(
                "Overdue loans must be returned, not renewed", book_id=issue.book_id
            )
        return cls(
            transaction_id=transaction_id,
            book_id=issue.book_id,
            member_id=issue.member_id,
            occurred_at=now,
            issue_transaction_id=issue.id,
            new_due_date=issue.due_date + timedelta(days=extension_days),
        )

    @property
    def issue_transaction_id(self) -> str:
        """The issue transaction id."""
        return self._issue_transaction_id

    @property
    def new_due_date(self) -> datetime:
        """The new due date."""
        return self._new_due_date

    def execute(self, book: Book, member: Member) -> None:
        """Push the due date forward on the member's open loan."""
        member.borrowing_record.extend_loan(book.id, self._new_due_date)
        self._status = TransactionStatus.COMPLETED

    def _payload(self) -> dict[str, Any]:
        """Payload."""
        return {
            "issue_transaction_id": self._issue_transaction_id,
            "new_due_date": self._new_due_date.isoformat(),
        }

    @classmethod
    def _from_row(cls, row: Mapping[str, Any]) -> RenewTransaction:
        """Rebuild a RenewTransaction from a stored row."""
        payload = row.get("payload") or {}
        base = cls._base_kwargs(row)
        return cls(
            issue_transaction_id=str(payload.get("issue_transaction_id") or ""),
            new_due_date=cls._parse(payload.get("new_due_date")) or base["occurred_at"],
            **base,
        )


class ReservationTransaction(Transaction):
    """Queueing for a title whose copies are all out.

    Only valid when the book is *unavailable* — if a copy is on the shelf the
    member should simply borrow it, and reserving instead would silently do
    nothing. That validation is the behaviour this class contributes.
    """

    def __init__(
        self,
        transaction_id: str,
        book_id: str,
        member_id: str,
        occurred_at: datetime,
        fulfilled: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            transaction_id=transaction_id,
            book_id=book_id,
            member_id=member_id,
            occurred_at=occurred_at,
            **kwargs,
        )
        self._fulfilled = fulfilled

    @classmethod
    def create(
        cls: type[TxnT], transaction_id: str, book_id: str, member_id: str, *, now: datetime
    ) -> TxnT:
        """Create."""
        return cls(
            transaction_id=transaction_id,
            book_id=book_id,
            member_id=member_id,
            occurred_at=now,
        )

    @property
    def fulfilled(self) -> bool:
        """The fulfilled."""
        return self._fulfilled

    def fulfil(self) -> None:
        """Mark the reservation as satisfied (a copy came back for it)."""
        self._fulfilled = True

    def execute(self, book: Book, member: Member) -> None:
        """Record the reservation, refusing pointless ones.

        Raises:
            InvalidStateError: the book is available (borrow it instead), or
                the member already holds a copy.
        """
        if book.is_available():
            raise InvalidStateError(
                "Copies are available - borrow instead of reserving", book_id=book.id
            )
        if book.id in member.borrowing_record:
            raise InvalidStateError("You already have this book on loan", book_id=book.id)
        self._status = TransactionStatus.COMPLETED

    def _payload(self) -> dict[str, Any]:
        """Payload."""
        return {"fulfilled": self._fulfilled}

    @classmethod
    def _from_row(cls: type[TxnT], row: Mapping[str, Any]) -> TxnT:
        """From row."""
        payload = row.get("payload") or {}
        return cls(fulfilled=bool(payload.get("fulfilled")), **cls._base_kwargs(row))
