"""Compatibility shim: ``python web_app.py`` runs the Flask app.

The real entry point is ``smartlms.interfaces.web.create_app``; this file
exists so the command documented in older notes keeps working. Prefer
``smartlms web``.

``app`` is exported at module level so WSGI servers can find it
(``gunicorn web_app:app``).
"""

from __future__ import annotations

import sys

from smartlms.__main__ import main
from smartlms.interfaces.web import create_app

app = create_app()

if __name__ == "__main__":
    sys.exit(main(["web"]))
