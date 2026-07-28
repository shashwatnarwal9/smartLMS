"""Desktop application window.

Thin views: every button hands off to a service and reports what came back.
There is no availability check, fine calculation or due-date arithmetic in
this package — the 1,856-line ``UIManager`` this replaces had all three, plus
its own database connection.
"""

from __future__ import annotations

import logging
import tkinter as tk
from tkinter import messagebox, ttk

from smartlms.app import SmartLMS
from smartlms.domain.exceptions import AuthenticationError, SmartLMSError
from smartlms.domain.user import Librarian, Member, User
from smartlms.interfaces.desktop.librarian_view import LibrarianScreen
from smartlms.interfaces.desktop.member_view import MemberScreen
from smartlms.interfaces.desktop.widgets import PADDING, labelled_entry

logger = logging.getLogger(__name__)


class MainWindow:
    """Login screen plus whichever role screen the user belongs to."""

    def __init__(self, app: SmartLMS) -> None:
        self._app = app
        self._root = tk.Tk()
        self._root.title("Smart Library Management System")
        self._root.geometry("1100x680")
        self._root.minsize(900, 560)
        style = ttk.Style(self._root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        self._current: ttk.Frame | None = None
        self.show_login()

    @property
    def root(self) -> tk.Tk:
        """The Tk root window (tests inspect it without starting the loop)."""
        return self._root

    def _swap(self, widget: ttk.Frame) -> None:
        if self._current is not None:
            self._current.destroy()
        self._current = widget
        widget.pack(fill="both", expand=True)

    def show_login(self) -> None:
        """Show the login form."""
        frame = ttk.Frame(self._root)
        box = ttk.LabelFrame(frame, text="Smart Library Management System")
        box.place(relx=0.5, rely=0.4, anchor="center")
        user_entry = labelled_entry(box, "User ID", 0)
        password_entry = labelled_entry(box, "Password", 1, show="*")
        message = ttk.Label(box, text="", foreground="#b91c1c")
        message.grid(row=3, column=0, columnspan=2, **PADDING)

        def attempt_login(_event: object = None) -> None:
            try:
                user = self._app.auth.authenticate(user_entry.get().strip(), password_entry.get())
            except AuthenticationError:
                message.configure(text="Invalid user ID or password.")
                return
            except SmartLMSError as error:  # pragma: no cover - unexpected domain failure
                message.configure(text=str(error))
                return
            if user.must_change_password:
                self.show_password_change(user)
            else:
                self.show_home(user)

        ttk.Button(box, text="Log in", command=attempt_login).grid(
            row=2, column=1, sticky="w", **PADDING
        )
        password_entry.bind("<Return>", attempt_login)
        user_entry.focus_set()
        self._swap(frame)

    def show_password_change(self, user: User) -> None:
        """Force a password change (seeded accounts start here)."""
        frame = ttk.Frame(self._root)
        box = ttk.LabelFrame(frame, text="Choose a new password")
        box.place(relx=0.5, rely=0.4, anchor="center")
        ttk.Label(box, text=f"{user.name}, this account still uses its seeded password.").grid(
            row=0, column=0, columnspan=2, **PADDING
        )
        current = labelled_entry(box, "Current password", 1, show="*")
        new = labelled_entry(box, "New password", 2, show="*")
        message = ttk.Label(box, text="", foreground="#b91c1c")
        message.grid(row=4, column=0, columnspan=2, **PADDING)

        def submit() -> None:
            try:
                self._app.auth.change_password(user.id, current.get(), new.get())
            except SmartLMSError as error:
                message.configure(text=str(error))
                return
            messagebox.showinfo("Password updated", "Please continue.")
            self.show_home(self._app.auth.get_user(user.id))

        ttk.Button(box, text="Update password", command=submit).grid(
            row=3, column=1, sticky="w", **PADDING
        )
        self._swap(frame)

    def show_home(self, user: User) -> None:
        """Show the screen for this user's role."""
        if isinstance(user, Member):
            self._swap(MemberScreen(self._root, self._app, user, self.show_login))
        elif isinstance(user, Librarian):
            self._swap(LibrarianScreen(self._root, self._app, user, self.show_login))
        else:  # pragma: no cover - Staff without a dedicated screen
            messagebox.showinfo("No screen", f"No desktop screen for role {user.role}.")
            self.show_login()

    def run(self) -> None:
        """Start the Tk event loop."""
        self._root.mainloop()


def run_desktop(app: SmartLMS | None = None) -> None:
    """Launch the desktop application."""
    core = app or SmartLMS.from_settings()
    try:
        MainWindow(core).run()
    finally:
        if app is None:
            core.close()
