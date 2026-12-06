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


def test_gold_tables_must_agree_at_each_camera_hour():
    time = pd.Timestamp("2026-08-25 08:10")
    images = pd.DataFrame({
        "camera_id": [1] * 3 + [2] * 4, "captured_at": [time] * 7,
        "cv_n_vehicle": [1] * 3 + [10] * 4,
        "cv_scope": ["in_scope"] * 7, "is_corrupted": [False] * 7,
    })
    grid = pd.DataFrame({
        "camera_id": [1, 2], "time": [time.floor("h")] * 2, "coverage_ok": [True, True],
        "n_counted": [3, 4], "mean_n_vehicle": [1, 10],
    })
    assert len(analysis_data.prepare(images, grid, pd.DataFrame()).hours) == 2
    with pytest.raises(ValueError, match="counts disagree by camera-hour"):
        analysis_data.prepare(images, grid.assign(n_counted=[4, 3]), pd.DataFrame())
    with pytest.raises(ValueError, match="means disagree by camera-hour"):
        analysis_data.prepare(images, grid.assign(mean_n_vehicle=[10, 1]), pd.DataFrame())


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


def _pair_hours(a, b, hours=(7, 8, 18, 19), days=4):
    times = [pd.Timestamp(f"2026-08-{25 + day} {hour:02d}:00") for day in range(days) for hour in hours]
    rows = []
    for time in times:
        rows += [
            {"time": time, "camera_id": 1, "vehicles": a(time.hour)},
            {"time": time, "camera_id": 2, "vehicles": b(time.hour)},
        ]
    pairs = pd.DataFrame({
        "camera_a": [1], "camera_b": [2], "site": ["test"],
        "direction_a": ["in"], "direction_b": ["out"],
    })
    return pd.DataFrame(rows), pairs


def test_tidal_index_ignores_a_constant_camera_scale():
    # Same timing on both sides, but camera 1 sees three times as many vehicles.
    hours, pairs = _pair_hours(lambda h: 3 * (10 if h < 12 else 4), lambda h: 10 if h < 12 else 4)
    _, profile = traffic_analysis.tidal(hours, pairs)
    assert profile["mean_imbalance"].abs().max() == pytest.approx(0)
    assert profile["mean_raw_imbalance"].min() == pytest.approx(0.5)


def test_tidal_swing_finds_the_morning_evening_reversal():
    hours, pairs = _pair_hours(lambda h: 10 if h < 12 else 4, lambda h: 4 if h < 12 else 10)
    matched, profile = traffic_analysis.tidal(hours, pairs)
    swing = traffic_analysis.tidal_swing(matched, profile, n_permutations=50)
    row = swing.iloc[0]
    assert row["hour_of_day_high"] < 12 < row["hour_of_day_low"]
    assert row["swing"] == pytest.approx(2 * 6 / 14)
    assert row["positive_days_high"] == row["negative_days_low"] == 4
    assert 0 < row["p_value"] <= 1


def test_rain_permutation_reassigns_whole_weather_days_across_cameras():
    rows = []
    for camera in [1, 2]:
        for day in range(4):
            for hour in [8, 9, 10]:
                wet = day % 2 == 0
                time = pd.Timestamp("2026-08-25") + pd.Timedelta(days=day, hours=hour)
                rows.append({
                    "camera_id": camera, "hour_of_day": hour, "is_weekend": False,
                    "date": time.date(), "time": time,
                    "precipitation": 2.0 if wet else 0.0,
                    "vehicles": 20 if wet else 10,
                })
    hours = pd.DataFrame(rows)
    result = traffic_analysis.rain_permutation(hours, hours)
    assert result["camera_id"].tolist() == [1, 2]
    # Both cameras and all three hours see the same rain event. Of the six distinct
    # wet-day selections, only the original and its inverse reach the observed effect.
    assert result["p_camera"].tolist() == pytest.approx([1 / 3, 1 / 3])
    assert result["p_family"].tolist() == pytest.approx([1 / 3, 1 / 3])


def test_silhouette_is_high_for_separated_groups():
    values = np.array([[0, 0], [0, 0.1], [5, 5], [5, 5.1]])
    assert traffic_analysis.silhouette(values, np.array([0, 0, 1, 1])) > 0.9
    assert traffic_analysis.silhouette(values, np.array([0, 1, 0, 1])) < 0


def test_group_difference_test_separates_shifted_groups_only():
    groups = pd.Series([1] * 10 + [2] * 10)
    shifted = pd.Series(list(range(10)) + [v + 100 for v in range(10)], dtype=float)
    assert traffic_analysis.group_difference_test(shifted, groups, n_permutations=500) < 0.01
    same = pd.Series(list(range(10)) * 2, dtype=float)
    assert traffic_analysis.group_difference_test(same, groups, n_permutations=500) > 0.5


def test_spearman_permutation_matches_rank_correlation_and_ignores_missing():
    x = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, np.nan], dtype=float)
    y = pd.Series([2, 4, 6, 8, 10, 12, 14, 16, 0], dtype=float)
    rho, p = traffic_analysis.spearman_permutation(x, y, n_permutations=500)
    assert rho == pytest.approx(1.0)
    assert p < 0.01
    rho_scrambled, _ = traffic_analysis.spearman_permutation(x, y.iloc[[0, 7, 1, 6, 2, 5, 3, 4, 8]].reset_index(drop=True))
    assert rho_scrambled == pytest.approx(x.corr(y.iloc[[0, 7, 1, 6, 2, 5, 3, 4, 8]].reset_index(drop=True), method="spearman"))
