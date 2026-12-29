"""CSV-backed Z-score calculation."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np


class DataValidationError(ValueError):
    """Raised when imported CSV data cannot produce a valid Z-score."""


@dataclass(frozen=True)
class DataZScoreResult:
    """Computed Z-score and supporting statistics from CSV data."""

    z_score: float
    mean: float
    standard_deviation: float
    current_value: float
    lookback: int
    value_column: str
    row_count: int


def _sniff_dialect(path: Path) -> csv.Dialect:
    with path.open("r", newline="", encoding="utf-8-sig") as fh:
        sample = fh.read(4096)
    if not sample.strip():
        raise DataValidationError("CSV file is empty.")
    try:
        return csv.Sniffer().sniff(sample)
    except csv.Error:
        return csv.excel


def read_csv_headers(path: Path) -> list[str]:
    """Return header names from a CSV file."""
    dialect = _sniff_dialect(path)
    with path.open("r", newline="", encoding="utf-8-sig") as fh:
        reader = csv.reader(fh, dialect)
        try:
            headers = next(reader)
        except StopIteration as exc:
            raise DataValidationError("CSV file is empty.") from exc
    cleaned = [header.strip() for header in headers]
    if not cleaned or all(not header for header in cleaned):
        raise DataValidationError("CSV file has no header row.")
    return cleaned


def _parse_number(value: str, row_number: int, column: str) -> float:
    text = value.strip().replace(" ", "")
    if not text:
        raise DataValidationError(f"Missing value in row {row_number}, column '{column}'.")
    if "," in text and "." in text:
        # Both separators present: the later one is the decimal separator,
        # the earlier one is the thousands separator.
        if text.rfind(",") > text.rfind("."):
            # e.g. '1.234,56' -> 1234.56
            text = text.replace(".", "").replace(",", ".")
        else:
            # e.g. '1,234.56' -> 1234.56
            text = text.replace(",", "")
    elif "," in text:
        # Single comma type acts as decimal separator ('1,234' -> 1.234).
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError as exc:
        raise DataValidationError(
            f"Non-numeric value in row {row_number}, column '{column}': {value!r}."
        ) from exc


def load_numeric_column(path: Path, value_column: str) -> list[float]:
    """Load a numeric CSV column by header name."""
    dialect = _sniff_dialect(path)
    values: list[float] = []
    with path.open("r", newline="", encoding="utf-8-sig") as fh:
        reader = csv.reader(fh, dialect=dialect)
        try:
            headers = [header.strip() for header in next(reader)]
        except StopIteration as exc:
            raise DataValidationError("CSV file has no header row.") from exc
        if not headers:
            raise DataValidationError("CSV file has no header row.")
        if value_column not in headers:
            raise DataValidationError(f"Column '{value_column}' was not found.")
        column_index = headers.index(value_column)

        for row_number, row in enumerate(reader, start=2):
            if column_index >= len(row):
                raise DataValidationError(
                    f"Missing value in row {row_number}, column '{value_column}'."
                )
            raw_value = row[column_index]
            values.append(_parse_number(raw_value, row_number, value_column))

    if not values:
        raise DataValidationError("CSV file has no data rows.")
    return values


def compute_data_zscore(path: Path, value_column: str, lookback: int) -> DataZScoreResult:
    """Calculate the latest rolling Z-score from a CSV value column."""
    if lookback < 2:
        raise DataValidationError("Lookback must be at least 2 rows.")

    values = load_numeric_column(path, value_column)
    if len(values) < lookback:
        raise DataValidationError(
            f"CSV has {len(values)} numeric rows, but lookback is {lookback}."
        )

    window = np.array(values[-lookback:], dtype=float)
    mean = float(np.mean(window))
    standard_deviation = float(np.std(window))
    if standard_deviation < 1e-12:
        raise DataValidationError("Selected lookback has near-zero standard deviation.")

    current_value = float(window[-1])
    z_score = (current_value - mean) / standard_deviation
    return DataZScoreResult(
        z_score=round(z_score, 3),
        mean=round(mean, 6),
        standard_deviation=round(standard_deviation, 6),
        current_value=round(current_value, 6),
        lookback=lookback,
        value_column=value_column,
        row_count=len(values),
    )
