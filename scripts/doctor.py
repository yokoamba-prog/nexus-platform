import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"


def main() -> int:
    if not SOURCE.is_dir():
        print(
            f"NEXUS source directory not found: {SOURCE}",
            file=sys.stderr,
        )
        return 1

    if str(SOURCE) not in sys.path:
        sys.path.insert(0, str(SOURCE))

    from nexus.compute.diagnostics import collect_environment_report

    try:
        report = collect_environment_report()
        print(json.dumps(report, indent=4))

        if not report.get("python") or report.get("error"):
            return 1

        return 0

    except Exception as exc:
        print(
            f"NEXUS environment diagnostic failed: {exc}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
