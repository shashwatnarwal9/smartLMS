"""Domain entity invariants."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from smartlms.domain.book import ISBN, Book, Genre
from smartlms.domain.exceptions import (
    BookUnavailableError,
    FineLimitExceededError,
    InvalidStateError,
    MemberLimitExceededError,
    ValidationError,
)
from smartlms.domain.fine import FinePolicy, Money
from smartlms.domain.request import BookRequest, RequestStatus
from smartlms.domain.transaction import (
    DateRange,
    IssueTransaction,
    RenewTransaction,
    ReservationTransaction,
    ReturnTransaction,
    TransactionStatus,
)
from smartlms.domain.user import BorrowingRecord, Member

NOW = datetime(2026, 3, 1, 9, 0)


# --- Book -------------------------------------------------------------------------------
def test_book_rejects_invalid_construction() -> None:
    with pytest.raises(InvalidStateError):
        Book("", "T", "A", ISBN("9780132350884"))
    with pytest.raises(InvalidStateError):
        Book("B1", "  ", "A", ISBN("9780132350884"))
    with pytest.raises(InvalidStateError):
        Book("B1", "T", "A", ISBN("9780132350884"), total_copies=-1)
    with pytest.raises(InvalidStateError):
        Book("B1", "T", "A", ISBN("9780132350884"), total_copies=1, available_copies=5)


def test_borrow_and_return_track_copies(books: list[Book]) -> None:
    book = books[1]  # 2 copies
    book.borrow()
    book.borrow()
    assert book.available_copies == 0 and book.borrow_count == 2
    with pytest.raises(BookUnavailableError) as info:
        book.borrow()
    assert info.value.book_id == "B002"
    book.return_copy()
    assert book.available_copies == 1
    book.return_copy()
    with pytest.raises(InvalidStateError):
        book.return_copy()  # already all on the shelf


def test_add_copies(books: list[Book]) -> None:
    book = books[0]
    book.add_copies(3)
    assert (book.total_copies, book.available_copies) == (4, 4)
    with pytest.raises(InvalidStateError):
        book.add_copies(0)


def test_rating_validation(books: list[Book]) -> None:
    books[0].rating = 4.5
    assert books[0].rating == 4.5
    with pytest.raises(InvalidStateError):
        books[0].rating = 6


def test_genre_parse_is_forgiving() -> None:
    assert Genre.parse("fiction") is Genre.FICTION
    assert Genre.parse("  PROGRAMMING ") is Genre.PROGRAMMING
    assert Genre.parse("nonsense") is Genre.OTHER
    assert Genre.parse(None) is Genre.OTHER


def test_isbn_accepts_isbn10_and_13() -> None:
    assert str(ISBN("0-306-40615-2")) == "0306406152"
    assert str(ISBN("978-0-306-40615-7")) == "9780306406157"
    assert ISBN.is_valid("043942089X")  # X check digit


# --- Money / FinePolicy ------------------------------------------------------------------
def test_money_rejects_negatives() -> None:
    with pytest.raises(InvalidStateError):
        Money.of(-1)
    with pytest.raises(InvalidStateError):
        Money.of(3) - Money.of(4)


def test_money_rounds_to_cents() -> None:
    assert str(Money.of("2.345")) == "$2.35"
    assert float(Money.of("2.50")) == 2.5


def test_fine_policy_caps_and_floors() -> None:
    policy = FinePolicy(daily_rate=Money.of(5), max_fine=Money.of(50))
    assert policy.for_days(0) == Money.zero()
    assert policy.for_days(-3) == Money.zero()
    assert policy.for_days(4) == Money.of(20)
    assert policy.for_days(100) == Money.of(50)  # capped


def test_fine_policy_rejects_cap_below_rate() -> None:
    with pytest.raises(InvalidStateError):
        FinePolicy(daily_rate=Money.of(10), max_fine=Money.of(5))


# --- BorrowingRecord ----------------------------------------------------------------------
def test_borrowing_record_lifecycle() -> None:
    record = BorrowingRecord()
    record.start_loan("B1", NOW + timedelta(days=14))
    assert "B1" in record and len(record) == 1
    with pytest.raises(InvalidStateError):
        record.start_loan("B1", NOW)  # already out
    record.extend_loan("B1", NOW + timedelta(days=21))
    assert record.due_date("B1") == NOW + timedelta(days=21)
    with pytest.raises(InvalidStateError):
        record.extend_loan("B1", NOW)  # renewal must move forward
    record.end_loan("B1")
    assert len(record) == 0 and record.history == ["B1"]
    with pytest.raises(InvalidStateError):
        record.end_loan("B1")


def test_defensive_copies(member: Member) -> None:
    member.borrowing_record.start_loan("B1", NOW)
    member.borrowed_books.append("B999")  # mutating the copy
    assert member.borrowed_books == ["B1"]
    member.favourite_genres.append("Nope")
    assert member.favourite_genres == []


# --- Member rules --------------------------------------------------------------------------
def test_member_borrow_limit(member: Member) -> None:
    for index in range(Member.MAX_BOOKS_ALLOWED):
        member.borrowing_record.start_loan(f"B{index}", NOW)
    assert not member.can_borrow()
    with pytest.raises(MemberLimitExceededError) as info:
        member.assert_can_borrow()
    assert info.value.limit == Member.MAX_BOOKS_ALLOWED


def test_member_fine_cutoff(member: Member) -> None:
    member.apply_fine(Member.BORROWING_FINE_CUTOFF)
    with pytest.raises(FineLimitExceededError):
        member.assert_can_borrow()


def test_user_field_validation(member: Member) -> None:
    with pytest.raises(ValidationError):
        member.name = "   "
    with pytest.raises(ValidationError):
        member.email = "not-an-email"
    with pytest.raises(ValidationError):
        member.password = "short"
    with pytest.raises(ValidationError):
        member.membership_type = "Gold"
    with pytest.raises(ValidationError):
        member.theme_preference = "neon"


# --- Transactions ---------------------------------------------------------------------------
def test_date_range() -> None:
    period = DateRange(NOW, NOW + timedelta(days=14))
    assert period.days == 14
    assert NOW + timedelta(days=3) in period
    assert "not a date" not in period
    assert period.is_expired_at(NOW + timedelta(days=15))
    assert period.extended_by(7).days == 21
    with pytest.raises(InvalidStateError):
        DateRange(NOW, NOW - timedelta(days=1))


def test_issue_then_return_charges_the_right_fine(books: list[Book], member: Member) -> None:
    book = books[0]
    issue = IssueTransaction.create("T1", book.id, member.id, now=NOW, loan_days=14)
    issue.execute(book, member)
    assert issue.due_date == NOW + timedelta(days=14)
    assert not issue.is_overdue(NOW + timedelta(days=14))
    assert issue.is_overdue(NOW + timedelta(days=15))

    returned_on = NOW + timedelta(days=20)  # six days late
    ret = ReturnTransaction.create("T2", issue, now=returned_on, policy=FinePolicy())
    ret.execute(book, member)
    assert ret.days_late == 6
    assert ret.fine == Money.of(30)
    assert member.fine_balance == Money.of(30)
    assert book.available_copies == 1


def test_renew_refuses_overdue_and_closed_loans(books: list[Book], member: Member) -> None:
    book = books[0]
    issue = IssueTransaction.create("T1", book.id, member.id, now=NOW)
    issue.execute(book, member)
    with pytest.raises(InvalidStateError, match="Overdue"):
        RenewTransaction.create("T2", issue, now=NOW + timedelta(days=30))
    issue.close(NOW + timedelta(days=2), Money.zero())
    with pytest.raises(InvalidStateError, match="returned"):
        RenewTransaction.create("T3", issue, now=NOW + timedelta(days=3))


def test_reservation_only_when_unavailable(books: list[Book], member: Member) -> None:
    book = books[0]  # one copy, available
    reservation = ReservationTransaction.create("R1", book.id, member.id, now=NOW)
    with pytest.raises(InvalidStateError, match="borrow instead"):
        reservation.execute(book, member)
    book.borrow()
    reservation.execute(book, member)
    assert reservation.status is TransactionStatus.COMPLETED
    assert not reservation.fulfilled
    reservation.fulfil()
    assert reservation.fulfilled


def test_transaction_cancel_rules(books: list[Book], member: Member) -> None:
    issue = IssueTransaction.create("T1", books[0].id, member.id, now=NOW)
    issue.cancel("changed my mind")
    assert issue.status is TransactionStatus.CANCELLED
    issue2 = IssueTransaction.create("T2", books[1].id, member.id, now=NOW)
    issue2.execute(books[1], member)
    with pytest.raises(InvalidStateError):
        issue2.cancel()


def test_unknown_transaction_type_is_rejected() -> None:
    from smartlms.domain.transaction import Transaction

    with pytest.raises(InvalidStateError, match="Unknown transaction type"):
        Transaction.from_row(
            {
                "transaction_id": "x",
                "book_id": "b",
                "user_id": "u",
                "transaction_type": "Teleport",
                "transaction_date": NOW.isoformat(),
            }
        )


# --- BookRequest ------------------------------------------------------------------------------
def test_request_state_machine() -> None:
    request = BookRequest("R1", "B1", "member1", NOW)
    assert request.is_pending
    request.approve("admin", NOW, "T1")
    assert request.status is RequestStatus.COMPLETED
    assert request.transaction_id == "T1"
    with pytest.raises(InvalidStateError, match="already"):
        request.reject("too late")


def test_request_rejection_records_a_reason() -> None:
    request = BookRequest("R2", "B1", "member1", NOW)
    request.reject("")
    assert request.status is RequestStatus.REJECTED
    assert request.rejection_reason == "No reason given"


def test_request_round_trip() -> None:
    request = BookRequest("R3", "B1", "member1", NOW)
    request.reject("out of stock")
    rebuilt = BookRequest.from_row(request.to_row())
    assert rebuilt.id == "R3"
    assert rebuilt.status is RequestStatus.REJECTED
    assert rebuilt.rejection_reason == "out of stock"
