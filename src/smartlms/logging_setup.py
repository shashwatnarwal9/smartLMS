"""The one place logging is configured.

Library code calls ``logging.getLogger(__name__)`` and nothing else — no
handlers, no ``print()``. Only an entry point (desktop, web, CLI, tests) calls
:func:`configure_logging`, so importing SmartLMS never has the side effect of
grabbing the root logger or creating a file.
"""

from __future__ import annotations

import logging
from pathlib import Path

_CONFIGURED = False
FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def configure_logging(level: str = "INFO", log_file: str | None = None) -> logging.Logger:
    """Configure the ``smartlms`` logger once and return it.

    Args:
        level: Level name, e.g. ``"DEBUG"``.
        log_file: Optional path; when given, logs go to the file as well as
            the console.

    Returns:
        The package logger.
    """
    global _CONFIGURED
    logger = logging.getLogger("smartlms")
    if _CONFIGURED:
        return logger

    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    formatter = logging.Formatter(FORMAT, datefmt=DATE_FORMAT)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    if log_file:
        path = Path(log_file).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    logger.propagate = False
    _CONFIGURED = True
    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger, e.g. ``get_logger(__name__)``."""
    return logging.getLogger(name)


def reset_logging() -> None:
    """Undo configuration (used by tests)."""
    global _CONFIGURED
    logger = logging.getLogger("smartlms")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    _CONFIGURED = False
