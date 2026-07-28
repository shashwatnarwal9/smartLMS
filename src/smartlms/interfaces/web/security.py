"""Session, CSRF and authorisation helpers for the web interface.

Three problems the previous version had, fixed in one place:

* **Authorisation by copy-paste** — fifteen routes each repeated
  ``if not user or not isinstance(user, Librarian): redirect(...)``. One of
  them (the PDF download) was missing the check entirely, so anyone could
  download any file. Now it is a decorator you cannot forget silently.
* **No CSRF protection** — every state-changing route was a cookie-authenticated
  form POST with no token, so any page on the internet could issue books or
  delete them on a logged-in librarian's behalf.
* **Sessions that never expired** and a hardcoded secret key.
"""

from __future__ import annotations

import hmac
import secrets
from collections.abc import Callable
from functools import wraps
from typing import Any, TypeVar, cast

from flask import abort, current_app, flash, redirect, request, session, url_for

from smartlms.domain.user import Librarian, Member, User

F = TypeVar("F", bound=Callable[..., Any])

CSRF_SESSION_KEY = "_csrf_token"
CSRF_FIELD = "csrf_token"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def csrf_token() -> str:
    """Return this session's CSRF token, creating it on first use."""
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return str(token)


def verify_csrf() -> None:
    """Reject unsafe requests whose token is missing or wrong.

    Registered as a ``before_request`` hook, so protection is opt-out rather
    than opt-in — a new POST route is covered the moment it is written.
    """
    if request.method in SAFE_METHODS:
        return
    sent = request.form.get(CSRF_FIELD) or request.headers.get("X-CSRF-Token", "")
    expected = session.get(CSRF_SESSION_KEY, "")
    if not expected or not sent or not hmac.compare_digest(str(sent), str(expected)):
        current_app.logger.warning("CSRF check failed for %s %s", request.method, request.path)
        abort(400, description="Invalid or missing CSRF token")


def current_user() -> User | None:
    """Load the logged-in user, or ``None``."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    app = current_app.extensions["smartlms"]
    return app.uow.users.get(str(user_id))


def login_user(user: User) -> None:
    """Start a session for ``user`` (rotating the session id)."""
    session.clear()
    session["user_id"] = user.id
    session["role"] = user.role
    session["user_name"] = user.name
    session.permanent = True
    csrf_token()


def logout_user() -> None:
    """End the session."""
    session.clear()


def login_required(view: F) -> F:
    """Require any authenticated user."""

    @wraps(view)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user = current_user()
        if user is None:
            flash("Please log in to continue.", "info")
            return redirect(url_for("public.login", next=request.path))
        if user.must_change_password and request.endpoint != "public.change_password":
            return redirect(url_for("public.change_password"))
        return view(*args, user=user, **kwargs)

    return cast("F", wrapper)


def member_required(view: F) -> F:
    """Require a logged-in member."""

    @wraps(view)
    @login_required
    def wrapper(*args: Any, user: User, **kwargs: Any) -> Any:
        if not isinstance(user, Member):
            flash("That page is for members.", "error")
            return redirect(url_for("librarian.dashboard"))
        return view(*args, user=user, **kwargs)

    return cast("F", wrapper)


def librarian_required(view: F) -> F:
    """Require a logged-in librarian (or head librarian)."""

    @wraps(view)
    @login_required
    def wrapper(*args: Any, user: User, **kwargs: Any) -> Any:
        if not isinstance(user, Librarian):
            flash("That page is for library staff.", "error")
            return redirect(url_for("member.dashboard"))
        return view(*args, user=user, **kwargs)

    return cast("F", wrapper)
