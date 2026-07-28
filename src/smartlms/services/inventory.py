"""Circulation: issuing, returning, renewing and reserving books."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from smartlms._internal.ids import new_id
from smartlms.domain.book import Book
from smartlms.domain.clock import Clock, SystemClock
from smartlms.domain.exceptions import (
    BookNotFoundError,
    InvalidStateError,
    PersistenceError,
    TransactionNotFoundError,
    UserNotFoundError,
)
from smartlms.domain.fine import FineCalculator, FinePolicy, Money
from smartlms.domain.protocols import SupportsNotification
from smartlms.domain.transaction import (
    IssueTransaction,
    RenewTransaction,
    ReservationTransaction,
    ReturnTransaction,
)
from smartlms.domain.user import Member
from smartlms.persistence.repository import UnitOfWork

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class OverdueItem:
    """One overdue loan with everything a report or reminder needs."""

    transaction: IssueTransaction
    member_id: str
    book_id: str
    days_overdue: int
    fine: Money


class InventoryService:
    """Runs the circulation desk.

    Composes a ``FineCalculator`` (whose policy can be swapped at runtime) and
    aggregates the ``UnitOfWork`` and ``Clock`` it is given. Every operation
    runs inside one unit of work, so a failure part-way through cannot leave a
    copy borrowed by nobody.
    """

    def __init__(
        self,
        uow: UnitOfWork,
        clock: Clock | None = None,
        fine_calculator: FineCalculator | None = None,
        loan_days: int = 14,
        renewal_days: int = 7,
        notifier: SupportsNotification | None = None,
    ) -> None:
        self._uow = uow
        self._clock = clock or SystemClock()
        self._fines = fine_calculator or FineCalculator()
        self._loan_days = loan_days
        self._renewal_days = renewal_days
        self._notifier = notifier

    @property
    def fine_calculator(self) -> FineCalculator:
        """The composed fine calculator."""
        return self._fines

    def set_fine_policy(self, policy: FinePolicy) -> None:
        """Swap the fine policy at runtime (e.g. an amnesty week)."""
        self._fines.set_policy(policy)

    def set_notifier(self, notifier: SupportsNotification) -> None:
        """Attach a notification sink (structural typing: any ``notify``)."""
        self._notifier = notifier

    # --- circulation ------------------------------------------------------------------
    def issue_book(self, book_id: str, member_id: str) -> IssueTransaction:
        """Lend a copy of ``book_id`` to ``member_id``.

        Raises:
            BookNotFoundError: no such book.
            UserNotFoundError: no such member.
            BookUnavailableError: every copy is out.
            MemberLimitExceededError: member at the borrowing limit.
            FineLimitExceededError: member owes too much.
        """
        book, member = self._load_pair(book_id, member_id)
        txn = IssueTransaction.create(
            new_id("ISS"), book.id, member.id, now=self._clock.now(), loan_days=self._loan_days
        )
        txn.execute(book, member)  # domain enforces the rules and raises
        with self._uow:
            self._uow.books.save(book)
            self._uow.users.save(member)
            self._uow.transactions.save(txn)
        logger.info("Issued %s to %s until %s", book.id, member.id, txn.due_date.date())
        self._notify(member.id, f"'{book.title}' is due back on {txn.due_date:%d %b %Y}.", "Info")
        return txn

    def return_book(self, book_id: str, member_id: str) -> ReturnTransaction:
        """Take a copy back and charge any fine.

        Raises:
            TransactionNotFoundError: the member has no open loan for it.
        """
        book, member = self._load_pair(book_id, member_id)
        issue = self._uow.transactions.find_open_issue(book.id, member.id)
        if issue is None:
            raise TransactionNotFoundError(f"open issue for {book_id}/{member_id}")
        now = self._clock.now()
        txn = ReturnTransaction.create(new_id("RET"), issue, now=now, policy=self._fines.policy)
        txn.execute(book, member)
        issue.close(returned_on=now, fine=txn.fine)
        with self._uow:
            self._uow.books.save(book)
            self._uow.users.save(member)
            self._uow.transactions.save(issue)
            self._uow.transactions.save(txn)
        logger.info("Returned %s from %s (fine %s)", book.id, member.id, txn.fine)
        if txn.fine:
            self._notify(
                member.id,
                f"Returned '{book.title}' {txn.days_late} day(s) late - fine {txn.fine}.",
                "Warning",
            )
        self._notify_reservation_holder(book)
        return txn

    def renew_book(self, book_id: str, member_id: str) -> RenewTransaction:
        """Extend an open loan.

        Raises:
            InvalidStateError: the loan is closed, overdue, or out of renewals.
        """
        book, member = self._load_pair(book_id, member_id)
        issue = self._uow.transactions.find_open_issue(book.id, member.id)
        if issue is None:
            raise TransactionNotFoundError(f"open issue for {book_id}/{member_id}")
        if self.renewals_used(issue.id) >= RenewTransaction.MAX_RENEWALS:
            raise InvalidStateError(
                f"This loan has already been renewed {RenewTransaction.MAX_RENEWALS} times",
                book_id=book.id,
            )
        txn = RenewTransaction.create(
            new_id("REN"), issue, now=self._clock.now(), extension_days=self._renewal_days
        )
        txn.execute(book, member)
        issue.renew_to(txn.new_due_date)
        with self._uow:
            self._uow.users.save(member)
            self._uow.transactions.save(issue)
            self._uow.transactions.save(txn)
        logger.info("Renewed %s for %s to %s", book.id, member.id, txn.new_due_date.date())
        return txn

    def reserve_book(self, book_id: str, member_id: str) -> ReservationTransaction:
        """Queue for a title whose copies are all out.

        Raises:
            InvalidStateError: copies are available, or the member already has
                one, or they already hold a reservation for it.
        """
        book, member = self._load_pair(book_id, member_id)
        if any(r.book_id == book.id for r in self.reservations_for_member(member.id)):
            raise InvalidStateError("You already reserved this title", book_id=book.id)
        txn = ReservationTransaction.create(
            new_id("RES"), book.id, member.id, now=self._clock.now()
        )
        txn.execute(book, member)
        with self._uow:
            self._uow.transactions.save(txn)
        logger.info("Reserved %s for %s", book.id, member.id)
        return txn

    def renewals_used(self, issue_transaction_id: str) -> int:
        """How many times a given loan has been renewed."""
        return sum(
            1
            for txn in self._uow.transactions.list_by_type("Renew")
            if isinstance(txn, RenewTransaction)
            and txn.issue_transaction_id == issue_transaction_id
        )

    def reservations_for_member(self, member_id: str) -> list[ReservationTransaction]:
        """A member's outstanding (unfulfilled) reservations."""
        return [
            txn
            for txn in self._uow.transactions.list_for_member(member_id, "Reservation")
            if isinstance(txn, ReservationTransaction) and not txn.fulfilled
        ]

    def reservations_for_book(self, book_id: str) -> list[ReservationTransaction]:
        """Outstanding reservations for a title, oldest first."""
        queue = [
            txn
            for txn in self._uow.transactions.list_by_type("Reservation")
            if isinstance(txn, ReservationTransaction)
            and txn.book_id == book_id
            and not txn.fulfilled
        ]
        return sorted(queue, key=lambda t: t.occurred_at)

    # --- catalogue --------------------------------------------------------------------
    def add_book(self, book: Book) -> None:
        """Add or replace a catalogue entry."""
        with self._uow:
            self._uow.books.save(book)
        logger.info("Saved book %s", book.id)

    def delete_book(self, book_id: str) -> None:
        """Remove a title.

        Raises:
            BookNotFoundError: no such book.
            InvalidStateError: the title has circulation history, which the
                foreign keys (rightly) refuse to orphan.
        """
        if self._uow.books.get(book_id) is None:
            raise BookNotFoundError(book_id)
        if any(t.book_id == book_id for t in self._uow.transactions.list_all()):
            raise InvalidStateError(
                "This title has circulation history and cannot be deleted",
                book_id=book_id,
            )
        try:
            with self._uow:
                self._uow.books.delete(book_id)
        except PersistenceError as exc:  # foreign key refused the delete
            raise InvalidStateError(
                "This title is referenced by other records", book_id=book_id
            ) from exc
        logger.info("Deleted book %s", book_id)

    def get_book(self, book_id: str) -> Book:
        """Load a book.

        Raises:
            BookNotFoundError: no such book.
        """
        book = self._uow.books.get(book_id)
        if book is None:
            raise BookNotFoundError(book_id)
        return book

    def list_books(self) -> list[Book]:
        """The whole catalogue, shelf-ordered."""
        return self._uow.books.list_all()

    def attach_pdf(self, book_id: str, pdf_path: str) -> None:
        """Record the stored PDF for a title."""
        with self._uow:
            if not self._uow.books.set_pdf_path(book_id, pdf_path):
                raise BookNotFoundError(book_id)

    # --- queries ------------------------------------------------------------------------
    def overdue_items(self, member_id: str | None = None) -> list[OverdueItem]:
        """Every loan past its due date, newest first."""
        now = self._clock.now()
        items: list[OverdueItem] = []
        for issue in self._uow.transactions.list_open_issues(member_id):
            if not issue.is_overdue(now):
                continue
            days = self._fines.days_overdue(issue.due_date, now)
            items.append(
                OverdueItem(
                    transaction=issue,
                    member_id=issue.member_id,
                    book_id=issue.book_id,
                    days_overdue=days,
                    fine=self._fines.policy.for_days(days),
                )
            )
        return items

    def loans_for_member(self, member_id: str) -> list[IssueTransaction]:
        """A member's open loans."""
        return self._uow.transactions.list_open_issues(member_id)

    def due_soon(self, member_id: str, within_days: int = 3) -> list[IssueTransaction]:
        """Open loans due within ``within_days`` days."""
        now = self._clock.now()
        return [
            loan
            for loan in self.loans_for_member(member_id)
            if 0 <= (loan.due_date.date() - now.date()).days <= within_days
        ]

    def current_fine(self, issue: IssueTransaction, as_of: datetime | None = None) -> Money:
        """What this loan would cost if returned now."""
        moment = as_of or self._clock.now()
        return self._fines.fine_for(issue.due_date, moment)

    # --- internals --------------------------------------------------------------------
    def _load_pair(self, book_id: str, member_id: str) -> tuple[Book, Member]:
        book = self._uow.books.get(book_id)
        if book is None:
            raise BookNotFoundError(book_id)
        user = self._uow.users.get(member_id)
        if not isinstance(user, Member):
            raise UserNotFoundError(member_id)
        return book, user

    def _notify(self, user_id: str, message: str, category: str) -> None:
        if self._notifier is not None:
            self._notifier.notify(user_id, message, category)

    def _notify_reservation_holder(self, book: Book) -> None:
        """Tell the first person in the queue that a copy came back."""
        queue = self.reservations_for_book(book.id)
        if not queue:
            return
        reservation = queue[0]
        reservation.fulfil()
        with self._uow:
            self._uow.transactions.save(reservation)
        self._notify(
            reservation.member_id, f"'{book.title}' you reserved is now available.", "Info"
        )
