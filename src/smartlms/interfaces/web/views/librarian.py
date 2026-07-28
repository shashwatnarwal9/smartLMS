"""Librarian routes."""

from __future__ import annotations

from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from werkzeug.utils import secure_filename
from werkzeug.wrappers import Response

from smartlms.domain.book import ISBN, Book, Genre
from smartlms.domain.exceptions import SmartLMSError, ValidationError
from smartlms.domain.request import RequestStatus
from smartlms.domain.user import Librarian, User
from smartlms.interfaces.web.security import librarian_required, login_required
from smartlms.interfaces.web.views.public import core

bp = Blueprint("librarian", __name__, url_prefix="/librarian")

ALLOWED_EXTENSIONS = frozenset({".pdf"})


@bp.route("/dashboard")
@librarian_required
def dashboard(user: Librarian) -> str:
    """Desk overview: counts, overdue totals, pending requests."""
    app = core()
    books = app.inventory.list_books()
    overdue = app.inventory.overdue_items()
    total_fines = sum(float(item.fine) for item in overdue)
    return render_template(
        "librarian_dashboard.html",
        user=user,
        total_books=len(books),
        total_members=len(app.uow.users.list_by_role("Member")),
        total_transactions=len(app.uow.transactions.list_all()),
        pending_requests=len(app.requests.pending()),
        overdue_count=len(overdue),
        total_fines=total_fines,
        out_of_stock=[b for b in books if not b.is_available()],
        recent_transactions=app.uow.transactions.list_all()[:10],
    )


@bp.route("/books")
@librarian_required
def books(user: Librarian) -> str:
    """The whole catalogue with management actions."""
    return render_template("librarian_books.html", user=user, books=core().inventory.list_books())


@bp.route("/book-management", methods=["GET", "POST"])
@librarian_required
def book_management(user: Librarian) -> Response | str:
    """Add a book, optionally with a PDF."""
    if request.method == "POST":
        try:
            book = _book_from_form()
            core().inventory.add_book(book)
            uploaded = request.files.get("pdf_file")
            if uploaded and uploaded.filename:
                path = _save_pdf(book.id, uploaded)
                core().inventory.attach_pdf(book.id, str(path))
            flash(f"Added '{book.title}'.", "success")
        except SmartLMSError as error:
            flash(str(error), "error")
        return redirect(url_for("librarian.book_management"))
    return render_template("librarian_book_management.html", user=user, genres=list(Genre))


@bp.route("/upload-pdf/<book_id>", methods=["POST"])
@librarian_required
def upload_pdf(user: Librarian, book_id: str) -> Response:
    """Attach a PDF to an existing title."""
    try:
        book = core().inventory.get_book(book_id)
        uploaded = request.files.get("pdf_file")
        if not uploaded or not uploaded.filename:
            raise ValidationError("pdf_file", "no file selected")
        path = _save_pdf(book.id, uploaded)
        core().inventory.attach_pdf(book.id, str(path))
        flash(f"PDF uploaded for '{book.title}'.", "success")
    except SmartLMSError as error:
        flash(str(error), "error")
    return redirect(url_for("librarian.books"))


@bp.route("/delete-book/<book_id>", methods=["POST"])
@librarian_required
def delete_book(user: Librarian, book_id: str) -> Response:
    """Remove a title that has no circulation history."""
    try:
        core().inventory.delete_book(book_id)
        flash("Book deleted.", "success")
    except SmartLMSError as error:
        flash(str(error), "error")
    return redirect(url_for("librarian.books"))


@bp.route("/issue-return", methods=["GET", "POST"])
@librarian_required
def issue_return(user: Librarian) -> Response | str:
    """Issue or return at the desk."""
    if request.method == "POST":
        action = request.form.get("action", "")
        book_id = request.form.get("book_id", "").strip()
        member_id = request.form.get("member_id", "").strip()
        try:
            if action == "issue":
                txn = core().inventory.issue_book(book_id, member_id)
                flash(f"Issued, due {txn.due_date:%d %b %Y}.", "success")
            elif action == "return":
                ret = core().inventory.return_book(book_id, member_id)
                extra = f" Fine: {ret.fine}." if ret.fine else ""
                flash(f"Returned.{extra}", "success")
            else:
                flash("Choose issue or return.", "error")
        except SmartLMSError as error:
            flash(str(error), "error")
        return redirect(url_for("librarian.issue_return"))
    return render_template("librarian_issue_return.html", user=user)


