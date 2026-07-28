"""The search strategy contract."""

from __future__ import annotations

from abc import ABC, abstractmethod

from smartlms.domain.book import Book


class SearchStrategy(ABC):
    """One way of matching books against a query string.

    Each concrete strategy lives in its own module so adding "search by year"
    means adding a file, not editing a 200-line ``if`` ladder.
    """

    #: Short key used by the UI and the engine registry.
    key: str = "base"
    #: Human label for menus.
    label: str = "Base"

    @abstractmethod
    def search(self, query: str, books: list[Book]) -> list[Book]:
        """Return the books from ``books`` that match ``query``."""

    @staticmethod
    def _fold(text: str) -> str:
        """Case/whitespace-insensitive form used by every strategy."""
        return text.strip().casefold()

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"{type(self).__name__}(key={self.key!r})"
