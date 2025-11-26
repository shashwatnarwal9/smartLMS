"""
Managers package for SmartLMS
Contains management classes for business logic
"""

from .inventory_manager import InventoryManager
from .notification_manager import NotificationManager
from .report_generator import ReportGenerator
from .book_recommendation_engine import BookRecommendationEngine
from .member_analytics import MemberAnalytics
from .gamification_helper import GamificationHelper

__all__ = [
    'InventoryManager',
    'NotificationManager',
    'ReportGenerator',
    'BookRecommendationEngine',
    'MemberAnalytics',
    'GamificationHelper'
]

