"""Resumable image quality -> optional enhancement -> detector -> ROI counts."""
from __future__ import annotations

import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
import math
import os
from pathlib import Path
import sqlite3

import cv2
import numpy as np
import pandas as pd

from .quality import improve, measure, quality_flags, read_image, roi_contour
from .roi import validate_polygon

VEHICLES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
COUNT_COLUMNS = [f"n_{name}" for name in VEHICLES.values()] + ["n_vehicle"]
THRESHOLDS = {"blur_below", "dark_ratio_above", "bright_ratio_above", "contrast_below"}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


def atomic_csv(frame, path):
    temporary = path.with_suffix(path.suffix + ".tmp")
    frame.to_csv(temporary, index=False, encoding="utf-8-sig")
    temporary.replace(path)


def load_inputs(index_path, roi_path, config_path=None):
    images = pd.read_csv(index_path, dtype={"camera_id": str, "image_path": str})
    required = {"camera_id", "image_path", "captured_at"}
    if not required <= set(images.columns) or images[list(required)].isna().any().any():
        raise ValueError(f"Index requires non-empty columns: {sorted(required)}")
    if images.empty or images.image_path.duplicated().any():
        raise ValueError("Index must contain unique image_path values and at least one row")
    images["captured_at"] = pd.to_datetime(images.captured_at, errors="raise")
    rois = json.loads(roi_path.read_text(encoding="utf-8"))
    if rois.get("version") != 1 or rois.get("coordinate_system") != "normalized_xy":
        raise ValueError("Unsupported ROI file format")
    for record in rois["cameras"].values():
        validate_polygon(record["polygon"])
        if record["image_width"] <= 0 or record["image_height"] <= 0:
            raise ValueError("ROI reference dimensions must be positive")
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path else {}
    if set(config) - {"defaults", "cameras"}:
        raise ValueError("Quality config supports only defaults and cameras")
    for thresholds in [config.get("defaults", {}), *config.get("cameras", {}).values()]:
        if set(thresholds) - THRESHOLDS:
            raise ValueError(f"Unknown quality thresholds: {set(thresholds)-THRESHOLDS}")
        for key, value in thresholds.items():
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"Invalid quality threshold: {key}")
            if "ratio" in key and value > 1:
                raise ValueError(f"Ratio must be between 0 and 1: {key}")
    return images.sort_values(["camera_id", "captured_at", "image_path"]), rois["cameras"], config


def yolo_detector(model_path, conf, imgsz, device, motorcycle_conf=0.15):
    from ultralytics import YOLO

    model = YOLO(str(model_path))
    if any(model.names.get(key) != name for key, name in VEHICLES.items()):
        raise ValueError("Model must use COCO vehicle class IDs (car=2, motorcycle=3, bus=5, truck=7)")

    def predict(image):
        # Fetch candidates below both class cutoffs; include equality even if YOLO uses >.
        candidate_conf = float(np.nextafter(np.float32(min(conf, motorcycle_conf)), np.float32(0)))
        result = model.predict(image, classes=list(VEHICLES), conf=candidate_conf, imgsz=imgsz,
                               device=device, verbose=False)[0]
        return [{"class_id": int(cls), "confidence": float(score), "xyxy": box}
                for box, cls, score in zip(result.boxes.xyxy.cpu().tolist(),
                                           result.boxes.cls.cpu().tolist(),
                                           result.boxes.conf.cpu().tolist())
                if score >= (motorcycle_conf if int(cls) == 3 else conf)]
    return predict


