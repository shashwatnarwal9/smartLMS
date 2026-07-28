"""The recommendation engine: strategies, swappable at runtime."""

from __future__ import annotations

import logging

from smartlms.domain.book import Book
from smartlms.domain.clock import Clock, SystemClock
from smartlms.domain.exceptions import UserNotFoundError
from smartlms.domain.user import Member
from smartlms.persistence.repository import UnitOfWork
from smartlms.services.recommendations.base import RecommendationStrategy
from smartlms.services.recommendations.collaborative import CollaborativeStrategy
from smartlms.services.recommendations.genre import GenreStrategy
from smartlms.services.recommendations.hybrid import HybridStrategy
from smartlms.services.recommendations.popularity import PopularityStrategy
from smartlms.services.recommendations.recent import RecentAdditionsStrategy

logger = logging.getLogger(__name__)


class RecommendationEngine:
    """Picks books for a member using the currently selected strategy."""

    def __init__(self, uow: UnitOfWork, clock: Clock | None = None) -> None:
        self._uow = uow
        self._clock = clock or SystemClock()
        genre = GenreStrategy()
        popularity = PopularityStrategy(uow.transactions, self._clock)
        recent = RecentAdditionsStrategy()
        collaborative = CollaborativeStrategy(uow.users)
        hybrid = HybridStrategy(
            [(genre, 4.0), (popularity, 3.0), (recent, 2.0), (collaborative, 1.0)]
        )
        self._strategies: dict[str, RecommendationStrategy] = {
            s.key: s for s in (hybrid, genre, popularity, recent, collaborative)
        }
        self._strategy: RecommendationStrategy = hybrid

    @property
    def strategy(self) -> RecommendationStrategy:
        """The strategy currently in use."""
        return self._strategy

    @property
    def available(self) -> dict[str, str]:
        """``key -> label`` for the UI."""
        return {key: s.label for key, s in self._strategies.items()}

    def register(self, strategy: RecommendationStrategy) -> None:
        """Add a strategy (used by the optional torch recommender)."""
        self._strategies[strategy.key] = strategy
        logger.info("Registered recommendation strategy %r", strategy.key)

    def set_strategy(self, strategy: RecommendationStrategy | str) -> None:
        """Swap the active strategy mid-flight, by object or key."""
        if isinstance(strategy, str):
            chosen = self._strategies.get(strategy)
            if chosen is None:
                raise KeyError(f"Unknown recommendation strategy {strategy!r}")
            self._strategy = chosen
        else:
            self.register(strategy)
            self._strategy = strategy

    def recommend(
        self, member: Member, books: list[Book] | None = None, limit: int = 10
    ) -> list[Book]:
        """Recommend up to ``limit`` books for ``member``."""
        catalogue = books if books is not None else self._uow.books.list_all()
        return self._strategy.recommend(member, catalogue, limit)

    def recommend_for(
        self, member_id: str, strategy: str | None = None, limit: int = 10
    ) -> list[Book]:
        """Recommend for a member id, optionally with a one-off strategy.

        Raises:
            UserNotFoundError: no such member.
        """
        user = self._uow.users.get(member_id)
        if not isinstance(user, Member):
            raise UserNotFoundError(member_id)
        chosen = self._strategies.get(strategy or "", self._strategy)
        return chosen.recommend(user, self._uow.books.list_all(), limit)

    def explain(self, book: Book, member: Member) -> str:
        """Say why a book was suggested, in words a member understands."""
        reasons: list[str] = []
        if str(book.genre) in member.favourite_genres:
            reasons.append(f"you have borrowed {book.genre} before")
        if book.borrow_count > 10:
            reasons.append("popular with other members")
        if book.rating >= 4.0:
            reasons.append(f"rated {book.rating:.1f}/5")
        return "; ".join(reasons) or self._strategy.explanation

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"RecommendationEngine(strategy={self._strategy!r})"
