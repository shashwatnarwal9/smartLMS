"""Small Tkinter helpers shared by the desktop screens."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import messagebox, ttk
from typing import Any

from smartlms.domain.exceptions import SmartLMSError

#: Typed as ``Any`` deliberately: tkinter's stubs declare explicit keyword
#: parameters, so unpacking a ``dict[str, int]`` into ``.pack()``/``.grid()``
#: is rejected by mypy even though it is correct at runtime.
PADDING: dict[str, Any] = {"padx": 8, "pady": 4}


def labelled_entry(
    parent: tk.Misc, text: str, row: int, show: str | None = None, width: int = 28
) -> ttk.Entry:
    """Add a label + entry on one grid row and return the entry."""
    ttk.Label(parent, text=text).grid(row=row, column=0, sticky="e", **PADDING)
    entry = ttk.Entry(parent, width=width, show=show or "")
    entry.grid(row=row, column=1, sticky="w", **PADDING)
    return entry


def table(parent: tk.Misc, columns: Sequence[str], height: int = 12) -> ttk.Treeview:
    """Create a scrollable table with the given column headings."""
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True, **PADDING)
    view = ttk.Treeview(frame, columns=list(columns), show="headings", height=height)
    for column in columns:
        view.heading(column, text=column)
        view.column(column, width=max(90, min(320, len(column) * 14)), anchor="w")
    scroll = ttk.Scrollbar(frame, orient="vertical", command=view.yview)
    view.configure(yscrollcommand=scroll.set)
    view.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    return view


def fill(view: ttk.Treeview, rows: Sequence[Sequence[Any]]) -> None:
    """Replace a table's contents."""
    view.delete(*view.get_children())
    for row in rows:
        view.insert("", "end", values=tuple(str(value) for value in row))


def selected_value(view: ttk.Treeview, index: int = 0) -> str | None:
    """Return one column of the selected row, or None when nothing is selected."""
    selection = view.selection()
    if not selection:
        messagebox.showinfo("Nothing selected", "Please select a row first.")
        return None
    values = view.item(selection[0], "values")
    return str(values[index]) if values else None


def run_action(action: Callable[[], str], on_success: Callable[[], None] | None = None) -> None:
    """Run a service call, showing the domain's own message when it fails.

    Every desktop button funnels through here, so no screen needs its own
    try/except and no domain error can reach the user as a stack trace.
    """
    try:
        message = action()
    except SmartLMSError as error:
        messagebox.showerror("Not allowed", str(error))
        return
    messagebox.showinfo("Done", message)
    if on_success is not None:
        on_success()