def process_image(row, path, roi, thresholds, settings, detector):
    record = {"image_path": row["image_path"], "camera_id": str(row["camera_id"]),
              "captured_at": str(row["captured_at"]), "quality_status": "valid",
              "processing_status": "pending", "quality_flags": [], "error": "",
              "preprocess_method": "none", "detections": [], "pixel_hash": None,
              **{column: None for column in COUNT_COLUMNS}}
    try:
        image = read_image(path)
    except (OSError, ValueError) as error:
        record.update(quality_status="invalid", processing_status="decode_error", error=str(error))
        record["quality_flags"] = ["decode_error"]
        return record
    record["width"], record["height"] = image.shape[1], image.shape[0]
    record["pixel_hash"] = hashlib.sha256(image.tobytes()).hexdigest()
    if roi is None:
        record.update(quality_status="needs_review", processing_status="missing_roi")
        record["quality_flags"] = ["missing_roi"]
        return record
    # A changed aspect ratio signals a possible crop: do not silently reuse ROI.
    if abs(image.shape[1]/image.shape[0] / (roi["image_width"]/roi["image_height"]) - 1) > 0.02:
        record.update(quality_status="needs_review", processing_status="roi_mismatch")
        record["quality_flags"] = ["roi_aspect_mismatch"]
        return record
    try:
        metrics, flat = measure(image, roi["polygon"])
    except ValueError as error:
        record.update(quality_status="needs_review", processing_status="roi_mismatch", error=str(error))
        record["quality_flags"] = ["roi_too_small"]
        return record
    record.update(metrics)
    if flat:
        record.update(quality_status="invalid", processing_status="blank")
        record["quality_flags"] = ["uniform_frame"]
        return record
    flags = quality_flags(metrics, thresholds)
    if str(row.get("is_blank", "")).lower() in {"true", "1"}:
        flags.append("index_blank_hint")  # File size alone does not reject pixels.
    if flags:
        record["quality_status"] = "needs_review"
    record["quality_flags"] = flags
    if settings["quality_only"]:
        record["processing_status"] = "quality_only"
        return record
    method = settings["preprocess"]
    if settings["enhance_flagged_only"] and not set(flags) & {"dark", "low_contrast"}:
        method = "none"
    prepared = improve(image, method, settings["gamma"], settings["clip_limit"])
    record["preprocess_method"] = method
    contour = roi_contour(roi["polygon"], image.shape[1], image.shape[0])
    counts = {column: 0 for column in COUNT_COLUMNS}
    # ponytail: one image at a time for simple checkpoints; batch when measured throughput requires it.
    for detection in detector(prepared):
        if detection["class_id"] not in VEHICLES:
            continue
        x1, y1, x2, y2 = detection["xyxy"]
        inside = cv2.pointPolygonTest(contour, ((x1+x2)/2, y2), False) >= 0
        item = {**detection, "inside_roi": inside, "class_name": VEHICLES[detection["class_id"]]}
        record["detections"].append(item)
        if inside:
            counts[f"n_{item['class_name']}"] += 1
            counts["n_vehicle"] += 1
            if item["confidence"] < settings["review_conf"]:
                flags.append("low_detection_confidence")
    record.update(counts, processing_status="done")
    record["quality_flags"] = sorted(set(flags))
    if flags:
        record["quality_status"] = "needs_review"
    return record


