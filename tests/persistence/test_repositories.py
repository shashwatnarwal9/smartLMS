"""Both adapters must behave identically — the point of having a port."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from smartlms.domain.book import ISBN, Book, Genre
from smartlms.domain.request import BookRequest, RequestStatus
from smartlms.domain.transaction import IssueTransaction, ReturnTransaction
from smartlms.domain.user import HeadLibrarian, Librarian, Member
from smartlms.persistence.memory import MemoryUnitOfWork
from smartlms.persistence.repository import UnitOfWork
from smartlms.persistence.sqlite import SCHEMA_VERSION, Database, SQLiteUnitOfWork

NOW = datetime(2026, 3, 1, 9, 0)


@pytest.fixture(params=["memory", "sqlite"])
def uow(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[UnitOfWork]:
    """The same tests, run against both adapters."""
    if request.param == "memory":
        yield MemoryUnitOfWork()
        return
    database = Database(tmp_path / "test.db")
    try:
        yield SQLiteUnitOfWork(database)
    finally:
        database.close()


ISBNS = {"B001": "9780451524935", "B002": "9780132350884", "B003": "9780306406157"}


def a_book(book_id: str = "B001") -> Book:
    return Book(
        book_id=book_id,
        title="1984",
        author="George Orwell",
        isbn=ISBN(ISBNS[book_id]),
        genre=Genre.FICTION,
        publication_year=1949,
        total_copies=2,
        created_at=NOW,
    )


def a_member(user_id: str = "member1") -> Member:
    member = Member(user_id=user_id, name="John Doe", email="john@example.com", created_at=NOW)
    member.password = "member-pass-1"
    return member


def test_book_round_trip(uow: UnitOfWork) -> None:
    book = a_book()
    with uow:
        uow.books.save(book)
    loaded = uow.books.get("B001")
    assert loaded is not None
    assert (loaded.title, loaded.genre, loaded.total_copies) == ("1984", Genre.FICTION, 2)
    assert uow.books.find_by_isbn("9780451524935") == book
    assert uow.books.exists("B001") and not uow.books.exists("nope")
    assert [b.id for b in uow.books.list_all()] == ["B001"]


def test_book_update_and_delete(uow: UnitOfWork) -> None:
    book = a_book()
    with uow:
        uow.books.save(book)
    book.borrow()
    with uow:
        uow.books.save(book)
    reloaded = uow.books.get("B001")
    assert reloaded is not None and reloaded.available_copies == 1
    with uow:
        assert uow.books.delete("B001")
    assert uow.books.get("B001") is None


def test_pdf_path_survives_a_plain_save(uow: UnitOfWork) -> None:
    with uow:
        uow.books.save(a_book())
        assert uow.books.set_pdf_path("B001", "uploads/pdfs/B001_x.pdf")
    with uow:
        uow.books.save(a_book())  # a fresh object with no pdf_path
    loaded = uow.books.get("B001")
    assert loaded is not None and loaded.pdf_path == "uploads/pdfs/B001_x.pdf"


def test_user_subclasses_round_trip(uow: UnitOfWork) -> None:
    member = a_member()
    member.borrowing_record.start_loan("B001", NOW)
    librarian = Librarian("lib", "Lib Rarian", "lib@example.com", employee_id="E1")
    librarian.password = "librarian-pass"
    head = HeadLibrarian("boss", "Big Boss", "boss@example.com")
    head.password = "boss-pass-abc"
    with uow:
        for user in (member, librarian, head):
            uow.users.save(user)

    loaded_member = uow.users.get("member1")
    assert isinstance(loaded_member, Member)
    assert loaded_member.borrowed_books == ["B001"]
    assert loaded_member.verify_password("member-pass-1")
    assert type(uow.users.get("lib")) is Librarian
    assert type(uow.users.get("boss")) is HeadLibrarian
    assert {u.id for u in uow.users.list_members()} == {"member1"}
    assert len(uow.users.list_by_role("Librarian")) == 1


def test_transaction_subclasses_round_trip(uow: UnitOfWork) -> None:
    with uow:
        uow.books.save(a_book())
        uow.users.save(a_member())
    issue = IssueTransaction.create("ISS-1", "B001", "member1", now=NOW)
    with uow:
        uow.transactions.save(issue)
    assert isinstance(uow.transactions.get("ISS-1"), IssueTransaction)
    assert uow.transactions.find_open_issue("B001", "member1") is not None
    assert len(uow.transactions.list_open_issues()) == 1

    ret = ReturnTransaction.create("RET-1", issue, now=NOW)
    issue.close(NOW, ret.fine)
    with uow:
        uow.transactions.save(issue)
        uow.transactions.save(ret)
    assert uow.transactions.find_open_issue("B001", "member1") is None
    assert [t.transaction_type for t in uow.transactions.list_for_member("member1")] == [
        "Return",
        "Issue",
    ] or [t.transaction_type for t in uow.transactions.list_for_member("member1")] == [
        "Issue",
        "Return",
    ]
    assert len(uow.transactions.list_by_type("Return")) == 1


def test_request_round_trip(uow: UnitOfWork) -> None:
    with uow:
        uow.books.save(a_book())
        uow.users.save(a_member())
        uow.requests.save(BookRequest("REQ-1", "B001", "member1", NOW))
    assert len(uow.requests.list_by_status(RequestStatus.PENDING)) == 1
    request = uow.requests.get("REQ-1")
    assert request is not None
    request.reject("no")
    with uow:
        uow.requests.save(request)
    assert uow.requests.list_by_status(RequestStatus.PENDING) == []
    assert len(uow.requests.list_for_member("member1", RequestStatus.REJECTED)) == 1
    with uow:
        assert uow.requests.delete("REQ-1")


def test_notifications(uow: UnitOfWork) -> None:
    with uow:
        uow.users.save(a_member())
        uow.notifications.add("member1", "hello", "Info", NOW)
        uow.notifications.add("member1", "later", "Warning", NOW)
    assert len(uow.notifications.list_for_user("member1", unread_only=True)) == 2
    with uow:
        uow.notifications.mark_read("member1")
    assert uow.notifications.list_for_user("member1", unread_only=True) == []
    with uow:
        uow.notifications.clear("member1")
    assert uow.notifications.list_for_user("member1") == []


def test_rollback_discards_partial_work(uow: UnitOfWork) -> None:
    with uow:
        uow.books.save(a_book())
    with pytest.raises(RuntimeError), uow:
        uow.books.save(a_book("B002"))
        raise RuntimeError("boom")
    assert uow.books.get("B002") is None
    assert uow.books.get("B001") is not None


def test_sqlite_schema_is_versioned(tmp_path: Path) -> None:
    database = Database(tmp_path / "versioned.db")
    try:
        row = database.query_one("SELECT version FROM schema_version")
        assert row is not None and row["version"] == SCHEMA_VERSION
        assert database.migrate() == SCHEMA_VERSION  # idempotent
    finally:
        database.close()


def test_sqlite_enforces_foreign_keys(tmp_path: Path) -> None:
    from smartlms.domain.exceptions import PersistenceError

    database = Database(tmp_path / "fk.db")
    uow = SQLiteUnitOfWork(database)
    try:
        with pytest.raises(PersistenceError), uow:
            uow.transactions.save(IssueTransaction.create("X", "ghost", "nobody", now=NOW))
    finally:
        database.close()


def test_legacy_database_is_migrated_in_place(tmp_path: Path) -> None:
    """A pre-refactor database keeps working, with loans and passwords intact."""
    import hashlib

    path = tmp_path / "legacy.db"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE users (user_id TEXT PRIMARY KEY, name TEXT, email TEXT, password TEXT,
                            role TEXT, data TEXT, created_at TEXT);
        CREATE TABLE books (book_id TEXT PRIMARY KEY, title TEXT, author TEXT, isbn TEXT UNIQUE,
                            genre TEXT, publication_year INTEGER, total_copies INTEGER,
                            available_copies INTEGER, description TEXT, borrow_count INTEGER,
                            rating REAL, created_at TEXT);
        CREATE TABLE transactions (transaction_id TEXT PRIMARY KEY, book_id TEXT, user_id TEXT,
                                   transaction_type TEXT, transaction_date TEXT, status TEXT,
                                   data TEXT);
        CREATE TABLE requests (request_id TEXT PRIMARY KEY, book_id TEXT, user_id TEXT,
                               request_date TEXT, status TEXT, approval_date TEXT,
                               approved_by TEXT, rejection_reason TEXT, transaction_id TEXT,
                               data TEXT);
        """
    )
    legacy_hash = hashlib.sha256(b"pass123").hexdigest()
    connection.execute(
        "INSERT INTO users VALUES (?,?,?,?,?,?,?)",
        (
            "member1",
            "John Doe",
            "john@example.com",
            legacy_hash,
            "Member",
            json.dumps(
                {
                    "user_id": "member1",
                    "name": "John Doe",
                    "email": "john@example.com",
                    "password": legacy_hash,
                    "role": "Member",
                    "membership_type": "Standard",
                    "borrowed_books": ["B001"],
                    "borrow_history": ["B001"],
                    "favorite_genres": ["Fiction"],
                }
            ),
            NOW.isoformat(),
        ),
    )
    connection.execute(
        "INSERT INTO books VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            "B001",
            "1984",
            "George Orwell",
            "9780451524935",
            "Fiction",
            1949,
            3,
            2,
            "d",
            1,
            0.0,
            NOW.isoformat(),
        ),
    )
    connection.execute(
        "INSERT INTO transactions VALUES (?,?,?,?,?,?,?)",
        (
            "ISS_1",
            "B001",
            "member1",
            "Issue",
            NOW.isoformat(),
            "Completed",
            json.dumps(
                {"due_date": "2026-03-15T00:00:00", "return_date": None, "fine_amount": 0.0}
            ),
        ),
    )
    connection.commit()
    connection.close()

    database = Database(path)
    uow = SQLiteUnitOfWork(database)
    try:
        member = uow.users.get("member1")
        assert isinstance(member, Member)
        assert member.verify_password("pass123")  # nobody is locked out
        assert member.password_needs_rehash()  # but it is flagged for upgrade
        assert member.borrowed_books == ["B001"]  # loan recovered
        assert member.borrowing_record.due_date("B001") == datetime(
            2026, 3, 15
        )  # with its due date
        assert member.favourite_genres == ["Fiction"]

        book = uow.books.get("B001")
        assert book is not None and book.available_copies == 2
        loan = uow.transactions.find_open_issue("B001", "member1")
        assert loan is not None and loan.due_date == datetime(2026, 3, 15)
        assert database.migrate() == SCHEMA_VERSION  # re-running is safe
    finally:
        database.close()
