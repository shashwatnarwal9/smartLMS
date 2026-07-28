"""Money value object and fine policy.

``Money`` demonstrates operator overloading where it genuinely pays off:
fines add, compare and hash like numbers while staying a distinct type, so
``Money(5) + 3`` is a loud ``TypeError`` instead of a silent unit bug.

``FinePolicy`` demonstrates *private* (``__double``) attributes: its rate and
cap are invariant-critical — nothing, including subclasses, may poke them
after construction. Python enforces this only by name mangling
(``_FinePolicy__daily_rate``), which exists to prevent accidental override
collisions in subclasses, not as a security barrier (see tests/domain/test_fine.py).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from functools import total_ordering
from typing import Any

from smartlms.domain.exceptions import InvalidStateError


@total_ordering
@dataclass(frozen=True, slots=True)
class Money:
    """An amount of currency, in dollars, exact (Decimal, never float).

    ``slots=True``: a library computes thousands of fine amounts per report;
    slots drop the per-instance ``__dict__`` (~50% smaller objects, faster
    attribute access) at the cost of not allowing ad-hoc attributes — the
    right trade for a tiny immutable value object created in bulk.
    """

    amount: Decimal

    def __post_init__(self) -> None:
        # Normalise to cents; reject negative money at the door.
        """Validate and normalise after dataclass construction."""
        try:
            quantised = (
                self.amount if isinstance(self.amount, Decimal) else Decimal(str(self.amount))
            )
            # ROUND_HALF_UP explicitly: Decimal defaults to banker's rounding,
            # which surprises people reading a fine of $2.345 as $2.34.
            quantised = quantised.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        except (InvalidOperation, ValueError) as exc:
            raise InvalidStateError(f"Not a money amount: {self.amount!r}") from exc
        if quantised < 0:
            raise InvalidStateError(f"Money cannot be negative: {quantised}")
        object.__setattr__(self, "amount", quantised)  # frozen dataclass write

    # --- alternative constructors -------------------------------------------------
    @classmethod
    def of(cls, value: float | int | str | Decimal) -> Money:
        """Build from any numeric-ish value: ``Money.of(5)``, ``Money.of("2.50")``."""
        return cls(Decimal(str(value)))

    @classmethod
    def zero(cls) -> Money:
        """Zero."""
        return cls(Decimal("0.00"))

    # --- operator overloading -----------------------------------------------------
    def __add__(self, other: object) -> Money:
        """Add two values of this type."""
        if not isinstance(other, Money):
            return NotImplemented
        return Money(self.amount + other.amount)

    def __sub__(self, other: object) -> Money:
        """Subtract two values of this type."""
        if not isinstance(other, Money):
            return NotImplemented
        return Money(self.amount - other.amount)  # __post_init__ rejects negatives

    def __lt__(self, other: object) -> bool:
        """Ordering comparison."""
        if not isinstance(other, Money):
            return NotImplemented
        return self.amount < other.amount

    # __eq__ and __hash__ come from the frozen dataclass; total_ordering fills
    # in <=, >, >= from __lt__ + __eq__.

    def __bool__(self) -> bool:
        """Truthiness of this value."""
        return self.amount != 0

    def __str__(self) -> str:
        """Human-readable description."""
        return f"${self.amount:.2f}"

    def __float__(self) -> float:
        """Numeric conversion."""
        return float(self.amount)


class FinePolicy:
    """How overdue days translate into money.

    The rate and cap are name-mangled private: a subclass defining its own
    ``__daily_rate`` gets ``_Subclass__daily_rate`` and cannot accidentally
    clobber this class's invariant state.
    """

    DEFAULT_DAILY_RATE = Decimal("5.00")
    DEFAULT_MAX_FINE = Decimal("500.00")

    def __init__(
        self,
        daily_rate: Money | None = None,
        max_fine: Money | None = None,
    ) -> None:
        self.__daily_rate = daily_rate if daily_rate is not None else Money(self.DEFAULT_DAILY_RATE)
        self.__max_fine = max_fine if max_fine is not None else Money(self.DEFAULT_MAX_FINE)
        if not self.__max_fine >= self.__daily_rate:
            raise InvalidStateError(
                f"Max fine {self.__max_fine} below daily rate {self.__daily_rate}"
            )

    @property
    def daily_rate(self) -> Money:
        """Read-only: mutate by constructing a new policy, not by assignment."""
        return self.__daily_rate

    @property
    def max_fine(self) -> Money:
        """The max fine."""
        return self.__max_fine

    def for_days(self, days_overdue: int) -> Money:
        """Fine for a number of whole days overdue, capped at ``max_fine``."""
        if days_overdue <= 0:
            return Money.zero()
        uncapped = Money(self.__daily_rate.amount * days_overdue)
        return min(uncapped, self.__max_fine)  # Money.__lt__ makes min() work

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"FinePolicy(daily_rate={self.__daily_rate}, max_fine={self.__max_fine})"


class FineCalculator:
    """Computes fines by *composing* a swappable ``FinePolicy``.

    Dynamic composition: ``set_policy`` swaps the collaborator after
    construction (e.g. a fine-amnesty week), without touching this class.
    """

    def __init__(self, policy: FinePolicy | None = None) -> None:
        self._policy = policy or FinePolicy()

    @property
    def policy(self) -> FinePolicy:
        """The policy."""
        return self._policy

    def set_policy(self, policy: FinePolicy) -> None:
        """Swap the fine policy at runtime."""
        self._policy = policy

    def fine_for(self, due: datetime, returned_on: datetime) -> Money:
        """Fine owed for a book due at ``due`` and handed back at ``returned_on``."""
        days_overdue = (returned_on.date() - due.date()).days
        return self._policy.for_days(days_overdue)

    def days_overdue(self, due: datetime, as_of: datetime) -> int:
        """Whole days past due as of ``as_of`` (0 when not overdue)."""
        return max(0, (as_of.date() - due.date()).days)

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"FineCalculator(policy={self._policy!r})"


def _money_min_demo() -> Any:  # pragma: no cover - documentation aid
    """Why ``min()`` works on Money: total_ordering + __lt__. Kept for docs."""
    return min(Money.of(3), Money.of(7))
