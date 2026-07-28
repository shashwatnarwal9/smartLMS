"""Search by ISBN."""

from __future__ import annotations

from smartlms.domain.book import ISBN, Book
from smartlms.services.search.base import SearchStrategy


class IsbnSearch(SearchStrategy):
    """Exact ISBN match, ignoring hyphens and spacing."""

    key = "isbn"
    label = "ISBN"

    def search(self, query: str, books: list[Book]) -> list[Book]:
        """Return the book with this ISBN, if any."""
        normalised = ISBN.normalise(query)
        if not normalised:
            return []
        return [b for b in books if str(b.isbn) == normalised]