def export_results(records, output, settings, reviews_path=None):
    rows, detections, review_rows = [], [], []
    seen = {}
    for original in records:
        record = dict(original)
        flags = list(record["quality_flags"])
        key = (record["camera_id"], record["pixel_hash"])
        if record["pixel_hash"] and key in seen:
            flags.append("exact_repeat")  # A review hint, not evidence of a frozen camera.
        seen[key] = record["image_path"]
        record["quality_flags"] = ";".join(sorted(set(flags)))
        if flags and record["quality_status"] == "valid":
            record["quality_status"] = "needs_review"
        for box in record.pop("detections"):
            detections.append(json.dumps({"image_path": record["image_path"], **box}, ensure_ascii=False))
        record.pop("pixel_hash")
        record["input_fingerprint"] = record.pop("fingerprint", "")
        record["run_id"] = settings["run_id"]
        record["review_status"] = "not_reviewed"
        for column in COUNT_COLUMNS:
            record[f"corrected_{column}"] = None
            record[f"final_{column}"] = record[column]
        rows.append(record)
        sampled = int(digest(record["image_path"])[:8], 16) / 2**32 < settings["review_sample"]
        if flags or record["quality_status"] == "invalid" or sampled:
            review_rows.append({**record, "review_reason": record["quality_flags"] or "random_sample",
                                "review_status": "", "reviewer": "", "notes": ""})
    frame = pd.DataFrame(rows)
    if reviews_path:
        reviews = pd.read_csv(reviews_path, dtype=str, keep_default_na=False)
        if "image_path" not in reviews or "review_status" not in reviews:
            raise ValueError("Reviews require image_path and review_status columns")
        if reviews.image_path.duplicated().any() or not set(reviews.image_path) <= set(frame.image_path):
            raise ValueError("Reviews contain duplicate or unknown image paths; use the matching run/selection")
        if "run_id" not in reviews or not reviews.run_id.eq(settings["run_id"]).all():
            raise ValueError("Reviews must originate from the same run_id")
        for _, review in reviews.iterrows():
            status = review.review_status
            if not status:
                continue
            if status not in {"accepted", "corrected", "unusable"}:
                raise ValueError(f"Unknown review status: {status}")
            mask = frame.image_path == review.image_path
            if review.get("input_fingerprint") != frame.loc[mask, "input_fingerprint"].iloc[0]:
                raise ValueError("Reviewed image has changed since the template was created")
            if status == "accepted" and frame.loc[mask, "processing_status"].iloc[0] != "done":
                raise ValueError("Cannot accept counts for an image without successful detection")
            frame.loc[mask, "review_status"] = status
            for name in ["reviewer", "notes"]:
                frame.loc[mask, name] = str(review.get(name, ""))
            if status == "unusable":
                frame.loc[mask, [f"final_{c}" for c in COUNT_COLUMNS]] = None
            elif status == "corrected":
                values = []
                for column in COUNT_COLUMNS[:-1]:
                    value = float(review.get(f"corrected_{column}", "nan"))
                    if not math.isfinite(value) or value < 0 or not value.is_integer():
                        raise ValueError("Corrected reviews require all four nonnegative integer class counts")
                    values.append(int(value))
                for column, value in zip(COUNT_COLUMNS, values + [sum(values)]):
                    frame.loc[mask, f"corrected_{column}"] = value
                    frame.loc[mask, f"final_{column}"] = value
    for column in COUNT_COLUMNS:
        for name in [column, f"corrected_{column}", f"final_{column}"]:
            frame[name] = pd.array(frame[name], dtype="Int64")
    atomic_csv(frame, output / "image_cv.csv")
    hourly = frame.assign(time=pd.to_datetime(frame.captured_at).dt.floor("h"))
    grouped = hourly.groupby(["camera_id", "time"])
    aggregates = {"n_images": ("image_path", "size"), "n_counted": ("final_n_vehicle", "count")}
    aggregates.update({f"mean_{column}": (f"final_{column}", "mean") for column in COUNT_COLUMNS})
    atomic_csv(grouped.agg(**aggregates).reset_index(), output / "camera_hour_cv.csv")
    queue = pd.DataFrame(review_rows, columns=[*rows[0], "review_reason", "reviewer", "notes"])
    atomic_csv(queue, output / "review_queue.csv")
    # Never overwrite the human-editable template on resume/export.
    if not (output / "reviews.csv").exists():
        atomic_csv(queue, output / "reviews.csv")
    temporary = output / "detections.jsonl.tmp"
    temporary.write_text("\n".join(detections) + ("\n" if detections else ""), encoding="utf-8")
    temporary.replace(output / "detections.jsonl")
    summary = {"images": len(frame), "quality_status": frame.quality_status.value_counts().to_dict(),
               "processing_status": frame.processing_status.value_counts().to_dict(),
               "review_queue": len(queue), "run_id": settings["run_id"]}
    atomic_json(output / "summary.json", summary)
    return summary


