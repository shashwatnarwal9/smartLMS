"""Public routes: login, registration, logout, theme, password change."""

from __future__ import annotations

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.wrappers import Response

from smartlms.app import SmartLMS
from smartlms.domain.exceptions import AuthenticationError, SmartLMSError
from smartlms.domain.user import Member, User
from smartlms.interfaces.web.security import (
    current_user,
    login_required,
    login_user,
    logout_user,
)

bp = Blueprint("public", __name__)


def core() -> SmartLMS:
    """The application core attached to this Flask app."""
    app: SmartLMS = current_app.extensions["smartlms"]
    return app


def home_for(user: User) -> str:
    """Where a user lands after logging in."""
    return url_for("member.dashboard" if isinstance(user, Member) else "librarian.dashboard")


@bp.route("/")
def index() -> Response:
    """Send visitors to their dashboard or the login page."""
    user = current_user()
    return redirect(home_for(user) if user else url_for("public.login"))


@bp.route("/login", methods=["GET", "POST"])
def login() -> Response | str:
    """Log in.

    The failure message never distinguishes "no such user" from "wrong
    password", and no longer advertises the seeded credentials.
    """
    if request.method == "POST":
        user_id = request.form.get("user_id", "").strip()
        password = request.form.get("password", "")
        try:
            user = core().auth.authenticate(user_id, password)
        except AuthenticationError:
            flash("Invalid user ID or password.", "error")
            return render_template("login.html")
        login_user(user)
        if user.must_change_password:
            flash("Please choose a new password before continuing.", "info")
            return redirect(url_for("public.change_password"))
        flash(f"Welcome back, {user.name}!", "success")
        return redirect(home_for(user))
    return render_template("login.html")


@bp.route("/register", methods=["GET", "POST"])
def register() -> Response | str:
    """Enrol a new member."""
    if request.method == "POST":
        try:
            core().auth.register_member(
                user_id=request.form.get("user_id", ""),
                name=request.form.get("name", ""),
                email=request.form.get("email", ""),
                password=request.form.get("password", ""),
                membership_type=request.form.get("membership_type", "Standard"),
            )
        except SmartLMSError as error:
            flash(str(error), "error")
            return render_template("register.html")
        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("public.login"))
    return render_template("register.html")


@bp.route("/logout")
def logout() -> Response:
    """Log out."""
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for("public.login"))


@bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password(user: User) -> Response | str:
    """Change your own password (forced for seeded accounts)."""
    if request.method == "POST":
        try:
            core().auth.change_password(
                user.id,
                request.form.get("current_password", ""),
                request.form.get("new_password", ""),
            )
        except SmartLMSError as error:
            flash(str(error), "error")
            return render_template("change_password.html", user=user)
        flash("Password updated.", "success")
        return redirect(home_for(user))
    return render_template("change_password.html", user=user)


@bp.route("/toggle-theme", methods=["POST"])
@login_required
def toggle_theme(user: User) -> Response:
    """Flip between the light and dark themes."""
    new_theme = "dark" if user.theme_preference == "light" else "light"
    core().auth.set_theme(user.id, new_theme)
    session["theme"] = new_theme
    return redirect(request.referrer or url_for("public.index"))
