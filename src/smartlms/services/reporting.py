"""Reports built from interchangeable sections.

This is the clearest subtype-polymorphism example in the codebase: the
generator holds a list of ``ReportSection`` objects of different concrete
classes and calls ``build()`` on each without knowing or caring which is
which.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from smartlms.domain.clock import Clock, SystemClock
from smartlms.domain.fine import Money
from smartlms.domain.transaction import IssueTransaction, ReturnTransaction
from smartlms.persistence.repository import UnitOfWork
from smartlms.services.inventory import InventoryService

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class Report:
    """A rendered report: a title, generation time and ordered sections."""

    title: str
    generated_at: datetime
    sections: list[ReportSectionResult] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """Flatten for templates and JSON."""
        return {
            "title": self.title,
            "generated_at": self.generated_at.isoformat(),
            "sections": [s.as_dict() for s in self.sections],
        }

    def __str__(self) -> str:
        """Human-readable description."""
        lines = [self.title, "=" * len(self.title), ""]
        for section in self.sections:
            lines.append(section.heading)
            lines.append("-" * len(section.heading))
            for key, value in section.summary.items():
                lines.append(f"  {key}: {value}")
            for row in section.rows:
                lines.append("  " + " | ".join(f"{k}={v}" for k, v in row.items()))
            lines.append("")
        lines.append(f"Generated at {self.generated_at:%Y-%m-%d %H:%M}")
        return "\n".join(lines)


@dataclass(slots=True)
class ReportSectionResult:
    """What one section contributes to a report."""

    heading: str
    summary: dict[str, Any] = field(default_factory=dict)
    rows: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """Flatten for templates and JSON."""
        return {"heading": self.heading, "summary": self.summary, "rows": self.rows}


class ReportSection(ABC):
    """One block of a report.

    Subclasses answer two questions: what am I called, and what do I contain.
    Everything else — ordering, rendering, export — belongs to the generator.
    """

    key: str = "section"

    @property
    @abstractmethod
    def heading(self) -> str:
        """Section heading shown to the reader."""

    @abstractmethod
    def build(self) -> ReportSectionResult:
        """Compute this section's contents."""

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"{type(self).__name__}(key={self.key!r})"


class InventorySection(ReportSection):
    """Copies, availability and genre spread."""

    key = "inventory"

    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    @property
    def heading(self) -> str:
        """Section heading shown to the reader."""
        return "Inventory"

    def build(self) -> ReportSectionResult:
        """Summarise the catalogue."""
        books = self._uow.books.list_all()
        genres: dict[str, int] = {}
        for book in books:
            genres[str(book.genre)] = genres.get(str(book.genre), 0) + 1
        total_copies = sum(b.total_copies for b in books)
        available = sum(b.available_copies for b in books)
        return ReportSectionResult(
            heading=self.heading,
            summary={
                "Titles": len(books),
                "Total copies": total_copies,
                "Available copies": available,
                "On loan": total_copies - available,
                "Out of stock titles": sum(1 for b in books if not b.is_available()),
                "Genres": genres,
            },
            rows=[
                {
                    "book_id": b.id,
                    "title": b.title,
                    "author": b.author,
                    "genre": str(b.genre),
                    "available": b.available_copies,
                    "total": b.total_copies,
                    "borrowed_times": b.borrow_count,
                }
                for b in sorted(books, key=lambda b: b.borrow_count, reverse=True)
            ],
        )


class DailyIssuesSection(ReportSection):
    """Everything lent out on one date."""

    key = "daily_issue"

    def __init__(self, uow: UnitOfWork, date: datetime) -> None:
        self._uow = uow
        self._date = date

    @property
    def heading(self) -> str:
        """Section heading shown to the reader."""
        return f"Issues on {self._date:%Y-%m-%d}"

    def build(self) -> ReportSectionResult:
        """List the day's issue transactions."""
        issues = [
            t
            for t in self._uow.transactions.list_by_type("Issue")
            if t.occurred_at.date() == self._date.date()
        ]
        return ReportSectionResult(
            heading=self.heading,
            summary={"Books issued": len(issues)},
            rows=[
                {
                    "transaction_id": t.id,
                    "book_id": t.book_id,
                    "member_id": t.member_id,
                    "due": t.due_date.strftime("%Y-%m-%d")
                    if isinstance(t, IssueTransaction)
                    else "",
                }
                for t in issues
            ],
        )


class DailyReturnsSection(ReportSection):
    """Everything handed back on one date, with fines charged."""

    key = "daily_return"

    def __init__(self, uow: UnitOfWork, date: datetime) -> None:
        self._uow = uow
        self._date = date

    @property
    def heading(self) -> str:
        """Section heading shown to the reader."""
        return f"Returns on {self._date:%Y-%m-%d}"

    def build(self) -> ReportSectionResult:
        """List the day's returns and total the fines."""
        returns = [
            t
            for t in self._uow.transactions.list_by_type("Return")
            if isinstance(t, ReturnTransaction) and t.occurred_at.date() == self._date.date()
        ]
        total = Money.zero()
        for txn in returns:
            total = total + txn.fine
        return ReportSectionResult(
            heading=self.heading,
            summary={"Books returned": len(returns), "Fines charged": str(total)},
            rows=[
                {
                    "transaction_id": t.id,
                    "book_id": t.book_id,
                    "member_id": t.member_id,
                    "days_late": t.days_late,
                    "fine": str(t.fine),
                }
                for t in returns
            ],
        )


