"""Unit tests for the ETL layer (no network, no images, no Drive access)."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bkkcctv.etl import cameras, clean, coverage, cv, enums, quality  # noqa: E402

FLAG_SOURCES = list(quality.FLAG_COLUMNS)
SCORE_SOURCES = list(quality.SCORE_COLUMNS)


# ------------------------------------------------------------------------------------------
# fixtures
# ------------------------------------------------------------------------------------------
def _export_rows() -> list[dict]:
    """Four images: one blank, one garbled (corrupt at a normal size), two clean."""
    base = pd.Timestamp("2026-08-25 06:00")
    rows = []
    for k, (path, size, blank, reason) in enumerate([
        ("11/a_20260825_060010.jpg", 1403, True, "is_corrupted"),
        ("11/b_20260825_061010.jpg", 24500, False, "is_corrupted"),   # garbled, normal size
        ("11/c_20260825_062010.jpg", 24100, False, None),
        ("11/d_20260825_063010.jpg", 25200, False, None),
    ]):
        rows.append({"image_path": path, "bytes": size, "is_blank": blank, "drop_reason": reason,
                     "captured_at": base + pd.Timedelta(minutes=10 * k)})
    return rows


def _quality_csv(tmp_path: Path, rows: list[dict] | None = None) -> Path:
    rows = rows or _export_rows()
    df = pd.DataFrame({
        "image_path": [r["image_path"] for r in rows],
        "is_blank": [r["is_blank"] for r in rows],
        "drop_reason": [r["drop_reason"] for r in rows],
    })
    for col in FLAG_SOURCES:
        df[col] = False
    df["is_low_information_issue"] = df["image_path"].str.contains("/a_")   # the blank one
    df["is_near_duplicates_issue"] = df["image_path"].str.contains("/d_")
    for col in SCORE_SOURCES:
        df[col] = 0.5
    df["light_phase_corrected"] = False
    path = tmp_path / "clean_metadata.csv"
    df.to_csv(path, index=False, encoding="utf-8-sig")      # the real export has a BOM
    return path


def _source_table(rows: list[dict] | None = None) -> pd.DataFrame:
    """A stand-in for `data/external/image_external.csv.gz` (only the columns this layer uses)."""
    rows = rows or _export_rows()
    base = [{
        "camera_id": 11,
        "image_path": r["image_path"],
        "captured_at": r["captured_at"],
        "bytes": r["bytes"],
        "is_blank": r["is_blank"],
        "time": r["captured_at"].floor("h"),
        "date": r["captured_at"].normalize(),
        "hour": r["captured_at"].hour,
        "dow": r["captured_at"].day_of_week,
        "is_weekend": r["captured_at"].day_of_week >= 5,
        "light_phase": "day",
        "precipitation": 0.0,
        "is_rain": False,
        "is_heavy_rain": False,
        "rain": 0.0,
        "weather_code": 3,
        "road_class": "primary",
        "name_en": "  Lan Luang  ",          # deliberately untrimmed
        "name_th": None,
        "nearest_station": "",               # empty string -> NA
        "lat": 13.75, "lon": 100.51,
        "full_path": "../datasets/11/x.jpg",  # must be dropped
    } for r in rows]
    df = pd.DataFrame(base)
    df["full_path"] = df["full_path"].astype("object")
    return df


def _coverage_images() -> pd.DataFrame:
    """One camera, one day: 06:00 ok, 07:00 entirely flagged, 08:00.. left empty."""
    t = pd.Timestamp("2026-08-25 06:00")
    times = [t, t + pd.Timedelta(minutes=10), t + pd.Timedelta(minutes=20),
             t + pd.Timedelta(hours=1), t + pd.Timedelta(hours=1, minutes=10)]
    usable = [True, True, True, False, False]
    return pd.DataFrame({
        "camera_id": 11,
        "image_path": [f"11/f{i}.jpg" for i in range(len(times))],
        "captured_at": times,
        "is_usable": usable,
        "is_blank": [not u for u in usable],
        "is_blurry": [False] * len(times),
    })


# ------------------------------------------------------------------------------------------
# quality: freeze the annotation
# ------------------------------------------------------------------------------------------
def test_quality_maps_flags_and_splits_blank_from_garbled(tmp_path):
    source = _source_table()
    q = quality.build(_quality_csv(tmp_path), source)

    assert len(q) == len(source)                       # never loses a row
    assert q["image_path"].is_unique
    assert q["is_corrupted"].sum() == 2
    assert q["is_blank"].sum() == 1
    assert q["is_garbled"].sum() == 1                  # corrupt but not blank
    assert bool(q.loc[q["image_path"].str.contains("/b_"), "is_garbled"].iloc[0])
    assert not q["is_blank"].where(q["is_garbled"]).any()
    # flags with no signal are dropped, the informative ones stay
    assert "is_grayscale" not in q.columns
    assert {"is_near_duplicate", "is_blurry", "is_low_information"} <= set(q.columns)
    assert q["light_phase_override_eyeballed"].dtype == bool
    assert quality.summarise(q)["garbled"] == 1


def test_quality_rejects_unknown_reason(tmp_path):
    rows = _export_rows()
    rows[2]["drop_reason"] = "is_blurry"
    with pytest.raises(ValueError, match="unknown drop_reason"):
        quality.build(_quality_csv(tmp_path, rows), _source_table())


def test_quality_rejects_short_table(tmp_path):
    rows = _export_rows()[:3]                          # one image missing from the annotation
    with pytest.raises(ValueError, match="row count changed"):
        quality.build(_quality_csv(tmp_path, rows), _source_table())


def test_quality_refuses_to_drop_a_flag_that_fires(tmp_path):
    path = _quality_csv(tmp_path)
    df = pd.read_csv(path, encoding="utf-8-sig")
    df.loc[0, "is_grayscale_issue"] = True
    df.to_csv(path, index=False, encoding="utf-8-sig")
    with pytest.raises(ValueError, match="expected to be empty"):
        quality.build(path, _source_table())


def test_quality_rejects_blank_that_is_not_corrupted(tmp_path):
    path = _quality_csv(tmp_path)
    df = pd.read_csv(path, encoding="utf-8-sig")
    df.loc[df["image_path"].str.contains("/a_"), "drop_reason"] = None
    df.to_csv(path, index=False, encoding="utf-8-sig")
    with pytest.raises(ValueError, match="not flagged is_corrupted"):
        quality.build(path, _source_table())


# ------------------------------------------------------------------------------------------
# clean: normalise the image table
# ------------------------------------------------------------------------------------------
@pytest.fixture
def gold_images(tmp_path):
    q = quality.build(_quality_csv(tmp_path), _source_table())
    return clean.build_images(_source_table(), q)


def test_build_images_keeps_every_row_and_flags_the_broken_ones(gold_images):
    df = gold_images
    assert len(df) == 4
    assert df["image_path"].is_unique
    assert (~df["is_usable"]).sum() == 2
    assert df.loc[df["image_path"].str.contains("/a_"), "is_usable"].eq(False).all()
    assert "full_path" not in df.columns
    clean.validate(df)                                  # must not raise


def test_build_images_normalises_types_and_labels(gold_images):
    df = gold_images
    assert df["camera_id"].dtype == "int16"
    assert df["bytes"].dtype == "int32"
    assert str(df["light_phase"].dtype) == "category"
    assert list(df["light_phase"].cat.categories) == enums.LIGHT_PHASES
    assert df["road_class"].cat.ordered
    assert list(df["road_class"].cat.categories) == ["primary"]
    # weather_code keeps the raw WMO value and gains both labels
    assert int(df["weather_code"].iloc[0]) == 3
    assert df["weather_label"].iloc[0] == "overcast"
    assert df["weather_label_th"].iloc[0] == "เมฆมาก"
    assert df["weather_label"].isna().sum() == 0


def test_build_images_trims_text_and_blanks_empty_strings(gold_images):
    assert gold_images["name_en"].iloc[0] == "Lan Luang"
    assert pd.isna(gold_images["nearest_station"].iloc[0])


def test_build_images_fails_when_a_flag_is_missing(tmp_path):
    q = quality.build(_quality_csv(tmp_path), _source_table())
    partial = q.iloc[:3]
    with pytest.raises(ValueError, match="not lossless"):
        clean.build_images(_source_table(), partial)


def test_validate_catches_off_window_images(gold_images):
    df = gold_images.copy()
    df.loc[df.index[0], "hour"] = 3                     # 03:00 — cameras are closed
    with pytest.raises(ValueError, match="operating window"):
        clean.validate(df)


def test_enums_weather_label_unknown_code_is_passed_through():
    assert enums.weather_label(3) == "overcast"
    assert enums.weather_label(97) == "wmo_97"          # not in the WMO map -> visible, not NaN
    assert enums.weather_label(None) is None


# ------------------------------------------------------------------------------------------
# coverage: the 06-21 policy
# ------------------------------------------------------------------------------------------
def test_operating_grid_is_16_hours_per_day_per_camera():
    grid = coverage.operating_grid([11, 12], "2026-08-25", "2026-08-26")
    assert len(grid) == 2 * 2 * 16
    assert set(grid["hour"]) == set(range(6, 22))       # 22:00-05:59 must not appear
    assert not grid.duplicated(["camera_id", "time"]).any()


def test_camera_hour_marks_empty_and_flagged_hours():
    ch = coverage.camera_hour(_coverage_images())
    assert len(ch) == 16                                # one camera, one day
    by_hour = ch.set_index("hour")

    assert by_hour.loc[6, "status"] == "ok"
    assert by_hour.loc[6, "n_images"] == 3 and by_hour.loc[6, "n_usable"] == 3
    assert by_hour.loc[7, "status"] == "all_flagged"
    assert by_hour.loc[7, "n_flagged"] == 2 and by_hour.loc[7, "n_usable"] == 0
    assert by_hour.loc[8, "status"] == "no_images"
    assert by_hour.loc[8, "coverage_ok"] == False
    assert int(ch["coverage_ok"].sum()) == 1
    # every non-empty hour carries one real frame for drill-down
    assert by_hour.loc[by_hour["n_images"] > 0, "sample_image_path"].notna().all()
    assert by_hour.loc[by_hour["n_images"] == 0, "sample_image_path"].isna().all()
    stats = coverage.summarise(ch)
    assert stats["grid_rows"] == 16 and stats["no_images"] == 14
    assert stats["all_flagged"] == 1


def test_gap_summary_counts_only_intraday_gaps():
    day1 = pd.Timestamp("2026-08-25 09:00")
    day2 = pd.Timestamp("2026-08-26 09:00")
    df = pd.DataFrame({
        "camera_id": 11,
        "image_path": ["a", "b", "c", "d"],
        "captured_at": [day1, day1 + pd.Timedelta(minutes=90),   # 90 min, same day -> counts
                        day2, day2 + pd.Timedelta(minutes=10)],  # overnight -> ignored
    })
    row = coverage.gap_summary(df).iloc[0]
    assert row["n_frames"] == 4
    assert row["n_gaps_over_threshold"] == 1
    assert row["max_gap_min"] == 90.0     # the 22.5 h closure is not an "outage"
    assert row["median_gap_min"] == 50.0


# ------------------------------------------------------------------------------------------
# the real data (skipped when the built tables are not present)
# ------------------------------------------------------------------------------------------
@pytest.mark.skipif(not (ROOT / "data/processed/images.parquet").exists(),
                    reason="gold tables not built (run scripts/build_dataset.py)")
def test_real_images_table_shape():
    df = pd.read_parquet(ROOT / "data/processed/images.parquet")
    assert len(df) == 61319 and df["image_path"].is_unique
    assert df["camera_id"].nunique() == 100
    assert int((~df["is_usable"]).sum()) == 661
    assert int(df["is_garbled"].sum()) == 157
    clean.validate(df)


@pytest.mark.skipif(not (ROOT / "data/processed/camera_hour.parquet").exists(),
                    reason="gold tables not built (run scripts/build_dataset.py)")
def test_real_camera_hour_grid():
    ch = pd.read_parquet(ROOT / "data/processed/camera_hour.parquet")
    assert len(ch) == 100 * 7 * 16                     # the operating grid, not 24 h
    assert set(ch["hour"]) == set(range(6, 22))
    # the camera-hour table must speak the same language as the image table
    assert {"weather_label", "weather_label_th"} <= set(ch.columns)
    assert str(ch["road_class"].dtype) == "category" and ch["road_class"].cat.ordered
    assert list(ch["light_phase"].cat.categories) == enums.LIGHT_PHASES
    stats = coverage.summarise(ch)
    assert stats["observed"] == 10654
    assert stats["no_images"] == 472
    assert stats["all_flagged"] == 74
    assert ch["n_needs_review"].between(0, ch["n_counted"]).all()
    assert ch.loc[ch["n_counted"] == 0, "n_needs_review"].eq(0).all()


# ------------------------------------------------------------------------------------------
# cv: join the YOLO counts and refuse to average corrupt frames
# ------------------------------------------------------------------------------------------
def _cv_rows(paths: list[str], statuses: list[str], counts: list[int]) -> pd.DataFrame:
    rows = []
    for path, status, n in zip(paths, statuses, counts):
        rows.append({
            "image_path": path, "camera_id": 11, "processing_status": status,
            "quality_status": "valid", "quality_flags": None, "review_status": "not_reviewed",
            "blur_score": 100.0, "brightness_mean": 120.0, "contrast_std": 20.0,
            "dark_ratio": 0.0, "bright_ratio": 0.0, "width": 352, "height": 288,
            "final_n_car": n, "final_n_motorcycle": 0, "final_n_bus": 0,
            "final_n_truck": 0, "final_n_vehicle": n,
        })
    return pd.DataFrame(rows)


def test_cv_attach_classifies_every_frame(gold_images):
    paths = list(gold_images["image_path"])
    cvtab = _cv_rows([paths[0], paths[1]], ["done", "roi_mismatch"], [0, 4])
    joined = cv.attach(gold_images, cvtab)

    assert len(joined) == len(gold_images)                       # never loses a row
    scope = joined.set_index("image_path")["cv_scope"].astype(str).to_dict()
    assert scope[paths[0]] == "in_scope"
    assert scope[paths[1]] == "rejected_roi_mismatch"
    assert scope[paths[2]] == "not_in_cv_scope"                  # camera 1815 case

    # 0 is a real measurement, missing stays missing
    assert joined.set_index("image_path").loc[paths[0], "cv_n_vehicle"] == 0
    assert pd.isna(joined.set_index("image_path").loc[paths[1], "cv_n_vehicle"])
    assert pd.isna(joined.set_index("image_path").loc[paths[2], "cv_n_vehicle"])


def test_cv_validate_rejects_a_count_outside_scope(gold_images):
    paths = list(gold_images["image_path"])
    joined = cv.attach(gold_images, _cv_rows([paths[0]], ["done"], [3]))
    broken = joined.copy()
    broken.loc[broken["image_path"] == paths[1], "cv_n_vehicle"] = 5.0
    with pytest.raises(ValueError, match="outside CV scope"):
        cv.validate(broken, gold_images)


def test_cv_hour_counts_refuses_corrupt_frames():
    t = pd.Timestamp("2026-08-25 09:00")
    frames = pd.DataFrame({
        "camera_id": 11,
        "image_path": ["a", "b", "c"],
        "captured_at": [t, t + pd.Timedelta(minutes=10), t + pd.Timedelta(minutes=20)],
        "is_corrupted": [False, False, True],
        "cv_quality_status": ["valid", "needs_review", "needs_review"],
        "cv_scope": pd.Categorical(["in_scope"] * 3, categories=cv.SCOPES),
        "cv_n_vehicle": [5.0, 7.0, 21.0],
        "cv_n_car": [5.0, 7.0, 21.0],
        "cv_n_motorcycle": [0.0, 0.0, 0.0],
        "cv_n_bus": [0.0, 0.0, 0.0],
        "cv_n_truck": [0.0, 0.0, 0.0],
        "cv_brightness_mean": [100.0, 140.0, 60.0],
        "cv_dark_ratio": [0.0, 0.1, 0.5],
        "cv_bright_ratio": [0.0, 0.0, 0.0],
        "cv_blur_score": [800.0, 1200.0, 100.0],
        "cv_contrast_std": [20.0, 30.0, 10.0],
    })
    row = cv.hour_counts(frames).iloc[0]
    assert row["n_counted"] == 2
    assert row["n_corrupt_excluded"] == 1
    assert row["mean_n_vehicle"] == pytest.approx(6.0)          # (5 + 7) / 2
    assert row["mean_n_vehicle_all"] == pytest.approx(11.0)     # audit trail keeps the 21
    assert row["n_needs_review"] == 1                            # only the valid flagged frame
    assert row["cv_ok"] is True or row["cv_ok"] == True
    # covariates describe only the frames that were averaged (the corrupt one is dropped)
    assert row["mean_cv_brightness_mean"] == pytest.approx(120.0)
    assert row["mean_cv_dark_ratio"] == pytest.approx(0.05)
    assert row["std_n_vehicle"] == pytest.approx(1.4142, abs=1e-3)   # spread of 5 and 7
    assert row["median_n_vehicle"] == pytest.approx(6.0)

    # An hour containing only corrupt frames has no counted or reviewable measurements.
    excluded = cv.hour_counts(frames[frames["is_corrupted"]]).iloc[0]
    assert excluded["n_counted"] == excluded["n_needs_review"] == 0
    assert excluded["n_corrupt_excluded"] == 1


def test_cv_crosscheck_compares_with_the_published_file(tmp_path):
    t = pd.Timestamp("2026-08-25 09:00")
    mine = pd.DataFrame({"camera_id": [11], "time": [t], "n_counted": [2],
                         "mean_n_vehicle": [6.0], "mean_n_vehicle_all": [6.0]})
    his = tmp_path / "camera_hour_cv.csv"
    header = ",".join(["camera_id", "time", "n_images", "n_counted", "mean_n_car",
                       "mean_n_motorcycle", "mean_n_bus", "mean_n_truck",
                       "mean_n_vehicle"])
    nl = chr(10)
    his.write_text(header + nl + "11,2026-08-25 09:00:00,3,2,0,0,0,0,6.0" + nl,
                   encoding="utf-8")
    check = cv.crosscheck(mine, his)
    assert check["available"] is True
    assert check["comparable_hours"] == 1 and check["identical_unfiltered"] == 1
    assert check["hours_changed_by_exclusion"] == 0


# ------------------------------------------------------------------------------------------
# cameras: metadata + ROI geometry (the normaliser for cross-camera comparison)
# ------------------------------------------------------------------------------------------
NL = chr(10)
CSV_HEADER = ",".join(["camera_id", "name_th", "direction_th", "name_en", "direction_en",
                       "lat", "lon", "image_count"])


def test_cameras_build_adds_roi_area_and_flags(tmp_path):
    import json
    csv = tmp_path / "cameras.csv"
    csv.write_text(NL.join([CSV_HEADER,
                            "11,แยกเอ,ทิศเหนือ,Alpha,0,13.7,100.5,613",
                            '12,แยกบี,ทิศใต้,,"",13.8,100.6,604']) + NL, encoding="utf-8")
    rois = tmp_path / "camera_rois.json"
    rois.write_text(json.dumps({"version": 1, "coordinate_system": "normalized_xy", "cameras": {
        "11": {"roi_id": "road_roi", "image_width": 352, "image_height": 288,
               "polygon": [[0, 0], [1, 0], [1, 1], [0, 1]]},          # whole frame -> area 1.0
        "12": {"roi_id": "road_roi", "image_width": 352, "image_height": 288,
               "polygon": [[0, 0], [1, 0], [1, 0.5], [0, 0.5]]},       # half the frame -> 0.5
    }}), encoding="utf-8")

    out = cameras.build(csv, rois, cv_camera_ids={11})
    assert len(out) == 2
    idx = out.set_index("camera_id")
    row11, row12 = idx.loc[11], idx.loc[12]

    assert row11["roi_area_frac"] == pytest.approx(1.0)
    assert row12["roi_area_frac"] == pytest.approx(0.5)
    assert row11["roi_pixel_area"] == pytest.approx(352 * 288)
    assert row12["roi_pixel_area"] == pytest.approx(0.5 * 352 * 288)
    assert (row11["ref_width"], row11["ref_height"]) == (352, 288)
    # placeholder strings become NULL, real names survive
    assert pd.isna(row11["direction_en"])
    assert pd.isna(row12["direction_en"]) and pd.isna(row12["name_en"])
    assert row11["name_en"] == "Alpha"
    # has_cv comes from the published run, not from a hard-coded id
    assert bool(row11["has_cv"]) is True and bool(row12["has_cv"]) is False


def test_cameras_build_rejects_a_camera_without_roi(tmp_path):
    import json
    csv = tmp_path / "cameras.csv"
    csv.write_text(NL.join([CSV_HEADER, "11,a,b,Alpha,Beta,13.7,100.5,613"]) + NL,
                   encoding="utf-8")
    rois = tmp_path / "r.json"
    rois.write_text(json.dumps({"version": 1, "coordinate_system": "normalized_xy",
                                "cameras": {}}), encoding="utf-8")
    with pytest.raises(ValueError, match="contains no cameras"):
        cameras.build(csv, rois)


def test_real_cameras_table():
    from bkkcctv.etl.config import CAMERAS_CSV, ROIS_JSON
    if not ROIS_JSON.exists() or not cv.CV_IMAGE.exists():
        pytest.skip("ROI file or CV output not present")
    published = set(cv.load_images()["camera_id"].astype(int))
    out = cameras.build(CAMERAS_CSV, ROIS_JSON, cv_camera_ids=published)
    assert len(out) == 100
    assert out["roi_area_frac"].between(0, 1).all()
    assert out.loc[out["camera_id"] == 1815, "has_cv"].eq(False).all()
    assert int(out["has_cv"].sum()) == 99
