"""Book requests: members ask, librarians approve."""

from __future__ import annotations

import logging

from smartlms._internal.ids import new_id
from smartlms.domain.book import Book
from smartlms.domain.clock import Clock, SystemClock
from smartlms.domain.exceptions import (
    BookNotFoundError,
    InvalidStateError,
    RequestNotFoundError,
    UserNotFoundError,
)
from smartlms.domain.request import BookRequest, RequestStatus
from smartlms.domain.user import Member
from smartlms.persistence.repository import UnitOfWork
from smartlms.services.inventory import InventoryService

logger = logging.getLogger(__name__)


class RequestService:
    """Handles the request queue between members and librarians."""

    def __init__(
        self,
        uow: UnitOfWork,
        inventory: InventoryService,
        clock: Clock | None = None,
    ) -> None:
        self._uow = uow
        self._inventory = inventory
        self._clock = clock or SystemClock()

    def create(self, book_id: str, member_id: str) -> BookRequest:
        """Raise a request for a book.

        Raises:
            BookNotFoundError: no such book.
            UserNotFoundError: no such member.
            InvalidStateError: duplicate request, or the member already has it.
        """
        book = self._uow.books.get(book_id)
        if book is None:
            raise BookNotFoundError(book_id)
        member = self._uow.users.get(member_id)
        if not isinstance(member, Member):
            raise UserNotFoundError(member_id)
        if book_id in member.borrowing_record:
            raise InvalidStateError("You already have this book on loan", book_id=book_id)
        pending = self._uow.requests.list_for_member(member_id, RequestStatus.PENDING)
        if any(r.book_id == book_id for r in pending):
            raise InvalidStateError("You already requested this book", book_id=book_id)
        request = BookRequest(
            request_id=new_id("REQ"),
            book_id=book_id,
            member_id=member_id,
            requested_at=self._clock.now(),
        )
        with self._uow:
            self._uow.requests.save(request)
        logger.info("Request %s raised for %s by %s", request.id, book_id, member_id)
        return request

    def approve(self, request_id: str, approver_id: str) -> BookRequest:
        """Approve a request and issue the book.

        The issue happens first: if it fails (no copies, member at limit) the
        request stays pending and the caller sees the specific domain error,
        instead of an approved request with no book behind it.
        """
        request = self._require(request_id)
        transaction = self._inventory.issue_book(request.book_id, request.member_id)
        request.approve(approver_id, self._clock.now(), transaction.id)
        with self._uow:
            self._uow.requests.save(request)
        logger.info("Request %s approved by %s", request_id, approver_id)
        return request

    def reject(self, request_id: str, reason: str = "") -> BookRequest:
        """Turn down a request."""
        request = self._require(request_id)
        request.reject(reason)
        with self._uow:
            self._uow.requests.save(request)
        logger.info("Request %s rejected", request_id)
        return request

    def cancel(self, request_id: str, member_id: str) -> BookRequest:
        """Let a member withdraw their own request."""
        request = self._require(request_id)
        if request.member_id != member_id:
            raise InvalidStateError("You can only cancel your own requests")
        request.cancel()
        with self._uow:
            self._uow.requests.save(request)
        return request

    def pending(self) -> list[BookRequest]:
        """Every request awaiting a decision."""
        return self._uow.requests.list_by_status(RequestStatus.PENDING)

    def list_all(self, status: RequestStatus | None = None) -> list[BookRequest]:
        """Requests, optionally filtered by status."""
        return self._uow.requests.list_by_status(status)

    def for_member(self, member_id: str) -> list[BookRequest]:
        """One member's requests."""
        return self._uow.requests.list_for_member(member_id)

    def with_books(self, requests: list[BookRequest]) -> list[tuple[BookRequest, Book | None]]:
        """Pair each request with its book, for display."""
        return [(r, self._uow.books.get(r.book_id)) for r in requests]

    def _require(self, request_id: str) -> BookRequest:
        request = self._uow.requests.get(request_id)
        if request is None:
            raise RequestNotFoundError(request_id)
        return request
