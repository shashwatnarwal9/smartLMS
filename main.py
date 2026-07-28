"""Compatibility shim: ``python main.py`` launches the desktop app.

The real entry point is ``smartlms.__main__``; this file exists so the
command documented in older notes keeps working. Prefer ``smartlms desktop``
or ``python -m smartlms``.
"""

from __future__ import annotations

import sys

from smartlms.__main__ import main

if __name__ == "__main__":
    sys.exit(main(["desktop"]))
