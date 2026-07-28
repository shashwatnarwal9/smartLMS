"""Flask application factory.

The old module built eleven collaborators and opened a database at import
time, which made the app impossible to test and impossible to configure.
Here nothing happens until :func:`create_app` is called, and everything it
needs arrives as arguments.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from flask import Flask, render_template

from smartlms.app import SmartLMS
from smartlms.config import Settings, get_settings
from smartlms.domain.exceptions import SmartLMSError
from smartlms.interfaces.web.security import csrf_token, verify_csrf
from smartlms.logging_setup import configure_logging


def create_app(
    smartlms: SmartLMS | None = None,
    settings: Settings | None = None,
    **overrides: Any,
) -> Flask:
    """Build the Flask app.

    Args:
        smartlms: A pre-built application core (tests pass an in-memory one).
        settings: Settings to use; read from the environment when omitted.
        **overrides: Extra Flask config, e.g. ``TESTING=True``.

    Returns:
        The configured Flask application.
    """
    resolved = settings or (smartlms.settings if smartlms else get_settings())
    configure_logging(resolved.log_level, resolved.log_file)
    core = smartlms or SmartLMS.from_settings(resolved)

    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.update(
        SECRET_KEY=resolved.secret_key,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=resolved.session_cookie_secure,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=resolved.session_lifetime_minutes),
        MAX_CONTENT_LENGTH=resolved.max_upload_bytes,
        UPLOAD_FOLDER=str(resolved.upload_path),
    )
    app.config.update(overrides)
    app.extensions["smartlms"] = core

    if not resolved.secret_key_from_env:
        app.logger.warning(
            "SMARTLMS_SECRET_KEY is not set - using a random key. Sessions will not "
            "survive a restart. Set it in .env before deploying."
        )

    app.before_request(verify_csrf)

    from smartlms.interfaces.web.views.librarian import bp as librarian_bp
    from smartlms.interfaces.web.views.member import bp as member_bp
    from smartlms.interfaces.web.views.public import bp as public_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(member_bp)
    app.register_blueprint(librarian_bp)

    @app.context_processor
    def inject_globals() -> dict[str, Any]:
        """Make the CSRF token, user and theme available to every template."""
        from smartlms.interfaces.web.security import current_user
        from smartlms.interfaces.web.theme import palette

        user = current_user()
        theme_name = user.theme_preference if user else "light"
        return {
            "csrf_token": csrf_token,
            "current_user": user,
            "theme_name": theme_name,
            "theme": palette(theme_name),
        }

    @app.errorhandler(SmartLMSError)
    def handle_domain_error(error: SmartLMSError) -> tuple[str, int]:
        """Turn a domain error into a friendly page instead of a stack trace."""
        app.logger.info("Domain error: %s", error)
        return render_template("error.html", message=str(error), code=400), 400

    @app.errorhandler(404)
    def handle_404(error: Exception) -> tuple[str, int]:
        """Not found."""
        return render_template("error.html", message="Page not found.", code=404), 404

    @app.errorhandler(500)
    def handle_500(error: Exception) -> tuple[str, int]:
        """Internal error - never leak the exception text to the browser."""
        app.logger.exception("Unhandled error")
        return (
            render_template(
                "error.html", message="Something went wrong. Please try again.", code=500
            ),
            500,
        )

    return app


def main() -> None:
    """Run the development server (``python web_app.py``)."""
    settings = get_settings()
    app = create_app(settings=settings)
    app.run(host=settings.web_host, port=settings.web_port, debug=settings.debug)


if __name__ == "__main__":  # pragma: no cover
    main()
