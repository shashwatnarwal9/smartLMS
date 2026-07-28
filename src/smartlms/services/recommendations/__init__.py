"""Recommendation strategies — one per module, plus an optional neural one.

``neural`` is imported lazily by :func:`load_neural_strategy` so that
importing this package never requires torch.
"""

from __future__ import annotations

import logging

from smartlms.services.recommendations.base import RecommendationStrategy
from smartlms.services.recommendations.collaborative import CollaborativeStrategy
from smartlms.services.recommendations.engine import RecommendationEngine
from smartlms.services.recommendations.genre import GenreStrategy
from smartlms.services.recommendations.hybrid import HybridStrategy
from smartlms.services.recommendations.popularity import PopularityStrategy
from smartlms.services.recommendations.recent import RecentAdditionsStrategy

logger = logging.getLogger(__name__)

__all__ = [
    "CollaborativeStrategy",
    "GenreStrategy",
    "HybridStrategy",
    "PopularityStrategy",
    "RecentAdditionsStrategy",
    "RecommendationEngine",
    "RecommendationStrategy",
    "torch_available",
]


def torch_available() -> bool:
    """True when the optional ``[ml]`` extra is installed."""
    from smartlms.services.recommendations.neural import TORCH_AVAILABLE

    return TORCH_AVAILABLE
