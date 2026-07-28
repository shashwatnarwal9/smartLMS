"""Abstract roots shared by every domain entity.

``Identifiable`` is the smallest possible interface: "this thing has an id".
``Entity`` builds on it with identity semantics — two entities are the same
entity when their ids match, regardless of their other attribute values. That
is the defining difference between an *entity* (identity) and a *value object*
(equality by value, e.g. ``Money``, ``ISBN``, ``DateRange``).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Identifiable(ABC):
    """Anything addressable by a stable string id."""

    @property
    @abstractmethod
    def id(self) -> str:
        """Stable unique identifier. Abstract *property*, not method."""


class Entity(Identifiable, ABC):
    """Domain object with identity-based equality.

    Cooperative ``__init__``: it accepts and forwards ``**kwargs`` so that
    subclasses participating in multiple inheritance (see ``Librarian``) can
    pass arguments up the MRO without any class needing to know the full
    chain. Everything here calls ``super().__init__(**kwargs)`` — never
    ``object.__init__(self)`` directly.
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)

    def __eq__(self, other: object) -> bool:
        """Value/identity equality."""
        if not isinstance(other, Entity):
            return NotImplemented
        return type(self) is type(other) and self.id == other.id

    def __hash__(self) -> int:
        """Hash consistent with __eq__."""
        return hash((type(self).__name__, self.id))

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"{type(self).__name__}(id={self.id!r})"
