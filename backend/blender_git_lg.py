"""Compatibility shim for older imports.

The local YouTube service uses :mod:`backend.debug_log` directly. This module
keeps ``from backend.blender_git_lg import debug_log`` working without pulling
in the larger Blender project layout.
"""

from backend.debug_log import (
    LOGGER_NAME,
    configure_logging,
    debug_log,
    error_log,
    get_debug_level,
    get_logger,
    info_log,
    is_debug_mode,
    warning_log,
)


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
