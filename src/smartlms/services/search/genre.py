"""Search by genre."""

from __future__ import annotations

from smartlms.domain.book import Book, Genre
from smartlms.services.search.base import SearchStrategy


class GenreSearch(SearchStrategy):
    """Exact genre match, tolerant of free-text spelling."""

    key = "genre"
    label = "Genre"

    def search(self, query: str, books: list[Book]) -> list[Book]:
        """Return books in the genre named by ``query``."""
        if not query.strip():
            return []
        wanted = Genre.parse(query)
        if wanted is Genre.OTHER and self._fold(query) != self._fold(Genre.OTHER.value):
            return []
        return sorted(b for b in books if b.genre is wanted)
