import logging

from nexus.core.logging_config import configure_logging


def test_logging_configuration():
    logger = configure_logging("DEBUG")

    assert logger.name == "nexus"
    assert logger.level == logging.DEBUG
