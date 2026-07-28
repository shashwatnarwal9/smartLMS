"""The search engine: a swappable strategy behind one method."""

from __future__ import annotations

import logging

from smartlms.domain.book import Book
from smartlms.services.search.author import AuthorSearch
from smartlms.services.search.base import SearchStrategy
from smartlms.services.search.combined import CombinedSearch
from smartlms.services.search.genre import GenreSearch
from smartlms.services.search.isbn import IsbnSearch
from smartlms.services.search.title import TitleSearch

logger = logging.getLogger(__name__)


class SearchEngine:
    """Delegates to whichever :class:`SearchStrategy` is currently set.

    Satisfies the domain's ``SupportsSearch`` protocol structurally, so
    ``Library`` can delegate to it without importing this module.
    """

    def __init__(self, strategy: SearchStrategy | None = None) -> None:
        self._strategies: dict[str, SearchStrategy] = {
            s.key: s
            for s in (CombinedSearch(), TitleSearch(), AuthorSearch(), GenreSearch(), IsbnSearch())
        }
        self._strategy = strategy or self._strategies["all"]

    @property
    def strategy(self) -> SearchStrategy:
        """The strategy currently in use."""
        return self._strategy

    @property
    def available(self) -> dict[str, str]:
        """``key -> label`` for every registered strategy (for menus)."""
        return {key: s.label for key, s in self._strategies.items()}

    def set_strategy(self, strategy: SearchStrategy | str) -> None:
        """Swap the strategy at runtime, by object or by key.

        Dynamic composition: the collaborator changes after construction and
        every caller keeps working, because they only ever call ``search``.
        """
        if isinstance(strategy, str):
            chosen = self._strategies.get(strategy)
            if chosen is None:
                raise KeyError(f"Unknown search strategy {strategy!r}")
            self._strategy = chosen
        else:
            self._strategy = strategy
            self._strategies.setdefault(strategy.key, strategy)

    def search(self, query: str, books: list[Book]) -> list[Book]:
        """Search ``books`` with the current strategy."""
        return self._strategy.search(query, books)

    def search_with(self, key: str, query: str, books: list[Book]) -> list[Book]:
        """One-off search with a named strategy, leaving the current one alone."""
        strategy = self._strategies.get(key)
        if strategy is None:
            logger.warning("Unknown search strategy %r, falling back to combined", key)
            strategy = self._strategies["all"]
        return strategy.search(query, books)

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"SearchEngine(strategy={self._strategy!r})"
