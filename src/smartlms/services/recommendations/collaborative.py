"""Recommend from readers with similar history."""

from __future__ import annotations

from smartlms.domain.book import Book
from smartlms.domain.user import Member
from smartlms.persistence.repository import UserRepository
from smartlms.services.recommendations.base import RecommendationStrategy


class CollaborativeStrategy(RecommendationStrategy):
    """Jaccard similarity over borrowing history.

    For each other member, similarity = shared titles / combined titles;
    their unread titles are then scored by that similarity.
    """

    key = "collaborative"
    label = "Readers like you"
    explanation = "Members with similar taste borrowed this"

    #: Below this similarity two members are treated as unrelated.
    SIMILARITY_FLOOR = 0.1

    def __init__(self, users: UserRepository) -> None:
        self._users = users

    def recommend(self, member: Member, books: list[Book], limit: int = 5) -> list[Book]:
        """Return titles that similar members borrowed and this one has not."""
        mine = set(member.borrow_history)
        if not mine:
            return []
        scores: dict[str, float] = {}
        for other in self._users.list_members():
            if other.id == member.id:
                continue
            theirs = set(other.borrow_history)
            union = mine | theirs
            if not union:
                continue
            similarity = len(mine & theirs) / len(union)
            if similarity < self.SIMILARITY_FLOOR:
                continue
            for book_id in theirs - mine:
                scores[book_id] = scores.get(book_id, 0.0) + similarity
        by_id = {b.id: b for b in self._candidates(member, books)}
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        return [by_id[book_id] for book_id, _ in ranked if book_id in by_id][:limit]
