import logging
import os


def configure_logging(level: str | None = None) -> logging.Logger:
    configured_level = (level or os.getenv("NEXUS_LOG_LEVEL", "INFO")).upper()

    numeric_level = logging.getLevelName(configured_level)

    if not isinstance(numeric_level, int):
        raise ValueError(f"Invalid logging level: {configured_level}")

    logger = logging.getLogger("nexus")
    logger.setLevel(numeric_level)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger
