"""The recommendation strategy contract."""

from __future__ import annotations

from abc import ABC, abstractmethod

from smartlms.domain.book import Book
from smartlms.domain.user import Member


class RecommendationStrategy(ABC):
    """One way of choosing books to suggest to a member.

    The call site only ever needs ``recommend``; strategies are therefore
    interchangeable by duck typing, and the ABC exists to make the contract
    explicit and to fail loudly if a subclass forgets the method.
    """

    key: str = "base"
    label: str = "Base"
    #: Shown in the UI so a recommendation can explain itself.
    explanation: str = "Recommended for you"

    @abstractmethod
    def recommend(self, member: Member, books: list[Book], limit: int = 5) -> list[Book]:
        """Return up to ``limit`` books to suggest to ``member``."""

    @staticmethod
    def _candidates(member: Member, books: list[Book]) -> list[Book]:
        """Available titles the member has neither out nor already read."""
        seen = set(member.borrowed_books) | set(member.borrow_history)
        return [b for b in books if b.is_available() and b.id not in seen]

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"{type(self).__name__}(key={self.key!r})"
