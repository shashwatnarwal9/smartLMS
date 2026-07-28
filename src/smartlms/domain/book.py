"""Book entity, ISBN value object, and Genre enum."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from functools import total_ordering
from typing import Any, TypeVar

from smartlms.domain.base import Entity
from smartlms.domain.exceptions import InvalidISBNError, InvalidStateError

BookT = TypeVar("BookT", bound="Book")


class Genre(str, Enum):
    """Book categories.

    Subclasses ``str`` so a ``Genre`` is usable anywhere a string is (SQL
    parameters, Jinja templates) while still being a closed, typo-proof set.
    """

    PROGRAMMING = "Programming"
    COMPUTER_SCIENCE = "Computer Science"
    AI_ML = "AI/ML"
    WEB_DEVELOPMENT = "Web Development"
    DATABASE = "Database"
    FICTION = "Fiction"
    FANTASY = "Fantasy"
    ENERGY_INFRASTRUCTURE = "Energy Infrastructure"
    OTHER = "Other"

    @classmethod
    def parse(cls, value: str | None) -> Genre:
        """Coerce free text to a Genre, falling back to ``OTHER``.

        Alternative constructor: keeps every "unknown genre from the database"
        branch in one place instead of scattered ``try/except ValueError``.
        """
        if not value:
            return cls.OTHER
        for member in cls:
            if member.value.casefold() == value.strip().casefold():
                return member
        return cls.OTHER

    def __str__(self) -> str:
        """Human-readable description."""
        return self.value


@dataclass(frozen=True, slots=True)
class ISBN:
    """An ISBN-10 or ISBN-13, validated on construction.

    Value object: two ISBNs with the same digits are the same ISBN, so
    equality is by value and instances are immutable and hashable.

    ``slots=True`` removes the per-instance ``__dict__``. Every Book owns one
    and a catalogue holds thousands, so the memory saving is real; the cost is
    that no code can monkey-patch extra attributes onto an ISBN — which is
    exactly the guarantee a value object wants.
    """

    digits: str

    def __post_init__(self) -> None:
        """Validate and normalise after dataclass construction."""
        normalised = self.normalise(self.digits)
        if not self.is_valid(normalised):
            raise InvalidISBNError(self.digits, "must be 10 or 13 digits with a valid check digit")
        object.__setattr__(self, "digits", normalised)

    # --- static helpers: no self, no cls, pure functions ---------------------------
    @staticmethod
    def normalise(raw: str) -> str:
        """Strip hyphens/spaces and upper-case any trailing ``x`` check digit."""
        return "".join(ch for ch in str(raw) if ch.isalnum()).upper()

    @staticmethod
    def is_valid(normalised: str) -> bool:
        """Verify length and the ISBN-10/13 checksum.

        A ``@staticmethod`` because it answers a question about a *string*,
        not about any particular ISBN instance — it must be callable before an
        instance can exist (``__post_init__`` uses it).
        """
        if len(normalised) == 10:
            total = 0
            for index, char in enumerate(normalised):
                if char == "X" and index == 9:
                    value = 10
                elif char.isdigit():
                    value = int(char)
                else:
                    return False
                total += value * (10 - index)
            return total % 11 == 0
        if len(normalised) == 13:
            if not normalised.isdigit():
                return False
            total = sum(
                int(char) * (1 if index % 2 == 0 else 3) for index, char in enumerate(normalised)
            )
            return total % 10 == 0
        return False

    def __str__(self) -> str:
        """Human-readable description."""
        return self.digits


@total_ordering
class Book(Entity):
    """A catalogue title and its copies.

    Composition: a Book *owns* its ``ISBN`` — the ISBN has no life of its own
    outside the book that carries it.

    Equality/hash are keyed on the ISBN (the real-world identity of a title),
    which is what makes ``book in library``, ``set(books)`` and dict keys work.
    Ordering (via ``functools.total_ordering``) is by title, so ``sorted(books)``
    produces a shelf listing from a single ``__lt__``.
    """

    #: Class variable: the borrowing limit is a property of the *library's
    #: policy*, shared by every Book object, not per-instance state.
    MAX_COPIES = 999

    #: Class variable mutated by ``__init__`` — a live count of Book objects
    #: created this process. Shared deliberately: it answers "how many titles
    #: has this run constructed?", a question about the class, not an instance.
    total_books_created = 0

    def __init__(
        self,
        book_id: str,
        title: str,
        author: str,
        isbn: ISBN,
        genre: Genre = Genre.OTHER,
        publication_year: int = 0,
        total_copies: int = 1,
        available_copies: int | None = None,
        description: str = "",
        borrow_count: int = 0,
        rating: float = 0.0,
        created_at: datetime | None = None,
        pdf_path: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)  # cooperative: forwards up the MRO
        if not book_id.strip():
            raise InvalidStateError("Book id cannot be blank")
        if not title.strip():
            raise InvalidStateError("Book title cannot be blank", book_id=book_id)
        if total_copies < 0 or total_copies > self.MAX_COPIES:
            raise InvalidStateError(
                f"total_copies must be 0..{self.MAX_COPIES}, got {total_copies}",
                book_id=book_id,
            )
        self._book_id = book_id.strip()
        self._title = title.strip()
        self._author = author.strip()
        self._isbn = isbn
        self._genre = genre
        self._publication_year = publication_year
        self._total_copies = total_copies
        self._available_copies = total_copies if available_copies is None else available_copies
        if not 0 <= self._available_copies <= total_copies:
            raise InvalidStateError(
                f"available_copies {self._available_copies} outside 0..{total_copies}",
                book_id=book_id,
            )
        self._description = description
        self._borrow_count = borrow_count
        self._rating = rating
        self._created_at = created_at or datetime(2024, 1, 1)
        self.pdf_path = pdf_path
        type(self).total_books_created += 1

    # --- alternative constructors --------------------------------------------------
    @classmethod
    def from_row(cls: type[BookT], row: Mapping[str, Any]) -> BookT:
        """Build a Book from a database row / dict.

        The single place that knows the storage shape. The ``BookT``
        type variable makes a subclass call return that subclass — the
        pre-3.11 spelling of ``typing.Self`` (see docs/DECISIONS.md).
        """
        created = row.get("created_at")
        return cls(
            book_id=str(row["book_id"]),
            title=str(row["title"]),
            author=str(row["author"] or ""),
            isbn=ISBN(str(row["isbn"])),
            genre=Genre.parse(row.get("genre")),
            publication_year=int(row.get("publication_year") or 0),
            total_copies=int(row.get("total_copies") or 1),
            available_copies=(
                int(row["available_copies"]) if row.get("available_copies") is not None else None
            ),
            description=str(row.get("description") or ""),
            borrow_count=int(row.get("borrow_count") or 0),
            rating=float(row.get("rating") or 0.0),
            created_at=(
                datetime.fromisoformat(created) if isinstance(created, str) else (created or None)
            ),
            pdf_path=row.get("pdf_path"),
        )

    def to_row(self) -> dict[str, Any]:
        """Flatten to the storage shape (inverse of :meth:`from_row`)."""
        return {
            "book_id": self._book_id,
            "title": self._title,
            "author": self._author,
            "isbn": str(self._isbn),
            "genre": self._genre.value,
            "publication_year": self._publication_year,
            "total_copies": self._total_copies,
            "available_copies": self._available_copies,
            "description": self._description,
            "borrow_count": self._borrow_count,
            "rating": self._rating,
            "created_at": self._created_at.isoformat(),
            "pdf_path": self.pdf_path,
        }

    # --- public read-only surface ---------------------------------------------------
    @property
    def id(self) -> str:
        """The id."""
        return self._book_id

    @property
    def book_id(self) -> str:
        """The book id."""
        return self._book_id

    @property
    def title(self) -> str:
        """The title."""
        return self._title

    @property
    def author(self) -> str:
        """The author."""
        return self._author

    @property
    def isbn(self) -> ISBN:
        """The isbn."""
        return self._isbn

    @property
    def genre(self) -> Genre:
        """The genre."""
        return self._genre

    @property
    def publication_year(self) -> int:
        """The publication year."""
        return self._publication_year

    @property
    def description(self) -> str:
        """The description."""
        return self._description

    @property
    def borrow_count(self) -> int:
        """The borrow count."""
        return self._borrow_count

    @property
    def created_at(self) -> datetime:
        """The created at."""
        return self._created_at

    @property
    def total_copies(self) -> int:
        """The total copies."""
        return self._total_copies

    @property
    def rating(self) -> float:
        """The rating."""
        return self._rating

    @rating.setter
    def rating(self, value: float) -> None:
        """Validating setter: ratings live on a 0-5 scale, always."""
        if not 0.0 <= value <= 5.0:
            raise InvalidStateError(f"Rating must be 0..5, got {value}", book_id=self.id)
        self._rating = value

    @property
    def available_copies(self) -> int:
        """The available copies."""
        return self._available_copies

    @available_copies.setter
    def available_copies(self, value: int) -> None:
        """Validating setter — the invariant that keeps the shelf honest."""
        if value < 0:
            raise InvalidStateError(
                f"available_copies cannot be negative ({value})", book_id=self.id
            )
        if value > self._total_copies:
            raise InvalidStateError(
                f"available_copies {value} exceeds total_copies {self._total_copies}",
                book_id=self.id,
            )
        self._available_copies = value

    # --- behaviour -------------------------------------------------------------------
    def is_available(self) -> bool:
        """True when at least one copy is on the shelf."""
        return self._available_copies > 0

    def borrow(self) -> None:
        """Take one copy off the shelf.

        Raises:
            BookUnavailableError: when no copies are available.
        """
        from smartlms.domain.exceptions import BookUnavailableError

        if not self.is_available():
            raise BookUnavailableError(self.id, self._title)
        self.available_copies = self._available_copies - 1  # via validating setter
        self._borrow_count += 1

    def return_copy(self) -> None:
        """Put one copy back on the shelf."""
        if self._available_copies >= self._total_copies:
            raise InvalidStateError("All copies are already on the shelf", book_id=self.id)
        self.available_copies = self._available_copies + 1

    def add_copies(self, count: int) -> None:
        """Acquire ``count`` further copies of this title."""
        if count <= 0:
            raise InvalidStateError(f"Copy count must be positive, got {count}")
        self._total_copies += count
        self._available_copies += count

    # --- polymorphic operators --------------------------------------------------------
    def __eq__(self, other: object) -> bool:
        """Value/identity equality."""
        if not isinstance(other, Book):
            return NotImplemented
        return self._isbn == other._isbn

    def __hash__(self) -> int:
        """Hash consistent with __eq__."""
        return hash(self._isbn)

    def __lt__(self, other: object) -> bool:
        """Ordering comparison."""
        if not isinstance(other, Book):
            return NotImplemented
        return self._title.casefold() < other._title.casefold()

    def __str__(self) -> str:
        """Human-readable description."""
        return f"{self._title} by {self._author}"

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return (
            f"Book(book_id={self._book_id!r}, title={self._title!r}, "
            f"isbn={str(self._isbn)!r}, {self._available_copies}/{self._total_copies} available)"
        )
