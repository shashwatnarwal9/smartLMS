"""Colour palettes for the web interface.

Presentation lives with the presentation layer. The previous version kept
these dictionaries in ``utils/theme_manager.py`` next to the database code,
and saving a preference rewrote the entire user record; now the preference is
an attribute on the ``User`` entity and these palettes are just CSS values.
"""

from __future__ import annotations

LIGHT = {
    "bg_primary": "#f8fafc",
    "bg_secondary": "#ffffff",
    "bg_card": "#ffffff",
    "fg_primary": "#0f172a",
    "fg_secondary": "#475569",
    "accent": "#3b82f6",
    "success": "#16a34a",
    "warning": "#f59e0b",
    "error": "#dc2626",
    "border": "#e2e8f0",
    "header_bg": "#1e293b",
    "header_fg": "#f8fafc",
    "button_bg": "#3b82f6",
    "button_fg": "#ffffff",
}

DARK = {
    "bg_primary": "#0f172a",
    "bg_secondary": "#1e293b",
    "bg_card": "#1e293b",
    "fg_primary": "#e2e8f0",
    "fg_secondary": "#94a3b8",
    "accent": "#60a5fa",
    "success": "#22c55e",
    "warning": "#fbbf24",
    "error": "#f87171",
    "border": "#334155",
    "header_bg": "#020617",
    "header_fg": "#e2e8f0",
    "button_bg": "#3b82f6",
    "button_fg": "#ffffff",
}

THEMES = {"light": LIGHT, "dark": DARK}


def palette(name: str) -> dict[str, str]:
    """Return the palette for ``name``, falling back to light."""
    return THEMES.get(name, LIGHT)
