"""Injectable time source.

Domain code never calls ``datetime.now()`` directly — it asks a ``Clock``.
That single indirection makes overdue/fine logic testable: tests inject a
``FixedClock`` and move time forward instead of waiting 14 real days.

``Clock`` is a ``typing.Protocol`` (structural interface): anything with a
``now() -> datetime`` method satisfies it, no inheritance required. See
docs/CONCEPTS.md for when a Protocol beats an ABC.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol, runtime_checkable


@runtime_checkable
class Clock(Protocol):
    """Structural interface: any object with ``now() -> datetime``."""

    def now(self) -> datetime:
        """Return the current instant."""
        ...


class SystemClock:
    """Production clock backed by the real system time.

    Note it does NOT inherit from ``Clock`` — it satisfies the Protocol
    structurally (duck typing, checked statically by mypy).
    """

    def now(self) -> datetime:
        """Return the current instant."""
        return datetime.now()


class FixedClock:
    """Test clock frozen at a chosen instant; advance it explicitly."""

    def __init__(self, at: datetime) -> None:
        self._at = at

    def now(self) -> datetime:
        """Return the current instant."""
        return self._at

    def advance(self, **timedelta_kwargs: float) -> None:
        """Move time forward, e.g. ``clock.advance(days=15)``."""
        self._at += timedelta(**timedelta_kwargs)
