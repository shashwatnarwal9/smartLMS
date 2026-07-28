"""Application services: orchestration between the domain and the outside world.

Services depend on ``domain`` and on the repository *ports* in
``persistence.repository`` — never on a concrete adapter and never on an
interface (tkinter/Flask). That is what lets the same ``InventoryService``
run behind the desktop app, the web app and the tests.
"""

from __future__ import annotations

from smartlms.services.analytics import Badge, BadgeService, MemberAnalytics, MemberStatistics
from smartlms.services.auth import AuthService
from smartlms.services.inventory import InventoryService, OverdueItem
from smartlms.services.notifications import Notification, NotificationService
from smartlms.services.recommendations import RecommendationEngine, RecommendationStrategy
from smartlms.services.reporting import Report, ReportGenerator, ReportSection
from smartlms.services.requests import RequestService
from smartlms.services.search import SearchEngine, SearchStrategy

__all__ = [
    "AuthService",
    "Badge",
    "BadgeService",
    "InventoryService",
    "MemberAnalytics",
    "MemberStatistics",
    "Notification",
    "NotificationService",
    "OverdueItem",
    "RecommendationEngine",
    "RecommendationStrategy",
    "Report",
    "ReportGenerator",
    "ReportSection",
    "RequestService",
    "SearchEngine",
    "SearchStrategy",
]
