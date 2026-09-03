"""Unit tests for include.logging_config.

Pure-stdlib logging helpers (no Airflow / GCP), so these run in any image.
Each test resets the module's shared handler and the touched logger state so
the suite stays order-independent.
"""
import logging

import pytest

from include import logging_config


@pytest.fixture(autouse=True)
def _reset_logging_state():
    """Reset the shared stdout handler and root level around every test."""
    original_root_level = logging.getLogger().level
    logging_config._stdout_handler = None
    yield
    logging_config._stdout_handler = None
    logging.getLogger().setLevel(original_root_level)


def test_get_stdout_handler_is_created_once_and_shared():
    first = logging_config._get_stdout_handler()
    second = logging_config._get_stdout_handler()
    assert first is second
    assert isinstance(first, logging.StreamHandler)


def test_get_logger_configures_named_logger_without_propagation():
    logger = logging_config.get_logger("cap.test.one")
    assert logger.name == "cap.test.one"
    assert logger.propagate is False
    assert logger.level == logging.INFO
    assert len(logger.handlers) == 1


def test_get_logger_does_not_duplicate_handlers_on_repeat_calls():
    first = logging_config.get_logger("cap.test.two")
    handler_count = len(first.handlers)
    second = logging_config.get_logger("cap.test.two")
    assert first is second
    assert len(second.handlers) == handler_count


def test_get_logger_respects_custom_level():
    logger = logging_config.get_logger("cap.test.three", level=logging.DEBUG)
    assert logger.level == logging.DEBUG


def test_setup_logging_raises_root_level_when_unset():
    root = logging.getLogger()
    root.setLevel(logging.NOTSET)
    logging_config.setup_logging(logging.INFO)
    assert root.level == logging.INFO


def test_setup_logging_lowers_root_level_when_currently_higher():
    root = logging.getLogger()
    root.setLevel(logging.ERROR)
    logging_config.setup_logging(logging.INFO)
    assert root.level == logging.INFO


def test_setup_logging_leaves_already_verbose_root_level_untouched():
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    logging_config.setup_logging(logging.INFO)
    assert root.level == logging.DEBUG
