import os
from pathlib import Path


def get_data_root() -> Path:
    configured = os.getenv("NEXUS_DATA_DIR")

    if configured:
        return Path(configured).expanduser()

    colab_path = Path("/content/drive/MyDrive/NEXUS")

    if colab_path.exists():
        return colab_path

    return Path.home() / ".nexus"


def ensure_data_directories() -> Path:
    root = get_data_root()

    directories = [
        "datasets/raw",
        "datasets/processed",
        "experiments",
        "models/checkpoints",
        "models/registry",
        "artifacts",
        "logs",
        "reports",
        "backups",
    ]

    root.mkdir(parents=True, exist_ok=True)

    for directory in directories:
        (root / directory).mkdir(parents=True, exist_ok=True)

    return root
