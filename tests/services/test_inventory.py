"""Circulation, end to end, on the in-memory store with a frozen clock."""

from __future__ import annotations

import pytest

from smartlms import SmartLMS
from smartlms.domain.clock import FixedClock
from smartlms.domain.exceptions import (
    BookNotFoundError,
    BookUnavailableError,
    InvalidStateError,
    MemberLimitExceededError,
    TransactionNotFoundError,
    UserNotFoundError,
)
from smartlms.domain.fine import FinePolicy, Money
from smartlms.domain.user import Member


def test_issue_overdue_return_fine(library: SmartLMS, clock: FixedClock) -> None:
    """The integration path the audit called out: issue -> overdue -> return -> fine."""
    issue = library.inventory.issue_book("B001", "member1")
    assert issue.due_date.date() == clock.now().date().replace(day=15)

    member = library.auth.get_user("member1")
    assert isinstance(member, Member)
    assert member.borrowed_books == ["B001"]
    assert library.inventory.get_book("B001").available_copies == 0
    assert library.inventory.overdue_items() == []

    clock.advance(days=20)  # six days past the 14-day loan
    overdue = library.inventory.overdue_items()
    assert len(overdue) == 1
    assert overdue[0].days_overdue == 6
    assert overdue[0].fine == Money.of(30)

    ret = library.inventory.return_book("B001", "member1")
    assert ret.fine == Money.of(30)
    assert library.inventory.get_book("B001").available_copies == 1
    member = library.auth.get_user("member1")
    assert isinstance(member, Member)
    assert member.fine_balance == Money.of(30)
    assert member.borrowed_books == []
    assert library.inventory.overdue_items() == []


def test_returning_on_the_due_date_is_free(library: SmartLMS, clock: FixedClock) -> None:
    library.inventory.issue_book("B001", "member1")
    clock.advance(days=14)
    assert library.inventory.return_book("B001", "member1").fine == Money.zero()


def test_second_borrower_is_refused_when_no_copies(library: SmartLMS) -> None:
    library.inventory.issue_book("B001", "member1")
    with pytest.raises(BookUnavailableError):
        library.inventory.issue_book("B001", "member2")


def test_unknown_ids_raise_specific_errors(library: SmartLMS) -> None:
    with pytest.raises(BookNotFoundError):
        library.inventory.issue_book("nope", "member1")
    with pytest.raises(UserNotFoundError):
        library.inventory.issue_book("B001", "ghost")
    with pytest.raises(TransactionNotFoundError):
        library.inventory.return_book("B001", "member1")  # nothing on loan


def test_member_limit_is_enforced_by_the_service(library: SmartLMS) -> None:
    for book_id in ("B001", "B002", "B003", "B004"):
        library.inventory.issue_book(book_id, "member1")
    Member.MAX_BOOKS_ALLOWED = 4  # policy is a class variable
    try:
        with pytest.raises(MemberLimitExceededError):
            library.inventory.add_book(library.inventory.get_book("B002"))
            library.inventory.issue_book("B002", "member1")
    finally:
        Member.MAX_BOOKS_ALLOWED = 5


def test_renewal_extends_and_is_capped(library: SmartLMS, clock: FixedClock) -> None:
    issue = library.inventory.issue_book("B002", "member1")
    first = library.inventory.renew_book("B002", "member1")
    assert first.new_due_date == issue.due_date.replace(day=22)
    library.inventory.renew_book("B002", "member1")
    with pytest.raises(InvalidStateError, match="already been renewed"):
        library.inventory.renew_book("B002", "member1")


def test_reservation_notifies_the_next_member(library: SmartLMS) -> None:
    library.inventory.issue_book("B001", "member1")  # last copy
    library.inventory.reserve_book("B001", "member2")
    with pytest.raises(InvalidStateError, match="already reserved"):
        library.inventory.reserve_book("B001", "member2")

    library.inventory.return_book("B001", "member1")
    messages = [n.message for n in library.notifications.stored("member2")]
    assert any("reserved" in message for message in messages)
    assert library.inventory.reservations_for_member("member2") == []


def test_fine_policy_swap_changes_new_fines(library: SmartLMS, clock: FixedClock) -> None:
    library.inventory.set_fine_policy(FinePolicy(daily_rate=Money.of(1), max_fine=Money.of(4)))
    library.inventory.issue_book("B001", "member1")
    clock.advance(days=20)
    assert library.inventory.return_book("B001", "member1").fine == Money.of(4)


def test_delete_book_refuses_titles_with_history(library: SmartLMS) -> None:
    library.inventory.issue_book("B001", "member1")
    with pytest.raises(InvalidStateError, match="circulation history"):
        library.inventory.delete_book("B001")
    library.inventory.delete_book("B004")  # untouched title
    with pytest.raises(BookNotFoundError):
        library.inventory.get_book("B004")


def test_due_soon_and_current_fine(library: SmartLMS, clock: FixedClock) -> None:
    issue = library.inventory.issue_book("B002", "member1")
    assert library.inventory.due_soon("member1") == []
    clock.advance(days=12)
    assert [t.id for t in library.inventory.due_soon("member1")] == [issue.id]
    clock.advance(days=5)
    assert library.inventory.current_fine(issue) == Money.of(15)


def test_unit_of_work_rolls_back_on_failure(library: SmartLMS, monkeypatch) -> None:
    """A failure mid-operation must not leave a copy borrowed by nobody."""
    original_save = library.uow.transactions.save

    def explode(entity: object) -> None:
        raise RuntimeError("database went away")

    monkeypatch.setattr(library.uow.transactions, "save", explode)
    with pytest.raises(RuntimeError):
        library.inventory.issue_book("B001", "member1")
    monkeypatch.setattr(library.uow.transactions, "save", original_save)

    assert library.inventory.get_book("B001").available_copies == 1
    member = library.auth.get_user("member1")
    assert isinstance(member, Member)
    assert member.borrowed_books == []
