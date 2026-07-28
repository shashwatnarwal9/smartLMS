"""The composition root: one place that builds and wires every service.

Interfaces (desktop, web, CLI) construct a :class:`SmartLMS` and use it; they
never build repositories or services themselves. That is the difference
between this and the old code, where the Tkinter window opened its own
database connection and the Flask module built eleven collaborators at import
time.
"""

from __future__ import annotations

import logging
from decimal import Decimal

from smartlms.config import Settings, get_settings
from smartlms.domain.clock import Clock, SystemClock
from smartlms.domain.fine import FineCalculator, FinePolicy, Money
from smartlms.domain.library import Library
from smartlms.domain.user import Member
from smartlms.persistence.memory import MemoryUnitOfWork
from smartlms.persistence.repository import UnitOfWork
from smartlms.persistence.sqlite import Database, SQLiteUnitOfWork
from smartlms.services.analytics import BadgeService, MemberAnalytics
from smartlms.services.auth import AuthService
from smartlms.services.inventory import InventoryService
from smartlms.services.notifications import NotificationService
from smartlms.services.recommendations import RecommendationEngine
from smartlms.services.reporting import ReportGenerator
from smartlms.services.requests import RequestService
from smartlms.services.search import SearchEngine

logger = logging.getLogger(__name__)


def apply_domain_policies(settings: Settings) -> None:
    """Push configured policy onto the domain's class variables.

    ``MAX_BOOKS_ALLOWED`` and ``BORROWING_FINE_CUTOFF`` are *class* variables
    because they are library-wide policy, not per-member state: changing them
    changes the rule for every member at once, which is exactly the intent.
    """
    Member.MAX_BOOKS_ALLOWED = settings.max_books_per_member
    Member.BORROWING_FINE_CUTOFF = Money(Decimal(settings.fine_cutoff))


class SmartLMS:
    """Every service, wired and ready to use.

    Example:
        >>> from smartlms import SmartLMS
        >>> app = SmartLMS.in_memory()
        >>> librarian = app.auth.register_librarian(
        ...     "admin", "Admin", "admin@example.com", "change-me-please"
        ... )
        >>> librarian.role
        'Librarian'
    """

    def __init__(
        self,
        uow: UnitOfWork,
        settings: Settings | None = None,
        clock: Clock | None = None,
        database: Database | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.clock = clock or SystemClock()
        self.uow = uow
        self._database = database
        apply_domain_policies(self.settings)

        fine_policy = FinePolicy(
            daily_rate=Money(Decimal(self.settings.fine_rate)),
            max_fine=Money(Decimal(self.settings.max_fine)),
        )
        self.fines = FineCalculator(fine_policy)
        self.auth = AuthService(uow, self.clock)
        self.inventory = InventoryService(
            uow,
            clock=self.clock,
            fine_calculator=self.fines,
            loan_days=self.settings.loan_days,
            renewal_days=self.settings.renewal_days,
        )
        self.notifications = NotificationService(uow, self.inventory, self.clock)
        # Wire the two together: inventory pushes messages, notifications
        # derives overdue notices. Each only knows a protocol, not the class.
        self.inventory.set_notifier(self.notifications)
        self.requests = RequestService(uow, self.inventory, self.clock)
        self.search = SearchEngine()
        self.recommendations = RecommendationEngine(uow, self.clock)
        self.analytics = MemberAnalytics(uow, self.inventory, self.clock)
        self.badges = BadgeService(uow, self.analytics)
        self.reports = ReportGenerator(uow, self.inventory, self.clock)

    # --- alternative constructors --------------------------------------------------
    @classmethod
    def from_settings(
        cls, settings: Settings | None = None, clock: Clock | None = None
    ) -> SmartLMS:
        """Build against the configured SQLite database."""
        resolved = settings or get_settings()
        database = Database(resolved.db_path)
        return cls(SQLiteUnitOfWork(database), resolved, clock, database)

    @classmethod
    def in_memory(cls, settings: Settings | None = None, clock: Clock | None = None) -> SmartLMS:
        """Build against the in-memory adapter (tests, demos, doctests)."""
        return cls(MemoryUnitOfWork(), settings or Settings(), clock)

    # --- convenience ---------------------------------------------------------------
    def library(self) -> Library:
        """A ``Library`` aggregate over the current catalogue and members.

        Handy for scripts and the REPL: ``len(app.library())``,
        ``"B001" in app.library()``, ``for book in app.library()``.
        """
        members = [u for u in self.uow.users.list_by_role("Member") if isinstance(u, Member)]
        return Library(
            name="SmartLMS Library",
            books=self.uow.books.list_all(),
            members=members,
            search_engine=self.search,
        )

    def enable_neural_recommendations(self, weights_path: str | None = None) -> bool:
        """Train or load the optional torch strategy and register it.

        Returns:
            True when the strategy is available, False when torch is missing
            (in which case the heuristic strategies stay in charge).
        """
        from smartlms.services.recommendations.neural import build_from_history

        if weights_path:
            from pathlib import Path

            from smartlms.services.recommendations.neural import (
                TORCH_AVAILABLE,
                TorchEmbeddingRecommender,
            )

            if TORCH_AVAILABLE and Path(weights_path).exists():
                self.recommendations.register(TorchEmbeddingRecommender.load(weights_path))
                return True
        interactions = [
            (txn.member_id, txn.book_id) for txn in self.uow.transactions.list_by_type("Issue")
        ]
        members = [u.id for u in self.uow.users.list_by_role("Member")]
        books = [b.id for b in self.uow.books.list_all()]
        model = build_from_history(interactions, members, books)
        if model is None:
            return False
        self.recommendations.register(model)
        logger.info("Neural recommendations enabled")
        return True

    def close(self) -> None:
        """Close database connections (no-op for the in-memory adapter)."""
        if self._database is not None:
            self._database.close()

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        store = type(self.uow).__name__
        return f"SmartLMS(store={store}, db={self.settings.db_path!r})"
