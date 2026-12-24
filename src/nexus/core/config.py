import tomllib
from pathlib import Path


def validate_config(config: dict) -> None:
    required_sections = ["project", "compute", "storage"]

    for section in required_sections:
        if section not in config:
            raise ValueError(f"Missing configuration section: {section}")
        if not isinstance(config[section], dict):
            raise ValueError(f"Invalid configuration section: {section}")

    project = config["project"]
    compute = config["compute"]
    storage = config["storage"]

    for key in ["name", "version", "environment"]:
        if not isinstance(project.get(key), str) or not project[key]:
            raise ValueError(f"Invalid project setting: {key}")

    if compute.get("device") not in ["auto", "cpu", "cuda"]:
        raise ValueError("Unsupported compute device")

    if compute.get("precision") not in ["fp32", "fp16", "bf16"]:
        raise ValueError("Unsupported compute precision")

    if not isinstance(storage.get("data_root_env"), str):
        raise ValueError("Invalid storage data_root_env")


def load_config(path: Path | None = None) -> dict:
    if path is None:
        repository_root = Path(__file__).resolve().parents[3]
        path = repository_root / "configs" / "default.toml"

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(f"Configuration not found: {path}")

    with path.open("rb") as file:
        config = tomllib.load(file)

    validate_config(config)
    return config
