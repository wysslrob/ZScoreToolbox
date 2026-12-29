"""Tests for zscore_toolbox.calculator.

Ensures swapped SD clicks raise ValueError instead of silently
flipping the Z-score sign, and that SD boundary checks work.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from zscore_toolbox.calculator import compute_zscore, compute_zscore_from_points


# ---------------------------------------------------------------------------
# compute_zscore: valid calculations
# ---------------------------------------------------------------------------

def test_valid_simple_marks():
    # mean=100, +1SD above (y=80), -1SD below (y=120), point at y=60
    assert compute_zscore(100, 80, 120, 60) == 2.0


def test_valid_point_below_mean():
    assert compute_zscore(100, 80, 120, 140) == -2.0


def test_valid_with_two_sd_marks():
    # +2SD at y=60 (40 px above mean), -2SD at y=140 (40 px below)
    z = compute_zscore(100, 80, 120, 60, y_plus2sd=60, y_minus2sd=140)
    assert z == 2.0


def test_valid_with_only_plus_two_sd():
    # +2SD at y=60 -> 20 px per SD, consistent with +1SD at y=80
    z = compute_zscore(100, 80, 120, 90, y_plus2sd=60)
    assert z == 0.5


# ---------------------------------------------------------------------------
# compute_zscore: swapped marks must raise ValueError, not flip sign
# ---------------------------------------------------------------------------

def test_swapped_plus1sd_raises():
    # +1SD placed below the mean (120 > 100) -> must raise, not return -2.0
    with pytest.raises(ValueError):
        compute_zscore(100, 120, 80, 60)


def test_swapped_minus1sd_raises():
    # -1SD placed above the mean (80 < 100) -> must raise, not return -2.0
    with pytest.raises(ValueError):
        compute_zscore(100, 120, 80, 140)


def test_plus1sd_equal_to_mean_raises():
    with pytest.raises(ValueError):
        compute_zscore(100, 100, 120, 90)


def test_minus1sd_equal_to_mean_raises():
    with pytest.raises(ValueError):
        compute_zscore(100, 80, 100, 90)


def test_swapped_plus2sd_raises():
    # +2SD placed below the mean -> must raise
    with pytest.raises(ValueError):
        compute_zscore(100, 80, 120, 60, y_plus2sd=140)


def test_swapped_minus2sd_raises():
    # -2SD placed above the mean -> must raise
    with pytest.raises(ValueError):
        compute_zscore(100, 80, 120, 60, y_minus2sd=60)


def test_error_message_is_short_english():
    with pytest.raises(ValueError) as exc_info:
        compute_zscore(100, 120, 80, 60)
    msg = str(exc_info.value)
    assert msg
    assert "SD" in msg


# ---------------------------------------------------------------------------
# compute_zscore: existing SD-distance guard
# ---------------------------------------------------------------------------

def test_marks_too_close_raises():
    with pytest.raises(ValueError):
        compute_zscore(100, 99.9, 100.1, 95)


# ---------------------------------------------------------------------------
# compute_zscore_from_points
# ---------------------------------------------------------------------------

def test_from_points_valid():
    y_values = [100.0] * 5 + [110.0] * 5  # flat-ish spread, sd > 0.5
    z, mean_y, sd_y = compute_zscore_from_points(y_values)
    assert isinstance(z, float)
    assert mean_y == 105.0
    assert sd_y == pytest.approx(5.0, abs=0.1)
    # last y (110) is below mean in pixel space -> z < 0
    assert z < 0


def test_from_points_too_few_points_raises():
    with pytest.raises(ValueError):
        compute_zscore_from_points([1, 2, 3, 4, 5, 6, 7, 8, 9])


def test_from_points_flat_line_raises():
    with pytest.raises(ValueError):
        compute_zscore_from_points([50.0] * 12)
