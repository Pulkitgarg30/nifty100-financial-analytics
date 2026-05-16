"""
Shared logging factory for the ETL pipeline.

Usage in any module:
    from utils.logger import get_logger
    logger = get_logger(__name__)
"""

import io
import logging
import sys
from pathlib import Path


def get_logger(name: str) -> logging.Logger:
    """
    Return a named logger with a console handler and a file handler.

    The log level and log directory are read from config.settings so that
    this function can be called before any other module initialisation.
    Both handlers use the same format; the file handler appends to etl.log.
    """
    # Import here to avoid circular imports during early initialisation.
    from config.settings import LOG_DIR, LOG_LEVEL

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    if logger.handlers:
        # Already configured — return as-is to avoid duplicate handlers.
        return logger

    logger.setLevel(LOG_LEVEL)

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)-30s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Wrap stdout in a UTF-8 writer so Unicode characters don't crash on
    # Windows consoles that default to cp1252.
    utf8_stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True
    )
    console_handler = logging.StreamHandler(utf8_stdout)
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)

    file_handler = logging.FileHandler(LOG_DIR / "etl.log", encoding="utf-8")
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    return logger