def run_pipeline(*, images_root, index_path, roi_path, output, settings, config_path=None,
                 cameras=None, limit=None, reviews_path=None, detector=None):
    images_root, output = images_root.resolve(), output.resolve()
    if not images_root.is_dir():
        raise ValueError(f"Image folder does not exist: {images_root}")
    images, rois, config = load_inputs(index_path, roi_path, config_path)
    if cameras:
        unknown = set(cameras) - set(images.camera_id)
        if unknown:
            raise ValueError(f"Cameras not in index: {sorted(unknown)}")
        images = images[images.camera_id.isin(cameras)]
    if limit:
        # Distributed across the chosen cameras/times, rather than first N of one camera.
        positions = np.linspace(0, len(images)-1, min(limit, len(images)), dtype=int)
        images = images.iloc[positions]
    paths = [(images_root / path).resolve() for path in images.image_path]
    if any(not path.is_relative_to(images_root) for path in paths):
        raise ValueError("Image paths must remain inside --images")
    packages = {}
    package_names = ["Pillow", "numpy", "opencv-python"]
    if not settings["quality_only"]:
        package_names += ["ultralytics", "torch"]
    for name in package_names:
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    settings = dict(settings)
    settings.setdefault("motorcycle_conf", 0.15)
    if not settings["quality_only"] and detector is None:
        model_path = Path(settings["model"])
        if not model_path.is_file():
            raise ValueError("Supply a local YOLO weights file with --model; no automatic model download")
        settings["model_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
    identity = {"pipeline_version": 1, "settings": settings, "rois": rois, "quality_config": config,
                "images_root": str(images_root), "packages": packages}
    settings["run_id"] = digest(identity)
    output.mkdir(parents=True, exist_ok=True)
    manifest = output / "run.json"
    if manifest.exists() and json.loads(manifest.read_text(encoding="utf-8"))["run_id"] != settings["run_id"]:
        raise ValueError("Output contains a different configuration. Use a new --out folder.")
    atomic_json(manifest, {**identity, "run_id": settings["run_id"]})
    if not settings["quality_only"] and detector is None:
        os.environ.setdefault("YOLO_CONFIG_DIR", str(output / "ultralytics"))
        detector = yolo_detector(settings["model"], settings["conf"], settings["imgsz"], settings["device"],
                                 settings["motorcycle_conf"])
    records, reused = [], 0
    with sqlite3.connect(output / "checkpoint.sqlite") as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS results (path TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        try:
            for number, ((_, row), path) in enumerate(zip(images.iterrows(), paths), 1):
                try:
                    stat = path.stat()
                    stamp = [stat.st_size, stat.st_mtime_ns]
                except OSError:
                    stamp = None
                fingerprint = digest([str(path), stamp, str(row.camera_id), str(row.captured_at),
                                      str(row.get("is_blank", ""))])
                cached = connection.execute("SELECT payload FROM results WHERE path=?", (row.image_path,)).fetchone()
                record = json.loads(cached[0]) if cached else None
                if record and record.get("fingerprint") == fingerprint:
                    reused += 1
                else:
                    thresholds = {**config.get("defaults", {}), **config.get("cameras", {}).get(row.camera_id, {})}
                    record = process_image(row, path, rois.get(row.camera_id), thresholds, settings, detector)
                    record["fingerprint"] = fingerprint
                    connection.execute("INSERT OR REPLACE INTO results VALUES (?, ?)",
                                       (row.image_path, json.dumps(record, ensure_ascii=False, allow_nan=False)))
                records.append(record)
                if number % 50 == 0:
                    connection.commit()
                    print(f"Processed {number}/{len(images)} (cached {reused})", flush=True)
        finally:
            connection.commit()
    summary = export_results(records, output, settings, reviews_path)
    print(f"Finished {len(records)} images ({reused} cached). Output: {output}", flush=True)
    return summary
