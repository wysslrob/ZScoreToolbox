import pytest
import csv
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from zscore_toolbox.data_engine import compute_data_zscore, read_csv_headers
from zscore_toolbox.history import save_measurement


class DataHistoryTests(unittest.TestCase):
    def test_compute_data_zscore_from_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "sample.csv"
            with source.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(["date", "close"])
                for idx, value in enumerate([1, 2, 3, 4, 5], start=1):
                    writer.writerow([f"2026-05-{idx:02d}", value])

            self.assertEqual(read_csv_headers(source), ["date", "close"])
            result = compute_data_zscore(source, "close", 5)

            self.assertEqual(result.z_score, 1.414)
            self.assertEqual(result.mean, 3.0)
            self.assertEqual(result.current_value, 5.0)
            self.assertEqual(result.lookback, 5)

    def test_save_measurement_creates_dated_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "input.csv"
            source.write_text("date,close\n2026-05-18,100\n", encoding="utf-8")

            saved = save_measurement(
                {
                    "mode": "data",
                    "symbol": "BTC-USD",
                    "timeframe": "1D",
                    "measurement_type": "price_zscore",
                    "z_score": "1.234",
                    "mean": "90",
                    "standard_deviation": "8",
                    "current_value": "100",
                    "lookback": "100",
                    "sign_policy": "high_is_expensive",
                    "interpretation": "overheated",
                },
                screenshot=Image.new("RGB", (4, 4), "black"),
                source_file=source,
                copy_source=True,
                history_root=root / "history",
                timestamp=datetime(2026, 5, 18, 23, 45, 0),
            )

            self.assertTrue(saved.csv_path.exists())
            self.assertTrue(saved.screenshot_path and saved.screenshot_path.exists())
            self.assertTrue(saved.source_path and saved.source_path.exists())
            self.assertTrue(str(saved.day_dir).endswith(str(Path("2026") / "2026-05" / "2026-05-18")))
            self.assertIn("BTC-USD", saved.screenshot_path.name)


if __name__ == "__main__":
    unittest.main()


def test_a_failed_save_still_reports_the_measurement(monkeypatch):
    pytest.importorskip("keyboard")
    from zscore_toolbox import main

    def fail(*args, **kwargs):
        raise PermissionError("measurements.csv is locked")

    monkeypatch.setattr(main, "save_measurement", fail)
    assert main._save_history_row({}, None).startswith("Not saved to history:")
