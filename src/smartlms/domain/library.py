"""The Library aggregate — containment, delegation and single-dispatch.

``Library`` is where the container dunders earn their keep: the catalogue is a
collection, so it should behave like one. ``len(library)``, ``book in library``,
``for book in library`` and ``library["B001"]`` all work, which means every
stdlib function that speaks the sequence protocol (``sorted``, ``any``,
``max``…) works on it for free.

Relationships modelled here:

* **Aggregation** — the library holds ``Member`` and ``Book`` objects that
  exist independently of it (delete the library object, the members remain).
* **Composition/delegation** — it *has-a* search engine and forwards
  ``search()`` to it rather than inheriting from it. A library is not a kind
  of search engine.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import singledispatchmethod

from smartlms.domain.book import Book, Genre
from smartlms.domain.exceptions import BookNotFoundError, UserNotFoundError
from smartlms.domain.protocols import SupportsSearch
from smartlms.domain.user import Member, User


class Library:
    """An in-memory catalogue of books plus its membership roll."""

    def __init__(
        self,
        name: str = "SmartLMS Library",
        books: list[Book] | None = None,
        members: list[Member] | None = None,
        search_engine: SupportsSearch | None = None,
    ) -> None:
        self._name = name
        self._books: dict[str, Book] = {book.id: book for book in books or []}
        self._members: dict[str, Member] = {m.id: m for m in members or []}
        self._search_engine = search_engine

    @property
    def name(self) -> str:
        """The name."""
        return self._name

    @property
    def books(self) -> list[Book]:
        """The books."""
        return list(self._books.values())

    @property
    def members(self) -> list[Member]:
        """The members."""
        return list(self._members.values())

    # --- single dispatch on argument type ---------------------------------------------
    @singledispatchmethod
    def add(self, item: object) -> None:
        """Add a book or a member to the library.

        ``functools.singledispatchmethod`` picks the implementation from the
        *runtime type* of the first argument. This is the closest Python gets
        to C++/Java overloading, and the difference matters: Python has no
        compile-time overload resolution because names are looked up at
        runtime and a later ``def add`` would simply replace an earlier one.
        Dispatch is explicit and registered, not implicit and static.
        """
        raise TypeError(f"Cannot add {type(item).__name__} to a Library")

    @add.register
    def _(self, item: Book) -> None:
        """."""
        self._books[item.id] = item

    @add.register
    def _(self, item: Member) -> None:
        """."""
        self._members[item.id] = item

    # --- container protocol -------------------------------------------------------------
    def __len__(self) -> int:
        """Number of distinct titles."""
        return len(self._books)

    def __iter__(self) -> Iterator[Book]:
        """Iterate titles in shelf order (Book.__lt__ sorts by title)."""
        return iter(sorted(self._books.values()))

    def __contains__(self, item: object) -> bool:
        """``book in library``, ``"B001" in library`` and ISBN both work."""
        if isinstance(item, Book):
            return item.id in self._books or any(b == item for b in self._books.values())
        if isinstance(item, str):
            return item in self._books or any(str(b.isbn) == item for b in self._books.values())
        return False

    def __getitem__(self, key: str | int) -> Book:
        """``library["B001"]`` by id, ``library[0]`` by shelf position."""
        if isinstance(key, int):
            return sorted(self._books.values())[key]
        try:
            return self._books[key]
        except KeyError:
            raise BookNotFoundError(key) from None

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return (
            f"Library(name={self._name!r}, titles={len(self._books)}, members={len(self._members)})"
        )

    # --- membership -----------------------------------------------------------------------
    def member(self, member_id: str) -> Member:
        """Look up a member.

        Raises:
            UserNotFoundError: when no such member is enrolled.
        """
        try:
            return self._members[member_id]
        except KeyError:
            raise UserNotFoundError(member_id) from None

    def enrol(self, user: User) -> None:
        """Add a member (staff are not enrolled as borrowers)."""
        if isinstance(user, Member):
            self._members[user.id] = user

    # --- delegation -----------------------------------------------------------------------
    def set_search_engine(self, engine: SupportsSearch) -> None:
        """Swap the search implementation at runtime (dynamic composition)."""
        self._search_engine = engine

    def search(self, query: str) -> list[Book]:
        """Delegate to the composed search engine.

        Falls back to a plain title/author substring scan when no engine has
        been supplied, so the aggregate is useful on its own.
        """
        books = list(self._books.values())
        if self._search_engine is not None:
            return self._search_engine.search(query, books)
        needle = query.casefold()
        return [b for b in books if needle in b.title.casefold() or needle in b.author.casefold()]

    def available(self) -> list[Book]:
        """Titles with at least one copy on the shelf."""
        return [book for book in self if book.is_available()]

    def by_genre(self, genre: Genre) -> list[Book]:
        """By genre."""
        return [book for book in self if book.genre is genre]
