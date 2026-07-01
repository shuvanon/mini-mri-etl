"""Small logging helper shared by the CLI and pipeline."""

from __future__ import annotations

import logging
from pathlib import Path

_CONFIGURED = False


def configure_logging(log_file: Path | None = None, level: str = "INFO") -> logging.Logger:
    """Configure root logging once and return the package logger.

    Logs are emitted to stderr and, when ``log_file`` is given, also appended to
    that file. Calling this more than once is a no-op so library import order
    cannot accidentally reconfigure handlers.
    """
    logger = logging.getLogger("mri_etl")
    global _CONFIGURED
    if _CONFIGURED:
        return logger

    logger.setLevel(level.upper())
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")

    stream = logging.StreamHandler()
    stream.setFormatter(fmt)
    logger.addHandler(stream)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)

    logger.propagate = False
    _CONFIGURED = True
    return logger
