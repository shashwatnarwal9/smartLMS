"""Private helpers for the SmartLMS package.

The leading underscore marks this package as **internal**: it is not part of
the public API, carries no compatibility promise, and nothing outside
``smartlms`` should import it. Python does not enforce that — the underscore
is a signal to humans and to tools (``from smartlms._internal import *`` is
skipped by star-imports, and documentation generators hide it).

Modules here are stdlib-only and side-effect free so any layer may use them
without violating the ``interfaces -> services -> domain`` dependency rule.
"""

from __future__ import annotations

__all__: list[str] = []
