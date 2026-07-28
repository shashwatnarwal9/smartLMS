"""Notifications: stored messages plus ones derived from the loan state."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from smartlms.domain.clock import Clock, SystemClock
from smartlms.domain.fine import Money
from smartlms.persistence.repository import UnitOfWork
from smartlms.services.inventory import InventoryService

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Notification:
    """One message for one user."""

    message: str
    category: str
    created_at: datetime
    is_read: bool = False

    def __str__(self) -> str:
        """Human-readable description."""
        return f"[{self.category}] {self.message}"


@dataclass(frozen=True, slots=True)
class OverdueLoanLine:
    """One overdue book on a member's account."""

    book_id: str
    title: str
    days_overdue: int
    fine: Money


@dataclass(frozen=True, slots=True)
class OverdueMemberSummary:
    """A member's overdue books and the total they owe."""

    member_id: str
    member_name: str
    email: str
    lines: list[OverdueLoanLine]
    total_fine: Money

    @property
    def count(self) -> int:
        """How many books this member has overdue."""
        return len(self.lines)


class NotificationService:
    """Stores notifications and derives the time-sensitive ones.

    Satisfies the ``SupportsNotification`` protocol (it has ``notify``), so
    ``InventoryService`` can push messages to it without importing this class
    — structural typing keeps the two services decoupled.

    Notifications are now persisted. They used to live in a plain list on the
    manager object, so every restart lost them and the desktop and web apps
    each had their own set.
    """

    def __init__(
        self,
        uow: UnitOfWork,
        inventory: InventoryService | None = None,
        clock: Clock | None = None,
        due_soon_days: int = 3,
    ) -> None:
        self._uow = uow
        self._inventory = inventory
        self._clock = clock or SystemClock()
        self._due_soon_days = due_soon_days

    def set_inventory(self, inventory: InventoryService) -> None:
        """Attach the inventory service used to derive due/overdue notices."""
        self._inventory = inventory

    def notify(self, user_id: str, message: str, category: str = "Info") -> None:
        """Store a notification (the ``SupportsNotification`` contract)."""
        with self._uow:
            self._uow.notifications.add(user_id, message, category, self._clock.now())
        logger.debug("Notified %s: %s", user_id, message)

    def stored(self, user_id: str, unread_only: bool = False) -> list[Notification]:
        """Notifications from the database, newest first."""
        return [
            Notification(
                message=str(row["message"]),
                category=str(row["category"]),
                created_at=datetime.fromisoformat(str(row["created_at"])),
                is_read=bool(row["is_read"]),
            )
            for row in self._uow.notifications.list_for_user(user_id, unread_only)
        ]

    def derived(self, member_id: str) -> list[Notification]:
        """Overdue and due-soon notices computed from current loans.

        Derived rather than stored so they cannot go stale: a book returned
        five minutes ago stops being "overdue" immediately.
        """
        if self._inventory is None:
            return []
        now = self._clock.now()
        notices: list[Notification] = []
        for item in self._inventory.overdue_items(member_id):
            book = self._uow.books.get(item.book_id)
            title = book.title if book else item.book_id
            notices.append(
                Notification(
                    f"'{title}' is {item.days_overdue} day(s) overdue - fine {item.fine}.",
                    "Warning",
                    now,
                )
            )
        for loan in self._inventory.due_soon(member_id, self._due_soon_days):
            book = self._uow.books.get(loan.book_id)
            title = book.title if book else loan.book_id
            days = (loan.due_date.date() - now.date()).days
            when = "today" if days == 0 else f"in {days} day(s)"
            notices.append(Notification(f"'{title}' is due {when}.", "Info", now))
        return notices

    def for_member(self, member_id: str) -> list[Notification]:
        """Everything a member should see: derived first, then stored."""
        return self.derived(member_id) + self.stored(member_id)

    def mark_all_read(self, user_id: str) -> None:
        """Mark every stored notification as read."""
        with self._uow:
            self._uow.notifications.mark_read(user_id)

    def clear(self, user_id: str) -> None:
        """Delete a user's stored notifications."""
        with self._uow:
            self._uow.notifications.clear(user_id)

    def overdue_by_member(self) -> list[OverdueMemberSummary]:
        """Librarian view: every member with overdue books and what they owe."""
        if self._inventory is None:
            return []
        grouped: dict[str, list[OverdueLoanLine]] = {}
        for item in self._inventory.overdue_items():
            book = self._uow.books.get(item.book_id)
            grouped.setdefault(item.member_id, []).append(
                OverdueLoanLine(
                    book_id=item.book_id,
                    title=book.title if book else item.book_id,
                    days_overdue=item.days_overdue,
                    fine=item.fine,
                )
            )
        summaries: list[OverdueMemberSummary] = []
        for member_id, lines in grouped.items():
            user = self._uow.users.get(member_id)
            total = Money.zero()
            for line in lines:
                total = total + line.fine
            summaries.append(
                OverdueMemberSummary(
                    member_id=member_id,
                    member_name=user.name if user else member_id,
                    email=user.email if user else "",
                    lines=sorted(lines, key=lambda line: line.days_overdue, reverse=True),
                    total_fine=total,
                )
            )
        return sorted(summaries, key=lambda s: s.total_fine, reverse=True)
