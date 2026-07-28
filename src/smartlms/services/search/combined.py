"""Search across every field at once."""

from __future__ import annotations

from smartlms.domain.book import Book
from smartlms.services.search.author import AuthorSearch
from smartlms.services.search.base import SearchStrategy
from smartlms.services.search.genre import GenreSearch
from smartlms.services.search.isbn import IsbnSearch
from smartlms.services.search.title import TitleSearch


class CombinedSearch(SearchStrategy):
    """Runs the other strategies and merges their hits, best first.

    Composition over inheritance: this strategy *has* the others rather than
    inheriting from them. Ranking is by which field matched — a title hit
    beats an author hit beats a genre hit — and duplicates collapse because
    ``Book.__hash__`` is keyed on ISBN.
    """

    key = "all"
    label = "Everything"

    def __init__(self) -> None:
        self._ranked: tuple[SearchStrategy, ...] = (
            IsbnSearch(),
            TitleSearch(),
            AuthorSearch(),
            GenreSearch(),
        )

    def search(self, query: str, books: list[Book]) -> list[Book]:
        """Return books matching ``query`` in any field, de-duplicated."""
        seen: dict[Book, None] = {}
        for strategy in self._ranked:
            for book in strategy.search(query, books):
                seen.setdefault(book, None)  # dict keeps insertion order
        return list(seen)
