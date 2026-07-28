"""Member screens for the desktop app."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from smartlms.app import SmartLMS
from smartlms.domain.exceptions import UserNotFoundError
from smartlms.domain.user import Member
from smartlms.interfaces.desktop.widgets import (
    PADDING,
    fill,
    run_action,
    selected_value,
    table,
)


class MemberScreen(ttk.Frame):
    """Tabs a member sees: dashboard, catalogue, loans, recommendations, requests."""

    def __init__(
        self, parent: tk.Misc, app: SmartLMS, member: Member, on_logout: Callable[[], None]
    ) -> None:
        super().__init__(parent)
        self._app = app
        self._member_id = member.id
        self._on_logout = on_logout

        header = ttk.Frame(self)
        header.pack(fill="x", **PADDING)
        ttk.Label(header, text=f"Welcome, {member.name}", font=("Segoe UI", 14, "bold")).pack(
            side="left"
        )
        ttk.Button(header, text="Log out", command=on_logout).pack(side="right")
        ttk.Button(header, text="Refresh", command=self.refresh).pack(side="right", padx=6)

        self._tabs = ttk.Notebook(self)
        self._tabs.pack(fill="both", expand=True, **PADDING)
        self._build_dashboard()
        self._build_catalogue()
        self._build_loans()
        self._build_recommendations()
        self._build_requests()
        self.refresh()

    # --- construction ------------------------------------------------------------------
    def _build_dashboard(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="Dashboard")
        self._stats_text = tk.Text(tab, height=12, wrap="word", state="disabled")
        self._stats_text.pack(fill="both", expand=True, **PADDING)

    def _build_catalogue(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="Browse")
        bar = ttk.Frame(tab)
        bar.pack(fill="x", **PADDING)
        self._search = ttk.Entry(bar, width=40)
        self._search.pack(side="left", padx=4)
        self._search.bind("<Return>", lambda _event: self._refresh_catalogue())
        ttk.Button(bar, text="Search", command=self._refresh_catalogue).pack(side="left")
        ttk.Button(bar, text="Show all", command=self._clear_search).pack(side="left", padx=4)
        ttk.Button(bar, text="Request selected", command=self._request_selected).pack(side="right")
        ttk.Button(bar, text="Reserve selected", command=self._reserve_selected).pack(
            side="right", padx=4
        )
        self._catalogue = table(tab, ("ID", "Title", "Author", "Genre", "Available"))

    def _build_loans(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="My books")
        bar = ttk.Frame(tab)
        bar.pack(fill="x", **PADDING)
        ttk.Button(bar, text="Return selected", command=self._return_selected).pack(side="left")
        ttk.Button(bar, text="Renew selected", command=self._renew_selected).pack(
            side="left", padx=6
        )
        self._loans = table(tab, ("ID", "Title", "Due", "Status", "Fine if returned now"))

    def _build_recommendations(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="For you")
        bar = ttk.Frame(tab)
        bar.pack(fill="x", **PADDING)
        ttk.Label(bar, text="Strategy:").pack(side="left")
        self._strategy = ttk.Combobox(
            bar, values=list(self._app.recommendations.available), state="readonly", width=18
        )
        self._strategy.set(self._app.recommendations.strategy.key)
        self._strategy.pack(side="left", padx=6)
        self._strategy.bind("<<ComboboxSelected>>", lambda _e: self._refresh_recommendations())
        ttk.Button(bar, text="Request selected", command=self._request_recommended).pack(
            side="right"
        )
        self._recommended = table(tab, ("ID", "Title", "Author", "Why"))

    def _build_requests(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="Requests & alerts")
        self._requests = table(tab, ("Requested", "Book", "Status", "Note"), height=8)
        ttk.Label(tab, text="Notifications", font=("Segoe UI", 11, "bold")).pack(
            anchor="w", **PADDING
        )
        self._notifications = table(tab, ("When", "Type", "Message"), height=8)

    # --- refresh -----------------------------------------------------------------------
    def refresh(self) -> None:
        """Reload every tab from the services."""
        self._refresh_dashboard()
        self._refresh_catalogue()
        self._refresh_loans()
        self._refresh_recommendations()
        self._refresh_requests()

    def _refresh_dashboard(self) -> None:
        stats = self._app.analytics.statistics(self._member_id)
        badges = self._app.badges.for_member(self._member_id)
        lines = [
            f"Books on loan      : {stats.currently_borrowed} of {stats.member.MAX_BOOKS_ALLOWED}",
            f"Borrowed all time  : {stats.total_issued}",
            f"Returned           : {stats.total_returned} ({stats.on_time_returns} on time)",
            f"Overdue right now  : {stats.overdue_count}",
            f"Fine balance       : {stats.fine_balance}",
            f"Favourite genres   : {', '.join(stats.favourite_genres) or '-'}",
            f"Badges             : {', '.join(str(b) for b in badges) or 'none yet'}",
        ]
        self._stats_text.configure(state="normal")
        self._stats_text.delete("1.0", "end")
        self._stats_text.insert("1.0", "\n".join(lines))
        self._stats_text.configure(state="disabled")

    def _refresh_catalogue(self) -> None:
        query = self._search.get().strip()
        books = self._app.inventory.list_books()
        if query:
            books = self._app.search.search(query, books)
        fill(
            self._catalogue,
            [
                (b.book_id, b.title, b.author, b.genre, f"{b.available_copies}/{b.total_copies}")
                for b in books
            ],
        )

    def _clear_search(self) -> None:
        self._search.delete(0, "end")
        self._refresh_catalogue()

    def _refresh_loans(self) -> None:
        stats = self._app.analytics.statistics(self._member_id)
        fill(
            self._loans,
            [
                (
                    loan.book.book_id,
                    loan.book.title,
                    loan.due_date.strftime("%d %b %Y"),
                    "OVERDUE" if loan.is_overdue else f"{loan.days_remaining} day(s) left",
                    loan.fine_if_returned_now,
                )
                for loan in stats.loans
            ],
        )

    def _refresh_recommendations(self) -> None:
        member = self._member()
        books = self._app.recommendations.recommend_for(
            self._member_id, strategy=self._strategy.get(), limit=15
        )
        fill(
            self._recommended,
            [
                (b.book_id, b.title, b.author, self._app.recommendations.explain(b, member))
                for b in books
            ],
        )

    def _member(self) -> Member:
        """Reload this screen's member from storage."""
        user = self._app.auth.get_user(self._member_id)
        if not isinstance(user, Member):  # pragma: no cover - role cannot change mid-session
            raise UserNotFoundError(self._member_id)
        return user

    def _refresh_requests(self) -> None:
        pairs = self._app.requests.with_books(self._app.requests.for_member(self._member_id))
        fill(
            self._requests,
            [
                (
                    req.requested_at.strftime("%d %b %Y"),
                    book.title if book else req.book_id,
                    req.status,
                    req.rejection_reason or "-",
                )
                for req, book in pairs
            ],
        )
        fill(
            self._notifications,
            [
                (n.created_at.strftime("%d %b %H:%M"), n.category, n.message)
                for n in self._app.notifications.for_member(self._member_id)
            ],
        )

    # --- actions -----------------------------------------------------------------------
    def _request_selected(self) -> None:
        book_id = selected_value(self._catalogue)
        if book_id:
            self._create_request(book_id)

    def _create_request(self, book_id: str) -> None:
        run_action(lambda: self._describe_request(book_id), self.refresh)

    def _describe_request(self, book_id: str) -> str:
        self._app.requests.create(book_id, self._member_id)
        return "Request submitted. A librarian will review it."

    def _reserve_selected(self) -> None:
        book_id = selected_value(self._catalogue)
        if book_id:
            run_action(lambda: self._describe_reservation(book_id), self.refresh)

    def _describe_reservation(self, book_id: str) -> str:
        self._app.inventory.reserve_book(book_id, self._member_id)
        return "Reserved. You will be notified when a copy is free."

    def _request_recommended(self) -> None:
        book_id = selected_value(self._recommended)
        if book_id:
            self._create_request(book_id)

    def _return_selected(self) -> None:
        book_id = selected_value(self._loans)
        if book_id:
            run_action(
                lambda: self._describe_return(book_id),
                self.refresh,
            )

    def _describe_return(self, book_id: str) -> str:
        txn = self._app.inventory.return_book(book_id, self._member_id)
        return f"Returned. Fine charged: {txn.fine}." if txn.fine else "Returned. No fine."

    def _renew_selected(self) -> None:
        book_id = selected_value(self._loans)
        if book_id:
            run_action(lambda: self._describe_renewal(book_id), self.refresh)

    def _describe_renewal(self, book_id: str) -> str:
        txn = self._app.inventory.renew_book(book_id, self._member_id)
        return f"Renewed until {txn.new_due_date:%d %b %Y}."
