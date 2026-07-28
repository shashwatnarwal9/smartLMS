"""Librarian screens for the desktop app."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import simpledialog, ttk

from smartlms.app import SmartLMS
from smartlms.domain.book import ISBN, Book, Genre
from smartlms.domain.user import Librarian
from smartlms.interfaces.desktop.widgets import (
    PADDING,
    fill,
    labelled_entry,
    run_action,
    selected_value,
    table,
)

REPORT_KINDS = ("inventory", "daily", "daily_issue", "daily_return", "fine")


class LibrarianScreen(ttk.Frame):
    """Tabs library staff see: desk, catalogue, requests, overdue, reports."""

    def __init__(
        self, parent: tk.Misc, app: SmartLMS, librarian: Librarian, on_logout: Callable[[], None]
    ) -> None:
        super().__init__(parent)
        self._app = app
        self._librarian = librarian

        header = ttk.Frame(self)
        header.pack(fill="x", **PADDING)
        ttk.Label(
            header, text=f"{librarian.role}: {librarian.name}", font=("Segoe UI", 14, "bold")
        ).pack(side="left")
        ttk.Button(header, text="Log out", command=on_logout).pack(side="right")
        ttk.Button(header, text="Refresh", command=self.refresh).pack(side="right", padx=6)

        self._tabs = ttk.Notebook(self)
        self._tabs.pack(fill="both", expand=True, **PADDING)
        self._build_desk()
        self._build_catalogue()
        self._build_add_book()
        self._build_requests()
        self._build_overdue()
        self._build_reports()
        self.refresh()

    # --- construction ------------------------------------------------------------------
    def _build_desk(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="Desk")
        form = ttk.LabelFrame(tab, text="Issue / return")
        form.pack(fill="x", **PADDING)
        self._desk_book = labelled_entry(form, "Book ID", 0)
        self._desk_member = labelled_entry(form, "Member ID", 1)
        buttons = ttk.Frame(form)
        buttons.grid(row=2, column=0, columnspan=2, sticky="w", **PADDING)
        ttk.Button(buttons, text="Issue", command=self._issue).pack(side="left")
        ttk.Button(buttons, text="Return", command=self._return).pack(side="left", padx=6)

        self._summary = tk.Text(tab, height=10, wrap="word", state="disabled")
        self._summary.pack(fill="both", expand=True, **PADDING)

    def _build_catalogue(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="Catalogue")
        bar = ttk.Frame(tab)
        bar.pack(fill="x", **PADDING)
        ttk.Button(bar, text="Delete selected", command=self._delete_selected).pack(side="right")
        self._catalogue = table(tab, ("ID", "Title", "Author", "Genre", "Available", "Borrowed"))

    def _build_add_book(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="Add book")
        form = ttk.Frame(tab)
        form.pack(fill="x", **PADDING)
        self._new = {
            "book_id": labelled_entry(form, "Book ID", 0),
            "title": labelled_entry(form, "Title", 1),
            "author": labelled_entry(form, "Author", 2),
            "isbn": labelled_entry(form, "ISBN", 3),
            "year": labelled_entry(form, "Year", 5),
            "copies": labelled_entry(form, "Copies", 6),
        }
        ttk.Label(form, text="Genre").grid(row=4, column=0, sticky="e", **PADDING)
        self._new_genre = ttk.Combobox(
            form, values=[g.value for g in Genre], state="readonly", width=26
        )
        self._new_genre.set(Genre.OTHER.value)
        self._new_genre.grid(row=4, column=1, sticky="w", **PADDING)
        ttk.Button(form, text="Add book", command=self._add_book).grid(
            row=7, column=1, sticky="w", **PADDING
        )

    def _build_requests(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="Requests")
        bar = ttk.Frame(tab)
        bar.pack(fill="x", **PADDING)
        ttk.Button(bar, text="Approve selected", command=self._approve).pack(side="left")
        ttk.Button(bar, text="Reject selected", command=self._reject).pack(side="left", padx=6)
        self._requests = table(tab, ("Request", "Book", "Member", "Requested", "Status"))

    def _build_overdue(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="Overdue")
        self._overdue = table(tab, ("Member", "Name", "Books overdue", "Owes"))

    def _build_reports(self) -> None:
        tab = ttk.Frame(self._tabs)
        self._tabs.add(tab, text="Reports")
        bar = ttk.Frame(tab)
        bar.pack(fill="x", **PADDING)
        self._report_kind = ttk.Combobox(bar, values=list(REPORT_KINDS), state="readonly", width=18)
        self._report_kind.set("inventory")
        self._report_kind.pack(side="left")
        ttk.Button(bar, text="Generate", command=self._generate_report).pack(side="left", padx=6)
        self._report_text = tk.Text(tab, wrap="none", state="disabled")
        self._report_text.pack(fill="both", expand=True, **PADDING)

    # --- refresh -----------------------------------------------------------------------
    def refresh(self) -> None:
        """Reload every tab from the services."""
        books = self._app.inventory.list_books()
        overdue = self._app.inventory.overdue_items()
        lines = [
            f"Titles           : {len(books)}",
            f"Copies available : {sum(b.available_copies for b in books)} of "
            f"{sum(b.total_copies for b in books)}",
            f"Members          : {len(self._app.uow.users.list_by_role('Member'))}",
            f"Transactions     : {len(self._app.uow.transactions.list_all())}",
            f"Pending requests : {len(self._app.requests.pending())}",
            f"Overdue loans    : {len(overdue)}",
            f"Reports made     : {self._librarian.reports_generated}",
        ]
        self._summary.configure(state="normal")
        self._summary.delete("1.0", "end")
        self._summary.insert("1.0", "\n".join(lines))
        self._summary.configure(state="disabled")

        fill(
            self._catalogue,
            [
                (
                    b.book_id,
                    b.title,
                    b.author,
                    b.genre,
                    f"{b.available_copies}/{b.total_copies}",
                    b.borrow_count,
                )
                for b in books
            ],
        )
        rows = self._app.requests.with_books(self._app.requests.list_all())
        fill(
            self._requests,
            [
                (
                    req.request_id,
                    book.title if book else req.book_id,
                    req.member_id,
                    req.requested_at.strftime("%d %b %Y"),
                    req.status,
                )
                for req, book in rows
            ],
        )
        fill(
            self._overdue,
            [
                (s.member_id, s.member_name, s.count, s.total_fine)
                for s in self._app.notifications.overdue_by_member()
            ],
        )

    # --- actions -----------------------------------------------------------------------
    def _issue(self) -> None:
        run_action(self._describe_issue, self.refresh)

    def _describe_issue(self) -> str:
        txn = self._app.inventory.issue_book(
            self._desk_book.get().strip(), self._desk_member.get().strip()
        )
        return f"Issued. Due {txn.due_date:%d %b %Y}."

    def _return(self) -> None:
        run_action(self._describe_return, self.refresh)

    def _describe_return(self) -> str:
        txn = self._app.inventory.return_book(
            self._desk_book.get().strip(), self._desk_member.get().strip()
        )
        return f"Returned. Fine: {txn.fine}." if txn.fine else "Returned. No fine."

    def _add_book(self) -> None:
        run_action(self._describe_add_book, self._after_add_book)

    def _describe_add_book(self) -> str:
        values = {key: entry.get().strip() for key, entry in self._new.items()}
        book = Book(
            book_id=values["book_id"],
            title=values["title"],
            author=values["author"],
            isbn=ISBN(values["isbn"]),
            genre=Genre.parse(self._new_genre.get()),
            publication_year=int(values["year"] or 0),
            total_copies=int(values["copies"] or 1),
            created_at=self._app.clock.now(),
        )
        self._app.inventory.add_book(book)
        self._librarian.audit("book_added", book_id=book.id)
        return f"Added '{book.title}'."

    def _after_add_book(self) -> None:
        for entry in self._new.values():
            entry.delete(0, "end")
        self.refresh()

    def _delete_selected(self) -> None:
        book_id = selected_value(self._catalogue)
        if book_id:
            run_action(lambda: self._describe_delete(book_id), self.refresh)

    def _describe_delete(self, book_id: str) -> str:
        self._app.inventory.delete_book(book_id)
        return f"Deleted {book_id}."

    def _approve(self) -> None:
        request_id = selected_value(self._requests)
        if request_id:
            run_action(lambda: self._describe_approval(request_id), self.refresh)

    def _describe_approval(self, request_id: str) -> str:
        self._app.requests.approve(request_id, self._librarian.id)
        return "Approved and issued."

    def _reject(self) -> None:
        request_id = selected_value(self._requests)
        if not request_id:
            return
        reason = simpledialog.askstring("Reject request", "Reason (optional):") or ""
        run_action(lambda: self._describe_rejection(request_id, reason), self.refresh)

    def _describe_rejection(self, request_id: str, reason: str) -> str:
        self._app.requests.reject(request_id, reason)
        return "Request rejected."

    def _generate_report(self) -> None:
        report = self._librarian.generate_report(self._app.reports, self._report_kind.get())
        self._report_text.configure(state="normal")
        self._report_text.delete("1.0", "end")
        self._report_text.insert("1.0", str(report))
        self._report_text.configure(state="disabled")
        self.refresh()
