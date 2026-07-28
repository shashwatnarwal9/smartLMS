"""Identifier generation.

The old scheme was ``f"ISS_{now:%Y%m%d%H%M%S}_{user_id}"`` used as a PRIMARY
KEY with ``INSERT OR REPLACE``: two issues to the same member inside one
second produced the same id and the second silently overwrote the first.
A random suffix removes the collision without needing a sequence table.
"""

from __future__ import annotations

from uuid import uuid4


def new_id(prefix: str) -> str:
    """Return a short, collision-resistant id such as ``ISS-3f9a1c2b4d5e``.

    Args:
        prefix: Short tag identifying the record type (``ISS``, ``RET``…).

    Returns:
        The prefixed identifier.
    """
    return f"{prefix}-{uuid4().hex[:12]}"
