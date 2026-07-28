"""SmartLMS exception hierarchy.

Custom exceptions are inheritance in practice: every error type IS-A
``SmartLMSError``, so callers can catch the root for "anything this library
raises" or a leaf for one precise failure. Each exception carries structured
context as attributes (not just a formatted string), so interfaces can react
programmatically — e.g. offer "reserve instead" only on ``BookUnavailableError``.
"""

from __future__ import annotations

from typing import Any


class SmartLMSError(Exception):
    """Root of the SmartLMS exception hierarchy.

    Attributes:
        context: Structured keyword context attached at raise time.
    """

    def __init__(self, message: str, **context: Any) -> None:
        super().__init__(message)
        self.context: dict[str, Any] = context

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        ctx = ", ".join(f"{k}={v!r}" for k, v in self.context.items())
        return f"{type(self).__name__}({self.args[0]!r}{', ' + ctx if ctx else ''})"


class NotFoundError(SmartLMSError):
    """A requested record does not exist (intermediate grouping node)."""


class BookNotFoundError(NotFoundError):
    """No book with the given id/ISBN exists."""

    def __init__(self, book_id: str) -> None:
        super().__init__(f"Book {book_id!r} not found", book_id=book_id)
        self.book_id = book_id


class UserNotFoundError(NotFoundError):
    """No user with the given id exists."""

    def __init__(self, user_id: str) -> None:
        super().__init__(f"User {user_id!r} not found", user_id=user_id)
        self.user_id = user_id


class TransactionNotFoundError(NotFoundError):
    """No transaction with the given id exists."""

    def __init__(self, transaction_id: str) -> None:
        super().__init__(f"Transaction {transaction_id!r} not found", transaction_id=transaction_id)
        self.transaction_id = transaction_id


class RequestNotFoundError(NotFoundError):
    """No book request with the given id exists."""

    def __init__(self, request_id: str) -> None:
        super().__init__(f"Request {request_id!r} not found", request_id=request_id)
        self.request_id = request_id


class BookUnavailableError(SmartLMSError):
    """All copies of the book are currently checked out."""

    def __init__(self, book_id: str, title: str = "") -> None:
        super().__init__(
            f"No copies of {title or book_id!r} available", book_id=book_id, title=title
        )
        self.book_id = book_id
        self.title = title


class MemberLimitExceededError(SmartLMSError):
    """The member already has the maximum number of books on loan."""

    def __init__(self, member_id: str, limit: int) -> None:
        super().__init__(
            f"Member {member_id!r} has reached the {limit}-book borrowing limit",
            member_id=member_id,
            limit=limit,
        )
        self.member_id = member_id
        self.limit = limit


class FineLimitExceededError(SmartLMSError):
    """The member's unpaid fine balance blocks further borrowing."""

    def __init__(self, member_id: str, balance: str, limit: str) -> None:
        super().__init__(
            f"Member {member_id!r} owes {balance}, above the {limit} borrowing cut-off",
            member_id=member_id,
            balance=balance,
            limit=limit,
        )
        self.member_id = member_id
        self.balance = balance
        self.limit = limit


class InvalidISBNError(SmartLMSError):
    """A string could not be parsed/validated as an ISBN."""

    def __init__(self, value: str, reason: str) -> None:
        super().__init__(f"Invalid ISBN {value!r}: {reason}", value=value, reason=reason)
        self.value = value
        self.reason = reason


class InvalidStateError(SmartLMSError):
    """An operation would violate a domain invariant (e.g. negative copies)."""


class AuthenticationError(SmartLMSError):
    """Login failed. Deliberately does not say *why* (no username enumeration)."""

    def __init__(self, user_id: str) -> None:
        super().__init__("Invalid credentials", user_id=user_id)
        self.user_id = user_id


class UserAlreadyExistsError(SmartLMSError):
    """Registration attempted with a user id that is taken."""

    def __init__(self, user_id: str) -> None:
        super().__init__(f"User id {user_id!r} is already taken", user_id=user_id)
        self.user_id = user_id


class WaiverNotAllowedError(SmartLMSError):
    """A staff member tried to waive a fine above their authority."""

    def __init__(self, staff_id: str, amount: str, limit: str) -> None:
        super().__init__(
            f"{staff_id!r} may not waive {amount} (limit {limit})",
            staff_id=staff_id,
            amount=amount,
            limit=limit,
        )
        self.staff_id = staff_id
        self.amount = amount
        self.limit = limit


class ValidationError(SmartLMSError):
    """User-supplied input failed validation at a trust boundary."""

    def __init__(self, field: str, reason: str) -> None:
        super().__init__(f"Invalid {field}: {reason}", field=field, reason=reason)
        self.field = field
        self.reason = reason


class PersistenceError(SmartLMSError):
    """A storage operation failed. Wraps the driver-level exception."""

    def __init__(self, operation: str, cause: Exception | None = None) -> None:
        super().__init__(f"Storage operation failed: {operation}", operation=operation)
        self.operation = operation
        self.__cause__ = cause
