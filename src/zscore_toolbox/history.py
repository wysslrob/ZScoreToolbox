"""Measurement history persistence for screenshots and CSV rows."""

from __future__ import annotations

import csv
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image


CSV_FIELDS = [
    "timestamp",
    "mode",
    "symbol",
    "timeframe",
    "measurement_type",
    "source_file",
    "screenshot_file",
    "z_score",
    "mean",
    "standard_deviation",
    "current_value",
    "lookback",
    "sign_policy",
    "interpretation",
    "notes",
]

DEFAULT_HISTORY_ROOT = Path.home() / "Documents" / "ZScoreToolboxHistory"


@dataclass(frozen=True)
class SavedMeasurement:
    """Paths created or updated by a measurement save."""

    day_dir: Path
    csv_path: Path
    screenshot_path: Path | None
    source_path: Path | None


def get_history_root(history_root: Path | None = None) -> Path:
    """Return the configured measurement history root."""
    return history_root if history_root is not None else DEFAULT_HISTORY_ROOT


def dated_history_dir(timestamp: datetime, history_root: Path | None = None) -> Path:
    """Return the day directory for a timestamp."""
    root = get_history_root(history_root)
    return root / f"{timestamp:%Y}" / f"{timestamp:%Y-%m}" / f"{timestamp:%Y-%m-%d}"


def sanitize_filename_part(value: str | None, fallback: str = "unknown") -> str:
    """Make a value safe enough for a Windows filename segment."""
    text = (value or "").strip() or fallback
    safe = []
    for char in text:
        if char.isalnum() or char in ("-", "_", "."):
            safe.append(char)
        elif char in (" ", "/", "\\", ":"):
            safe.append("-")
    cleaned = "".join(safe).strip("-_.")
    return cleaned or fallback


def artifact_stem(
    timestamp: datetime,
    symbol: str | None,
    timeframe: str | None,
    measurement_type: str | None,
) -> str:
    """Build a stable artifact filename stem."""
    return "_".join(
        [
            f"{timestamp:%Y%m%d-%H%M%S}",
            sanitize_filename_part(symbol),
            sanitize_filename_part(timeframe),
            sanitize_filename_part(measurement_type, fallback="zscore"),
        ]
    )


def append_measurement_row(csv_path: Path, row: dict[str, Any]) -> None:
    """Append a normalized measurement row and create the CSV header if needed."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not csv_path.exists() or csv_path.stat().st_size == 0
    normalized = {field: row.get(field, "") for field in CSV_FIELDS}
    with csv_path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(normalized)


def save_measurement(
    row: dict[str, Any],
    *,
    screenshot: Image.Image | None = None,
    source_file: Path | None = None,
    copy_source: bool = False,
    history_root: Path | None = None,
    timestamp: datetime | None = None,
) -> SavedMeasurement:
    """Save a measurement row plus optional screenshot and source CSV."""
    saved_at = timestamp or datetime.now()
    day_dir = dated_history_dir(saved_at, history_root)
    day_dir.mkdir(parents=True, exist_ok=True)

    timestamp_text = saved_at.isoformat(timespec="seconds")
    row = dict(row)
    row.setdefault("timestamp", timestamp_text)

    stem = artifact_stem(
        saved_at,
        str(row.get("symbol", "")),
        str(row.get("timeframe", "")),
        str(row.get("measurement_type", "")),
    )

    screenshot_path: Path | None = None
    if screenshot is not None:
        screenshot_dir = day_dir / "screenshots"
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        screenshot_path = screenshot_dir / f"{stem}.png"
        screenshot.save(screenshot_path)
        row["screenshot_file"] = screenshot_path.relative_to(day_dir).as_posix()

    source_path: Path | None = None
    if source_file is not None:
        source_path = Path(source_file)
        if copy_source:
            input_dir = day_dir / "inputs"
            input_dir.mkdir(parents=True, exist_ok=True)
            suffix = source_path.suffix or ".csv"
            copied_path = input_dir / f"{stem}_source{suffix}"
            shutil.copy2(source_path, copied_path)
            source_path = copied_path
            row["source_file"] = source_path.relative_to(day_dir).as_posix()
        else:
            row["source_file"] = str(source_path)

    csv_path = day_dir / "measurements.csv"
    append_measurement_row(csv_path, row)
    return SavedMeasurement(day_dir, csv_path, screenshot_path, source_path)
