"""Shared fixtures.

Every test runs against the in-memory adapter and a frozen clock, so the
suite is fast, order-independent and able to jump forward fifteen days
without waiting.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from smartlms import SmartLMS
from smartlms.config import Settings
from smartlms.domain.book import ISBN, Book, Genre
from smartlms.domain.clock import FixedClock
from smartlms.domain.user import HeadLibrarian, Librarian, Member

START = datetime(2026, 3, 1, 9, 0)

BOOK_FIXTURES = (
    ("B001", "1984", "George Orwell", "9780451524935", Genre.FICTION, 1949, 1),
    ("B002", "Clean Code", "Robert C. Martin", "9780132350884", Genre.PROGRAMMING, 2008, 2),
    ("B003", "Deep Learning", "Ian Goodfellow", "9780262337373", Genre.AI_ML, 2016, 3),
    ("B004", "Pride and Prejudice", "Jane Austen", "9780141439518", Genre.FICTION, 1813, 1),
)


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(START)


@pytest.fixture
def settings() -> Settings:
    return Settings(secret_key="test-secret", db_path=":memory:")


@pytest.fixture
def app(settings: Settings, clock: FixedClock) -> SmartLMS:
    return SmartLMS.in_memory(settings, clock=clock)


@pytest.fixture
def books() -> list[Book]:
    return [
        Book(
            book_id=book_id,
            title=title,
            author=author,
            isbn=ISBN(isbn),
            genre=genre,
            publication_year=year,
            total_copies=copies,
            created_at=START,
        )
        for book_id, title, author, isbn, genre, year, copies in BOOK_FIXTURES
    ]


@pytest.fixture
def library(app: SmartLMS, books: list[Book]) -> SmartLMS:
    """An app with books, one librarian and two members already enrolled."""
    for book in books:
        app.inventory.add_book(book)
    app.auth.register_librarian(
        "admin", "Ada Admin", "admin@example.com", "admin-pass-1", head=True
    )
    app.auth.register_member("member1", "John Doe", "john@example.com", "member-pass-1")
    app.auth.register_member("member2", "Jane Roe", "jane@example.com", "member-pass-2")
    return app


@pytest.fixture
def member(library: SmartLMS) -> Member:
    user = library.auth.get_user("member1")
    assert isinstance(user, Member)
    return user


@pytest.fixture
def librarian(library: SmartLMS) -> Librarian:
    user = library.auth.get_user("admin")
    assert isinstance(user, HeadLibrarian)
    return user


@pytest.fixture
def web_client(library: SmartLMS):
    """A Flask test client wired to the in-memory app."""
    from smartlms.interfaces.web import create_app

    flask_app = create_app(library, library.settings, TESTING=True)
    with flask_app.test_client() as client:
        yield client
