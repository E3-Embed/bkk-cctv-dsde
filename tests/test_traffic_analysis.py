import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bkkcctv import analysis_data, traffic_analysis


def test_gold_coverage_keeps_missing_distinct_from_zero():
    time = pd.Timestamp("2026-08-25 08:00")
    images = pd.DataFrame({
        "camera_id": [1, 1, 1, 1, 2], "captured_at": [time] * 5,
        "cv_n_vehicle": [0, 0, 0, 50, np.nan],
        "cv_scope": ["in_scope"] * 4 + ["rejected_roi_mismatch"],
        "is_corrupted": [False, False, False, True, False],
    })
    grid = pd.DataFrame({
        "camera_id": [1, 2], "time": [time, time], "coverage_ok": [True, False],
        "n_counted": [3, 0], "mean_n_vehicle": [0, np.nan],
    })
    result = analysis_data.prepare(images, grid, pd.DataFrame())
    assert len(result.grid) == 2
    assert result.hours["vehicles"].tolist() == [0]
    assert result.frames["vehicles"].tolist() == [0, 0, 0]
    assert result.coverage.loc[0, "no_measurement_hours"] == 1
    with pytest.raises(ValueError, match="disagree"):
        analysis_data.prepare(images, grid.assign(n_counted=[2, 0]), pd.DataFrame())


def test_rain_pairs_only_comparable_hours_and_excludes_drizzle():
    hours = pd.DataFrame({
        "camera_id": [1] * 6, "hour_of_day": [10, 10, 10, 11, 11, 10],
        "is_weekend": [False, False, False, False, False, True],
        "precipitation": [0.5, 0, 0.2, 0.9, 0, 0], "vehicles": [15, 5, 100, 8, 4, 90],
        "date": pd.date_range("2026-08-24", periods=6).date,
    })
    strata, ranking = traffic_analysis.rain(hours)
    assert len(strata) == 2
    assert ranking.loc[0, "effect_vehicles"] == 7
    assert ranking.loc[0, "wet_hours"] == ranking.loc[0, "dry_hours"] == 2
    assert not ranking.loc[0, "supported"]


def test_ratchada_positive_lag_is_downstream_delay():
    times = pd.date_range("2026-08-25 06:00", periods=48, freq="15min")
    signal = np.random.default_rng(21).normal(12, 2, len(times))
    frames = pd.DataFrame({
        "captured_at": list(times) * 2, "camera_id": [1] * len(times) + [2] * len(times),
        "vehicles": np.r_[signal, signal[:2], signal[:-2]],
    })
    segments = pd.DataFrame({"upstream": [1], "downstream": [2], "direction": ["north"]})
    curves, peaks = traffic_analysis.ratchada(frames, segments)
    assert curves["reference_bins"].nunique() == 1
    assert peaks.loc[0, "lag_minutes"] == 30
    assert peaks.loc[0, "pearson_r"] == pytest.approx(1)
