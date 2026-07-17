"""
GSM State Machine Studio
========================
Main entry point for the application.

Usage:
    python main.py
"""

import sys
import logging
from pathlib import Path

# Ensure the GSMStudio root is on sys.path regardless of how the script is invoked.
_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _configure_logging() -> None:
    """Configure root logger with a structured format."""
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def main() -> None:
    _configure_logging()
    log = logging.getLogger(__name__)
    log.info("Starting GSM State Machine Studio")

    # Import here so logging is configured first.
    from gsm_studio.app.application import GsmStudioApplication

    app = GsmStudioApplication(sys.argv)
    exit_code = app.exec()
    log.info("Application exited with code %d", exit_code)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
