"""Blend several strategies into one ranked list."""

from __future__ import annotations

from smartlms.domain.book import Book
from smartlms.domain.user import Member
from smartlms.services.recommendations.base import RecommendationStrategy


class HybridStrategy(RecommendationStrategy):
    """Weighted merge of other strategies.

    Composition again: it holds ``(strategy, weight)`` pairs and never
    inherits from any of them, so a new strategy joins the blend by being
    passed in — no edit to this class.
    """

    key = "hybrid"
    label = "Best mix"
    explanation = "Blended from several signals"

    def __init__(self, weighted: list[tuple[RecommendationStrategy, float]]) -> None:
        self._weighted = weighted

    @property
    def parts(self) -> list[tuple[RecommendationStrategy, float]]:
        """The strategies and weights making up the blend."""
        return list(self._weighted)

    def recommend(self, member: Member, books: list[Book], limit: int = 5) -> list[Book]:
        """Return the highest-scoring books across all component strategies."""
        scores: dict[Book, float] = {}
        for strategy, weight in self._weighted:
            picks = strategy.recommend(member, books, limit)
            for rank, book in enumerate(picks):
                # Earlier positions in a strategy's own list score higher.
                scores[book] = scores.get(book, 0.0) + weight * (len(picks) - rank)
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0].title))
        return [book for book, _ in ranked][:limit]
