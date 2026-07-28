"""Member statistics and badges."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime

from smartlms.domain.book import Book
from smartlms.domain.clock import Clock, SystemClock
from smartlms.domain.exceptions import UserNotFoundError
from smartlms.domain.fine import Money
from smartlms.domain.transaction import IssueTransaction, ReturnTransaction
from smartlms.domain.user import Member
from smartlms.persistence.repository import UnitOfWork
from smartlms.services.inventory import InventoryService

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Badge:
    """An award a member has earned."""

    key: str
    name: str
    icon: str
    description: str

    def __str__(self) -> str:
        """Human-readable description."""
        return f"{self.icon} {self.name}"


@dataclass(slots=True)
class LoanView:
    """A current loan, ready for display."""

    book: Book
    due_date: datetime
    is_overdue: bool
    days_remaining: int
    fine_if_returned_now: Money


@dataclass(slots=True)
class MemberStatistics:
    """Everything a member dashboard shows."""

    member: Member
    total_issued: int = 0
    total_returned: int = 0
    currently_borrowed: int = 0
    overdue_count: int = 0
    on_time_returns: int = 0
    fines_charged: Money = field(default_factory=Money.zero)
    fine_balance: Money = field(default_factory=Money.zero)
    most_read_genre: str | None = None
    favourite_genres: list[str] = field(default_factory=list)
    loans: list[LoanView] = field(default_factory=list)

    @property
    def on_time_rate(self) -> float:
        """Share of returns that were on time, 0.0-1.0."""
        return self.on_time_returns / self.total_returned if self.total_returned else 0.0


class MemberAnalytics:
    """Computes member statistics from the transaction ledger."""

    def __init__(
        self, uow: UnitOfWork, inventory: InventoryService, clock: Clock | None = None
    ) -> None:
        self._uow = uow
        self._inventory = inventory
        self._clock = clock or SystemClock()

    def statistics(self, member_id: str) -> MemberStatistics:
        """Build the dashboard figures for one member.

        Raises:
            UserNotFoundError: no such member.
        """
        member = self._uow.users.get(member_id)
        if not isinstance(member, Member):
            raise UserNotFoundError(member_id)

        transactions = self._uow.transactions.list_for_member(member_id)
        issues = [t for t in transactions if isinstance(t, IssueTransaction)]
        returns = [t for t in transactions if isinstance(t, ReturnTransaction)]

        fines = Money.zero()
        on_time = 0
        for txn in returns:
            fines = fines + txn.fine
            if txn.days_late == 0:
                on_time += 1

        now = self._clock.now()
        loans: list[LoanView] = []
        for loan in self._inventory.loans_for_member(member_id):
            book = self._uow.books.get(loan.book_id)
            if book is None:
                continue
            loans.append(
                LoanView(
                    book=book,
                    due_date=loan.due_date,
                    is_overdue=loan.is_overdue(now),
                    days_remaining=(loan.due_date.date() - now.date()).days,
                    fine_if_returned_now=self._inventory.current_fine(loan, now),
                )
            )

        genre_counts = self._genre_counts(issues)
        return MemberStatistics(
            member=member,
            total_issued=len(issues),
            total_returned=len(returns),
            currently_borrowed=len(loans),
            overdue_count=sum(1 for loan in loans if loan.is_overdue),
            on_time_returns=on_time,
            fines_charged=fines,
            fine_balance=member.fine_balance,
            most_read_genre=max(genre_counts, key=lambda g: genre_counts[g], default=None),
            favourite_genres=sorted(genre_counts, key=lambda g: genre_counts[g], reverse=True)[:3],
            loans=loans,
        )

    def _genre_counts(self, issues: list[IssueTransaction]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for txn in issues:
            book = self._uow.books.get(txn.book_id)
            if book is not None:
                counts[str(book.genre)] = counts.get(str(book.genre), 0) + 1
        return counts


class BadgeService:
    """Awards badges from a member's history.

    Each rule is a small method returning ``Badge | None``; ``for_member``
    simply collects the ones that fired, so adding a badge is adding a method
    to the tuple below.
    """

    def __init__(self, uow: UnitOfWork, analytics: MemberAnalytics) -> None:
        self._uow = uow
        self._analytics = analytics

    def for_member(self, member_id: str) -> list[Badge]:
        """Every badge this member has earned."""
        stats = self._analytics.statistics(member_id)
        issues = [
            t
            for t in self._uow.transactions.list_for_member(member_id, "Issue")
            if isinstance(t, IssueTransaction)
        ]
        rules = (
            self._bookworm(stats),
            self._weekend_reader(issues),
            self._punctual(stats),
            self._explorer(stats),
        )
        return [badge for badge in rules if badge is not None]

    @staticmethod
    def _bookworm(stats: MemberStatistics) -> Badge | None:
        if stats.total_issued >= 10:
            return Badge("bookworm", "Bookworm", "\N{BOOKS}", "Borrowed 10 or more books")
        if stats.total_issued >= 3:
            return Badge("reader", "Regular Reader", "\N{OPEN BOOK}", "Borrowed 3 or more books")
        return None

    @staticmethod
    def _weekend_reader(issues: list[IssueTransaction]) -> Badge | None:
        weekend = sum(1 for t in issues if t.occurred_at.weekday() >= 5)
        if weekend >= 3:
            return Badge(
                "weekend", "Weekend Reader", "\N{SUN BEHIND CLOUD}", "Three or more weekend borrows"
            )
        return None

    @staticmethod
    def _punctual(stats: MemberStatistics) -> Badge | None:
        if stats.total_returned >= 5 and stats.on_time_rate == 1.0:
            return Badge(
                "punctual", "On-Time Legend", "\N{ALARM CLOCK}", "Five or more returns, none late"
            )
        return None

    @staticmethod
    def _explorer(stats: MemberStatistics) -> Badge | None:
        if len(stats.favourite_genres) >= 3:
            return Badge(
                "explorer", "Genre Explorer", "\N{COMPASS}", "Read across three or more genres"
            )
        return None