@bp.route("/requests")
@librarian_required
def requests_queue(user: Librarian) -> str:
    """Pending and historical member requests."""
    app = core()
    wanted = request.args.get("status", "Pending")
    status = None if wanted == "All" else RequestStatus(wanted)
    pairs = app.requests.with_books(app.requests.list_all(status))
    rows = [
        {"request": req, "book": book, "member": app.uow.users.get(req.member_id)}
        for req, book in pairs
    ]
    return render_template(
        "librarian_requests.html", user=user, requests=rows, status_filter=wanted
    )


@bp.route("/approve-request/<request_id>", methods=["POST"])
@librarian_required
def approve_request(user: Librarian, request_id: str) -> Response:
    """Approve a request and issue the book."""
    try:
        core().requests.approve(request_id, user.id)
        user.audit("request_approved", request_id=request_id)
        flash("Request approved and book issued.", "success")
    except SmartLMSError as error:
        flash(str(error), "error")
    return redirect(url_for("librarian.requests_queue"))


@bp.route("/reject-request/<request_id>", methods=["POST"])
@librarian_required
def reject_request(user: Librarian, request_id: str) -> Response:
    """Turn a request down."""
    try:
        core().requests.reject(request_id, request.form.get("reason", "").strip())
        flash("Request rejected.", "info")
    except SmartLMSError as error:
        flash(str(error), "error")
    return redirect(url_for("librarian.requests_queue"))


@bp.route("/overdue-members")
@librarian_required
def overdue_members(user: Librarian) -> str:
    """Who is late, and how much they owe."""
    return render_template(
        "librarian_overdue_members.html",
        user=user,
        overdue_members=core().notifications.overdue_by_member(),
    )


@bp.route("/reports")
@librarian_required
def reports(user: Librarian) -> str:
    """Generate a report.

    ``Librarian.generate_report`` delegates to the composed generator and
    records the action in the librarian's audit log.
    """
    kind = request.args.get("type", "")
    report = user.generate_report(core().reports, kind) if kind else None
    return render_template("librarian_reports.html", user=user, report=report, report_type=kind)


@bp.route("/download-pdf/<book_id>", endpoint="download_pdf")
@login_required
def download_pdf(user: User, book_id: str) -> Response:
    """Download a book's PDF.

    Requires a login (the previous version had no check at all, so anyone
    could enumerate ids and take every file) and refuses any stored path that
    escapes the upload directory.
    """
    book = core().inventory.get_book(book_id)
    if not book.pdf_path:
        flash("No PDF is attached to that title.", "error")
        return redirect(request.referrer or url_for("public.index"))
    upload_root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target = (upload_root / Path(book.pdf_path).name).resolve()
    if upload_root not in target.parents or not target.is_file():
        current_app.logger.warning("Refusing PDF outside upload dir: %s", book.pdf_path)
        abort(404)
    return send_file(target, as_attachment=True, download_name=target.name)


def _book_from_form() -> Book:
    """Build a Book from the add-book form, validating as we go."""
    form = request.form
    try:
        year = int(form.get("year") or 0)
        copies = int(form.get("copies") or 1)
    except ValueError as exc:
        raise ValidationError("year/copies", "must be whole numbers") from exc
    return Book(
        book_id=form.get("book_id", "").strip(),
        title=form.get("title", "").strip(),
        author=form.get("author", "").strip(),
        isbn=ISBN(form.get("isbn", "").strip()),
        genre=Genre.parse(form.get("genre")),
        publication_year=year,
        total_copies=copies,
        description=form.get("description", "").strip(),
        created_at=core().clock.now(),
    )


def _save_pdf(book_id: str, uploaded: object) -> Path:
    """Store an uploaded PDF safely inside the upload directory."""
    filename = secure_filename(getattr(uploaded, "filename", "") or "")
    if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValidationError("pdf_file", "only .pdf files are accepted")
    upload_root = Path(current_app.config["UPLOAD_FOLDER"])
    upload_root.mkdir(parents=True, exist_ok=True)
    target = upload_root / f"{secure_filename(book_id)}_{filename}"
    uploaded.save(target)  # type: ignore[attr-defined]
    return target
