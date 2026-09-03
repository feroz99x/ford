import logging
import sys

_stdout_handler = None


def _get_stdout_handler():
    """Return a shared stdout handler (created once)."""
    global _stdout_handler
    if _stdout_handler is None:
        _stdout_handler = logging.StreamHandler(sys.stdout)
    return _stdout_handler


def setup_logging(level=logging.INFO):
    """Set root logger level for Fluent Bit collection.

    KubernetesExecutor pods need logs on stdout so Fluent Bit can ship them
    to the log backend. Individual module loggers obtain a stdout handler
    via get_logger() with propagate=False so each message appears only once.
    """
    root_logger = logging.getLogger()
    if root_logger.level > level or root_logger.level == logging.NOTSET:
        root_logger.setLevel(level)


def get_logger(name, level=logging.INFO):
    """Return a named logger that writes to stdout without propagating.

    Using propagate=False prevents the log record from also being captured
    by Airflow's root-level handler, which would produce a duplicate entry
    under source=task.stdout.
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.addHandler(_get_stdout_handler())
    logger.propagate = False
    if logger.level > level or logger.level == logging.NOTSET:
        logger.setLevel(level)
    return logger
