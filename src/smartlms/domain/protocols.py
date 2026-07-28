"""Structural interfaces (``typing.Protocol``) the domain depends on.

These are *ports*: the domain declares the shape it needs, and outer layers
supply objects that fit. Protocols are used instead of ABCs where the
collaborator should not have to inherit from us — a Flask flash-message
sink, a stdlib logger adapter, or a search strategy can satisfy these by
having the right methods (duck typing, verified statically by mypy).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from smartlms.domain.book import Book


@runtime_checkable
class SupportsNotification(Protocol):
    """Anything that can deliver a message to a user.

    An in-app store, an email gateway and a test spy all satisfy this without
    sharing a base class — which is exactly when a Protocol beats an ABC.
    """

    def notify(self, user_id: str, message: str, category: str = ...) -> None:
        """Deliver ``message`` to ``user_id``."""
        ...


class SupportsSearch(Protocol):
    """A search strategy: given a query and books, return the matches.

    Declared in the domain so ``Library`` can delegate to a search engine
    without importing the services layer (that would invert the dependency
    rule ``interfaces -> services -> domain``).
    """

    def search(self, query: str, books: list[Book]) -> list[Book]:
        """Return books matching ``query``."""
        ...
