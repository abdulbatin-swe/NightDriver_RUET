"""Structured logging setup that never interferes with HTTP responses."""

import logging
import sys


def configure_logging(level_name: str = "INFO") -> logging.Logger:
    """Configure application logger writing to stderr."""
    level = getattr(logging, level_name.upper(), logging.INFO)
    logger = logging.getLogger("night_watch")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger


logger = configure_logging()
