"""Logging configuration using loguru."""

import sys
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from loguru import Logger

from omni_librarian.utils.paths import get_logs_path


def setup_logging(
    level: str = "INFO",
    log_to_file: bool = True,
    log_to_stderr: bool = True,
) -> None:
    """
    Configure loguru logging for omni-librarian.

    Parameters
    ----------
    level : str
        Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
    log_to_file : bool
        Whether to log to file in addition to console.
    log_to_stderr : bool
        Whether to log to stderr (required for MCP servers).

    Notes
    -----
    For MCP servers, we MUST log to stderr, not stdout, because stdout
    is used for the JSON-RPC protocol communication.
    """
    # Remove default handler
    logger.remove()

    # Console/stderr handler
    if log_to_stderr:
        logger.add(
            sys.stderr,
            level=level,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
            colorize=True,
        )

    # File handler with rotation
    if log_to_file:
        log_file = get_logs_path() / "omni-librarian.log"
        log_file.parent.mkdir(parents=True, exist_ok=True)

        logger.add(
            log_file,
            level=level,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
            rotation="10 MB",
            retention="7 days",
            compression="zip",
        )


def get_logger(name: str = "omni_librarian") -> "Logger":
    """
    Get a logger instance with the given name.

    Parameters
    ----------
    name : str
        The logger name (typically __name__).

    Returns
    -------
    logger
        The loguru logger instance.

    Notes
    -----
    Loguru uses a single global logger, so this returns the same
    logger with context binding for the name.
    """
    return logger.bind(name=name)


# Module-level convenience - import this directly
log = logger
