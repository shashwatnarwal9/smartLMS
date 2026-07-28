"""Search by author."""

from __future__ import annotations

from smartlms.domain.book import Book
from smartlms.services.search.base import SearchStrategy


class AuthorSearch(SearchStrategy):
    """Substring match on the author name."""

    key = "author"
    label = "Author"

    def search(self, query: str, books: list[Book]) -> list[Book]:
        """Return books whose author contains ``query``."""
        needle = self._fold(query)
        if not needle:
            return []
        return sorted(b for b in books if needle in self._fold(b.author))
