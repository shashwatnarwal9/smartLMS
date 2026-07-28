"""Member routes.

Views stay thin: gather input, call one service, render. No availability
checks, no fine arithmetic, no due-date maths — that all lives in the domain
and services, where it is tested.
"""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from smartlms.domain.exceptions import SmartLMSError
from smartlms.domain.user import Member
from smartlms.interfaces.web.security import member_required
from smartlms.interfaces.web.views.public import core

bp = Blueprint("member", __name__, url_prefix="/member")


@bp.route("/dashboard")
@member_required
def dashboard(user: Member) -> str:
    """Member home: stats, badges, notifications, current loans."""
    app = core()
    return render_template(
        "member_dashboard.html",
        user=user,
        stats=app.analytics.statistics(user.id),
        badges=app.badges.for_member(user.id),
        notifications=app.notifications.for_member(user.id),
        recommendations=app.recommendations.recommend_for(user.id, limit=4),
    )


@bp.route("/books")
@member_required
def books(user: Member) -> str:
    """Browse and search the catalogue."""
    app = core()
    query = request.args.get("search", "").strip()
    catalogue = app.inventory.list_books()
    results = app.search.search(query, catalogue) if query else catalogue
    return render_template("member_books.html", user=user, books=results, search_query=query)


@bp.route("/my-books")
@member_required
def my_books(user: Member) -> str:
    """Books currently on loan, with due dates and renewal options."""
    app = core()
    stats = app.analytics.statistics(user.id)
    return render_template("member_my_books.html", user=user, loans=stats.loans)


@bp.route("/recommendations")
@member_required
def recommendations(user: Member) -> str:
    """Personalised suggestions, with a strategy picker."""
    app = core()
    strategy = request.args.get("strategy", app.recommendations.strategy.key)
    books_ = app.recommendations.recommend_for(user.id, strategy=strategy, limit=12)
    return render_template(
        "member_recommendations.html",
        user=user,
        recommendations=books_,
        strategy=strategy,
        strategies=app.recommendations.available,
        explain=lambda book: app.recommendations.explain(book, user),
    )


@bp.route("/notifications")
@member_required
def notifications(user: Member) -> str:
    """Everything the library wants to tell this member."""
    app = core()
    items = app.notifications.for_member(user.id)
    app.notifications.mark_all_read(user.id)
    return render_template("member_notifications.html", user=user, notifications=items)


@bp.route("/my-requests")
@member_required
def my_requests(user: Member) -> str:
    """Requests this member has raised."""
    app = core()
    pairs = app.requests.with_books(app.requests.for_member(user.id))
    return render_template("member_requests.html", user=user, requests=pairs)


@bp.route("/request-book/<book_id>", methods=["POST"])
@member_required
def request_book(user: Member, book_id: str) -> Response:
    """Ask a librarian to issue a book."""
    try:
        core().requests.create(book_id, user.id)
        flash("Request submitted. A librarian will review it.", "success")
    except SmartLMSError as error:
        flash(str(error), "error")
    return redirect(request.referrer or url_for("member.books"))


@bp.route("/return/<book_id>", methods=["POST"])
@member_required
def return_book(user: Member, book_id: str) -> Response:
    """Return a book."""
    try:
        txn = core().inventory.return_book(book_id, user.id)
        extra = f" Fine charged: {txn.fine}." if txn.fine else ""
        flash(f"Returned.{extra}", "success")
    except SmartLMSError as error:
        flash(str(error), "error")
    return redirect(url_for("member.my_books"))


@bp.route("/renew/<book_id>", methods=["POST"])
@member_required
def renew_book(user: Member, book_id: str) -> Response:
    """Extend a loan."""
    try:
        txn = core().inventory.renew_book(book_id, user.id)
        flash(f"Renewed until {txn.new_due_date:%d %b %Y}.", "success")
    except SmartLMSError as error:
        flash(str(error), "error")
    return redirect(url_for("member.my_books"))


@bp.route("/reserve/<book_id>", methods=["POST"])
@member_required
def reserve_book(user: Member, book_id: str) -> Response:
    """Join the queue for a title that is fully out."""
    try:
        core().inventory.reserve_book(book_id, user.id)
        flash("Reserved. You will be notified when a copy comes back.", "success")
    except SmartLMSError as error:
        flash(str(error), "error")
    return redirect(request.referrer or url_for("member.books"))
