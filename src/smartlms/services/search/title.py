"""Search by title."""

from __future__ import annotations

from smartlms.domain.book import Book
from smartlms.services.search.base import SearchStrategy


class TitleSearch(SearchStrategy):
    """Substring match on the title, best (leftmost) matches first."""

    key = "title"
    label = "Title"

    def search(self, query: str, books: list[Book]) -> list[Book]:
        """Return books whose title contains ``query``."""
        needle = self._fold(query)
        if not needle:
            return []
        hits = [b for b in books if needle in self._fold(b.title)]
        return sorted(hits, key=lambda b: (self._fold(b.title).index(needle), b.title))
