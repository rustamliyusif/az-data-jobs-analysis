import json
from pathlib import Path

QUALITY_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "quality.json"


def main() -> None:
    failed = json.loads(QUALITY_PATH.read_text(encoding="utf-8"))["failed_sources"]
    for source in failed:
        print(f"::error title=Empty source::{source} returned no vacancies today")
    if failed:
        raise SystemExit(f"Sources without data: {', '.join(failed)}")
    print("All sources returned vacancies")


if __name__ == "__main__":
    main()
