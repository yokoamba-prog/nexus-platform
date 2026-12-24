import platform
import sys


def collect_environment_report() -> dict:
    report = {
        "python": sys.version,
        "platform": platform.platform(),
        "cuda_available": False,
        "gpu": None,
        "vram_gb": None,
        "pytorch": None,
        "cuda_version": None,
    }

    try:
        import torch

        report["pytorch"] = torch.__version__
        report["cuda_available"] = torch.cuda.is_available()
        report["cuda_version"] = torch.version.cuda

        if torch.cuda.is_available():
            gpu = torch.cuda.get_device_properties(0)

            report["gpu"] = gpu.name
            report["vram_gb"] = round(gpu.total_memory / (1024**3), 2)

    except ImportError:
        report["error"] = "PyTorch is not installed."

    return report
