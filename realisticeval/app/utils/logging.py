"""Consistent application logging."""

import logging
import os


def configure_logging() -> None:
    """Configure root logging from REALISTICEVAL_LOG_LEVEL."""

    logging.basicConfig(
        level=os.getenv("REALISTICEVAL_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
