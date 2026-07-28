"""Search strategies — one per module, interchangeable at runtime."""

from __future__ import annotations

from smartlms.services.search.author import AuthorSearch
from smartlms.services.search.base import SearchStrategy
from smartlms.services.search.combined import CombinedSearch
from smartlms.services.search.engine import SearchEngine
from smartlms.services.search.genre import GenreSearch
from smartlms.services.search.isbn import IsbnSearch
from smartlms.services.search.title import TitleSearch

__all__ = [
    "AuthorSearch",
    "CombinedSearch",
    "GenreSearch",
    "IsbnSearch",
    "SearchEngine",
    "SearchStrategy",
    "TitleSearch",
]
