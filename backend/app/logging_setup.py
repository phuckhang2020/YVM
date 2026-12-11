"""Logging to the console and to {YVM_DATA_DIR}/logs/{name}.log (rotated, UTF-8).

The log files let you (or Claude) read what happened after the console window is closed.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler

from app.config import get_settings

FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def setup_logging(name: str) -> None:
    # Windows consoles often use cp1252: never crash on Vietnamese text in a print or log line.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError):
            pass

    logger = logging.getLogger("yvm")
    if getattr(logger, "_yvm_configured", False):
        return
    logger.setLevel(logging.INFO)
    logger.propagate = False

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(FORMAT))
    logger.addHandler(console)

    log_dir = get_settings().data_dir / "logs"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(log_dir / f"{name}.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(FORMAT))
        logger.addHandler(file_handler)
    except OSError as exc:
        logger.warning("Cannot write log file in %s: %s", log_dir, exc)

    logger._yvm_configured = True  # type: ignore[attr-defined]
