"""Recommend what everyone else is borrowing."""

from __future__ import annotations

from datetime import timedelta

from smartlms.domain.book import Book
from smartlms.domain.clock import Clock, SystemClock
from smartlms.domain.user import Member
from smartlms.persistence.repository import TransactionRepository
from smartlms.services.recommendations.base import RecommendationStrategy


class PopularityStrategy(RecommendationStrategy):
    """Most-issued titles of the last N days, then all-time borrow count.

    Aggregates a ``TransactionRepository`` (the port, not the SQLite class)
    and a ``Clock``, so "the last 30 days" is testable.
    """

    key = "popularity"
    label = "Popular right now"
    explanation = "Popular with other members"

    def __init__(
        self,
        transactions: TransactionRepository,
        clock: Clock | None = None,
        window_days: int = 30,
    ) -> None:
        self._transactions = transactions
        self._clock = clock or SystemClock()
        self._window_days = window_days

    def recommend(self, member: Member, books: list[Book], limit: int = 5) -> list[Book]:
        """Return the most-issued available titles."""
        cutoff = self._clock.now() - timedelta(days=self._window_days)
        recent: dict[str, int] = {}
        for txn in self._transactions.list_by_type("Issue"):
            if txn.occurred_at >= cutoff:
                recent[txn.book_id] = recent.get(txn.book_id, 0) + 1
        candidates = self._candidates(member, books)
        candidates.sort(key=lambda b: (recent.get(b.id, 0), b.borrow_count, b.rating), reverse=True)
        return candidates[:limit]
