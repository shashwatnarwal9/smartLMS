"""SmartLMS — Smart Library Management System.

A layered library manager: pure domain entities, services that orchestrate
them, storage behind ports and adapters, and thin desktop/web interfaces.

Typical use::

    from smartlms import SmartLMS

    app = SmartLMS.from_settings()
    app.inventory.issue_book("B001", "member1")

Only the façade and the version are exported here; reach into
``smartlms.domain`` / ``smartlms.services`` for the building blocks.
"""

from __future__ import annotations

from smartlms.app import SmartLMS
from smartlms.config import Settings, get_settings

__version__ = "2.0.0"

__all__ = ["Settings", "SmartLMS", "__version__", "get_settings"]
