"""Recommend recent acquisitions."""

from __future__ import annotations

from smartlms.domain.book import Book
from smartlms.domain.user import Member
from smartlms.services.recommendations.base import RecommendationStrategy


class RecentAdditionsStrategy(RecommendationStrategy):
    """Newest titles, preferring the member's genres when they have any."""

    key = "recent"
    label = "New arrivals"
    explanation = "Recently added to the catalogue"

    def recommend(self, member: Member, books: list[Book], limit: int = 5) -> list[Book]:
        """Return the newest available titles."""
        candidates = self._candidates(member, books)
        favourites = {g.casefold() for g in member.favourite_genres}
        if favourites:
            preferred = [b for b in candidates if str(b.genre).casefold() in favourites]
            candidates = preferred or candidates
        candidates.sort(key=lambda b: b.created_at, reverse=True)
        return candidates[:limit]
