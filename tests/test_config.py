import pytest

from nexus.core.config import load_config, validate_config


def test_default_config_loads():
    config = load_config()

    assert config["project"]["name"] == "NEXUS"
    assert config["compute"]["device"] == "auto"


def test_invalid_compute_device_is_rejected():
    config = {
        "project": {"name": "NEXUS", "version": "0.1.0", "environment": "development"},
        "compute": {"device": "invalid", "precision": "bf16"},
        "storage": {"data_root_env": "NEXUS_DATA_DIR"},
    }

    with pytest.raises(ValueError):
        validate_config(config)
