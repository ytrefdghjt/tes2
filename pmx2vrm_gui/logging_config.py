"""Logging configuration for the PMX to VRM converter."""

from __future__ import annotations

import logging
from pathlib import Path


DEFAULT_LOG_NAME = "pmx2vrm"


def configure_logging(log_dir: Path) -> Path:
    """Configure logging for the application.

    Args:
        log_dir: Directory where log files are written.

    Returns:
        Path to the log file used by the logger.
    """
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "pmx2vrm.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
    return log_file
