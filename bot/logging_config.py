"""
logging_config.py — Structured logging setup for the trading bot.

Sets up two handlers:
  - RotatingFileHandler  → logs/trading_bot.log (DEBUG+)
  - StreamHandler        → console (INFO+, via Rich)
"""

import logging
import os
from logging.handlers import RotatingFileHandler

from rich.logging import RichHandler

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
LOG_FILE = os.path.join(LOG_DIR, "trading_bot.log")

# File format — verbose, machine-parseable
FILE_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def get_logger(name: str) -> logging.Logger:
    """
    Return a configured logger for the given module name.
    Safe to call multiple times — handlers are only added once.
    """
    os.makedirs(LOG_DIR, exist_ok=True)

    logger = logging.getLogger(name)

    if logger.handlers:
        # Already configured — avoid duplicate handlers
        return logger

    logger.setLevel(logging.DEBUG)

    # ── File Handler (DEBUG and above) ───────────────────────────────────────
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(FILE_FORMAT, datefmt=DATE_FORMAT))

    # ── Console Handler (INFO and above, via Rich) ───────────────────────────
    console_handler = RichHandler(
        level=logging.INFO,
        rich_tracebacks=True,
        show_time=False,
        show_path=False,
    )

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger
