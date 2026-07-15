"""Local logging helpers for the YouTube playlist service."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional


LOGGER_NAME = "youtube_review"
TRUE_VALUES = {"1", "true", "yes", "on"}
DEFAULT_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def is_debug_mode() -> bool:
    """Return whether verbose debug logging is enabled."""

    return os.getenv("DEBUG", "").strip().lower() in TRUE_VALUES


def get_debug_level() -> str:
    """Return the configured logging level name."""

    if is_debug_mode():
        return os.getenv("DEBUG_LEVEL", "DEBUG").strip().upper()
    return os.getenv("LOG_LEVEL", "INFO").strip().upper()


def get_logger() -> logging.Logger:
    """Return the service logger."""

    return logging.getLogger(LOGGER_NAME)


def configure_logging(log_file: Optional[Path] = None) -> logging.Logger:
    """Configure console and optional file logging for the local app."""

    level = resolve_log_level(get_debug_level())
    logger = get_logger()
    logger.setLevel(level)
    logger.propagate = False
    if not logger.handlers:
        logger.addHandler(create_console_handler(level))
        file_handler = create_file_handler(level, log_file)
        if file_handler is not None:
            logger.addHandler(file_handler)
    update_handler_levels(logger, level)
    suppress_noisy_loggers()
    return logger


def resolve_log_level(level_name: str) -> int:
    """Resolve a logging level name, falling back to INFO."""

    level = logging.getLevelName(level_name)
    if isinstance(level, int):
        return level
    return logging.INFO


def create_console_handler(level: int) -> logging.Handler:
    """Create a console logging handler."""

    handler = logging.StreamHandler()
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter(DEFAULT_LOG_FORMAT))
    return handler


def create_file_handler(level: int, log_file: Optional[Path]) -> Optional[logging.Handler]:
    """Create a file logging handler when LOG_FILE is configured."""

    path = log_file or get_log_file_from_env()
    if path is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter(DEFAULT_LOG_FORMAT))
    return handler


def get_log_file_from_env() -> Optional[Path]:
    """Return the optional local log file path."""

    value = os.getenv("LOG_FILE", "").strip()
    if not value:
        return None
    return Path(value).expanduser()


def update_handler_levels(logger: logging.Logger, level: int) -> None:
    """Keep existing logger handlers aligned with the configured level."""

    for handler in logger.handlers:
        handler.setLevel(level)


def suppress_noisy_loggers() -> None:
    """Reduce chatter from third-party HTTP libraries."""

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("googleapiclient.discovery_cache").setLevel(logging.ERROR)


def debug_log(message: str, *args: object, **kwargs: object) -> None:
    """Write a debug log message through the local service logger."""

    configure_logging().debug(message, *args, **kwargs)


def info_log(message: str, *args: object, **kwargs: object) -> None:
    """Write an info log message through the local service logger."""

    configure_logging().info(message, *args, **kwargs)


def warning_log(message: str, *args: object, **kwargs: object) -> None:
    """Write a warning log message through the local service logger."""

    configure_logging().warning(message, *args, **kwargs)


def error_log(message: str, *args: object, **kwargs: object) -> None:
    """Write an error log message through the local service logger."""

    configure_logging().error(message, *args, **kwargs)


__all__ = [
    "LOGGER_NAME",
    "configure_logging",
    "debug_log",
    "error_log",
    "get_debug_level",
    "get_logger",
    "info_log",
    "is_debug_mode",
    "warning_log",
]
