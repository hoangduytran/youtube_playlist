"""Tests for local backend logging helpers."""

import importlib
import logging

from backend import debug_log


def test_debug_log_module_imports_without_external_project() -> None:
    module = importlib.import_module("backend.debug_log")

    assert module.LOGGER_NAME == "youtube_review"


def test_blender_git_lg_shim_uses_local_debug_log() -> None:
    shim = importlib.import_module("backend.blender_git_lg")

    assert shim.debug_log is debug_log.debug_log


def test_configure_logging_returns_service_logger() -> None:
    logger = debug_log.configure_logging()

    assert logger.name == debug_log.LOGGER_NAME
    assert logger.level in {logging.DEBUG, logging.INFO, logging.WARNING, logging.ERROR}
