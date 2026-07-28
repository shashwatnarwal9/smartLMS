"""Recommend from the member's favourite genres."""

from __future__ import annotations

from smartlms.domain.book import Book
from smartlms.domain.user import Member
from smartlms.services.recommendations.base import RecommendationStrategy


class GenreStrategy(RecommendationStrategy):
    """Books in genres this member has borrowed before, popular ones first."""

    key = "genre"
    label = "Matches your genres"
    explanation = "In a genre you have borrowed before"

    def recommend(self, member: Member, books: list[Book], limit: int = 5) -> list[Book]:
        """Return favourite-genre titles, most borrowed first."""
        favourites = {g.casefold() for g in member.favourite_genres}
        if not favourites:
            return []
        hits = [b for b in self._candidates(member, books) if str(b.genre).casefold() in favourites]
        hits.sort(key=lambda b: (b.borrow_count, b.rating), reverse=True)
        return hits[:limit]
