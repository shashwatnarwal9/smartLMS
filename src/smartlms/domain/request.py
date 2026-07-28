"""Book request — a member asking a librarian to issue a title."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from enum import Enum
from typing import Any, TypeVar

from smartlms.domain.base import Entity
from smartlms.domain.exceptions import InvalidStateError

RequestT = TypeVar("RequestT", bound="BookRequest")


class RequestStatus(str, Enum):
    """Where a request is in its lifecycle."""

    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"

    def __str__(self) -> str:
        """Human-readable description."""
        return self.value


class BookRequest(Entity):
    """A member's request for a book, awaiting librarian action.

    The status transitions are guarded here rather than in the service, so an
    approved request can never be silently re-approved by a second click.
    """

    def __init__(
        self,
        request_id: str,
        book_id: str,
        member_id: str,
        requested_at: datetime,
        status: RequestStatus = RequestStatus.PENDING,
        approved_at: datetime | None = None,
        approved_by: str | None = None,
        rejection_reason: str | None = None,
        transaction_id: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._request_id = request_id
        self._book_id = book_id
        self._member_id = member_id
        self._requested_at = requested_at
        self._status = status
        self._approved_at = approved_at
        self._approved_by = approved_by
        self._rejection_reason = rejection_reason
        self._transaction_id = transaction_id

    @property
    def id(self) -> str:
        """The id."""
        return self._request_id

    @property
    def request_id(self) -> str:
        """The request id."""
        return self._request_id

    @property
    def book_id(self) -> str:
        """The book id."""
        return self._book_id

    @property
    def member_id(self) -> str:
        """The member id."""
        return self._member_id

    @property
    def requested_at(self) -> datetime:
        """The requested at."""
        return self._requested_at

    @property
    def status(self) -> RequestStatus:
        """The status."""
        return self._status

    @property
    def approved_at(self) -> datetime | None:
        """The approved at."""
        return self._approved_at

    @property
    def approved_by(self) -> str | None:
        """The approved by."""
        return self._approved_by

    @property
    def rejection_reason(self) -> str | None:
        """The rejection reason."""
        return self._rejection_reason

    @property
    def transaction_id(self) -> str | None:
        """The transaction id."""
        return self._transaction_id

    @property
    def is_pending(self) -> bool:
        """The is pending."""
        return self._status is RequestStatus.PENDING

    def _require_pending(self) -> None:
        """Require pending."""
        if not self.is_pending:
            raise InvalidStateError(
                f"Request is already {self._status.value}", request_id=self._request_id
            )

    def approve(self, approver_id: str, at: datetime, transaction_id: str) -> None:
        """Mark approved and link the issue transaction it produced."""
        self._require_pending()
        self._status = RequestStatus.COMPLETED
        self._approved_at = at
        self._approved_by = approver_id
        self._transaction_id = transaction_id

    def reject(self, reason: str = "") -> None:
        """Turn the request down, with a reason the member will see."""
        self._require_pending()
        self._status = RequestStatus.REJECTED
        self._rejection_reason = reason or "No reason given"

    def cancel(self) -> None:
        """Member withdrew the request."""
        self._require_pending()
        self._status = RequestStatus.CANCELLED

    def to_row(self) -> dict[str, Any]:
        """To row."""
        return {
            "request_id": self._request_id,
            "book_id": self._book_id,
            "user_id": self._member_id,
            "request_date": self._requested_at.isoformat(),
            "status": self._status.value,
            "approval_date": self._approved_at.isoformat() if self._approved_at else None,
            "approved_by": self._approved_by,
            "rejection_reason": self._rejection_reason,
            "transaction_id": self._transaction_id,
        }

    @classmethod
    def from_row(cls: type[RequestT], row: Mapping[str, Any]) -> RequestT:
        """From row."""

        def parse(value: Any) -> datetime | None:
            if value is None:
                return None
            return datetime.fromisoformat(value) if isinstance(value, str) else value

        return cls(
            request_id=str(row["request_id"]),
            book_id=str(row["book_id"]),
            member_id=str(row.get("user_id") or row.get("member_id")),
            requested_at=parse(row.get("request_date")) or datetime(2024, 1, 1),
            status=RequestStatus(str(row.get("status") or "Pending")),
            approved_at=parse(row.get("approval_date")),
            approved_by=row.get("approved_by"),
            rejection_reason=row.get("rejection_reason"),
            transaction_id=row.get("transaction_id"),
        )

    def __str__(self) -> str:
        """Human-readable description."""
        return f"Request {self._request_id} ({self._status}): book {self._book_id}"