class OverdueFinesSection(ReportSection):
    """What is late right now and what it is costing."""

    key = "fines"

    def __init__(
        self, inventory: InventoryService, uow: UnitOfWork, member_id: str | None = None
    ) -> None:
        self._inventory = inventory
        self._uow = uow
        self._member_id = member_id

    @property
    def heading(self) -> str:
        """Section heading shown to the reader."""
        who = f" for {self._member_id}" if self._member_id else ""
        return f"Outstanding fines{who}"

    def build(self) -> ReportSectionResult:
        """List overdue loans with their accrued fines."""
        items = self._inventory.overdue_items(self._member_id)
        total = Money.zero()
        for item in items:
            total = total + item.fine
        rows = []
        for item in items:
            book = self._uow.books.get(item.book_id)
            rows.append(
                {
                    "book_id": item.book_id,
                    "title": book.title if book else item.book_id,
                    "member_id": item.member_id,
                    "days_overdue": item.days_overdue,
                    "fine": str(item.fine),
                }
            )
        return ReportSectionResult(
            heading=self.heading,
            summary={"Overdue loans": len(items), "Total fines": str(total)},
            rows=rows,
        )


class MemberActivitySection(ReportSection):
    """One member's borrowing record."""

    key = "member_activity"

    def __init__(self, uow: UnitOfWork, member_id: str) -> None:
        self._uow = uow
        self._member_id = member_id

    @property
    def heading(self) -> str:
        """Section heading shown to the reader."""
        return f"Activity for {self._member_id}"

    def build(self) -> ReportSectionResult:
        """Summarise a member's transactions."""
        transactions = self._uow.transactions.list_for_member(self._member_id)
        issues = [t for t in transactions if t.transaction_type == "Issue"]
        returns = [t for t in transactions if isinstance(t, ReturnTransaction)]
        fines = Money.zero()
        for txn in returns:
            fines = fines + txn.fine
        user = self._uow.users.get(self._member_id)
        return ReportSectionResult(
            heading=self.heading,
            summary={
                "Member": user.name if user else self._member_id,
                "Books issued": len(issues),
                "Books returned": len(returns),
                "Fines charged": str(fines),
            },
            rows=[
                {
                    "transaction_id": t.id,
                    "type": t.transaction_type,
                    "book_id": t.book_id,
                    "date": t.occurred_at.strftime("%Y-%m-%d %H:%M"),
                    "status": str(t.status),
                }
                for t in transactions
            ],
        )


class ReportGenerator:
    """Assembles reports from sections.

    ``generate`` is the polymorphic loop the curriculum asks for: one call,
    many concrete section types, each doing something different.
    """

    def __init__(
        self, uow: UnitOfWork, inventory: InventoryService, clock: Clock | None = None
    ) -> None:
        self._uow = uow
        self._inventory = inventory
        self._clock = clock or SystemClock()

    def sections_for(self, kind: str, member_id: str | None = None) -> list[ReportSection]:
        """Choose the sections that make up a named report."""
        today = self._clock.now()
        match kind:
            case "inventory":
                return [InventorySection(self._uow)]
            case "daily_issue":
                return [DailyIssuesSection(self._uow, today)]
            case "daily_return":
                return [DailyReturnsSection(self._uow, today)]
            case "fine":
                return [OverdueFinesSection(self._inventory, self._uow, member_id)]
            case "member_activity" if member_id:
                return [MemberActivitySection(self._uow, member_id)]
            case "daily":
                return [
                    DailyIssuesSection(self._uow, today),
                    DailyReturnsSection(self._uow, today),
                    OverdueFinesSection(self._inventory, self._uow),
                ]
            case _:
                return [InventorySection(self._uow)]

    def generate(self, kind: str = "inventory", member_id: str | None = None) -> Report:
        """Build a report of the given kind."""
        sections = self.sections_for(kind, member_id)
        report = Report(title=self._title(kind), generated_at=self._clock.now())
        for section in sections:  # heterogeneous list, one uniform call
            report.sections.append(section.build())
        logger.info("Generated %r report with %d section(s)", kind, len(report.sections))
        return report

    def export_text(self, report: Report, path: str | Path) -> Path:
        """Write a report to a UTF-8 text file and return the path."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(report), encoding="utf-8")
        logger.info("Exported report to %s", target)
        return target

    @staticmethod
    def _title(kind: str) -> str:
        return {
            "inventory": "Inventory Report",
            "daily_issue": "Daily Issue Report",
            "daily_return": "Daily Return Report",
            "fine": "Fine Report",
            "member_activity": "Member Activity Report",
            "daily": "Daily Summary",
        }.get(kind, "Library Report")
