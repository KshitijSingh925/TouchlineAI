import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[3]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"


def read_json(
    relative_path: str,
    source_dir: Path = RAW_DATA_DIR,
) -> list[dict[str, Any]]:
    file_path = source_dir / relative_path

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Source data not found: {file_path}"
        )

    with file_path.open(encoding="utf-8") as file:
        records = json.load(file)

    if not isinstance(records, list):
        raise ValueError(
            f"Expected a list of records in {file_path}"
        )

    if not all(
        isinstance(record, dict)
        for record in records
    ):
        raise ValueError(
            f"Invalid record structure in {file_path}"
        )

    return records