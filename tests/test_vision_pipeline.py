import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
from PIL import Image
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
pytest.importorskip("cv2")
from bkkcctv.vision.pipeline import run_pipeline, load_inputs, yolo_detector
from bkkcctv.vision.quality import measure, improve, read_image

POLYGON = [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]


@pytest.mark.parametrize("conf,motorcycle_conf", [(0.25, 0.15), (0.1, 0.2)])
def test_yolo_class_confidence_thresholds(monkeypatch, conf, motorcycle_conf):
    candidates = [(cls, score) for cls, threshold in [(2, conf), (3, motorcycle_conf),
                                                     (5, conf), (7, conf)]
                  for score in [threshold-0.001, threshold, threshold+0.001]]
    calls = []

    def tensor(values):
        return SimpleNamespace(cpu=lambda: SimpleNamespace(tolist=lambda: values))

    def predict(image, **kwargs):
        calls.append(kwargs)
        # Simulate YOLO's strict candidate threshold, including boxes exactly at cutoff.
        kept = [(cls, score) for cls, score in candidates if score > kwargs["conf"]]
        return [SimpleNamespace(boxes=SimpleNamespace(
            xyxy=tensor([[10, 10, 20, 20] for _ in kept]),
            cls=tensor([cls for cls, _ in kept]), conf=tensor([score for _, score in kept])))]

    model = SimpleNamespace(names={2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}, predict=predict)
    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=lambda path: model))
    detector = yolo_detector("fake.pt", conf, 640, "cpu", motorcycle_conf)
    result = detector(np.zeros((60, 100, 3), dtype=np.uint8))
    assert calls[0]["conf"] < min(conf, motorcycle_conf)
    assert len(result) == 8
    for cls, threshold in [(2, conf), (3, motorcycle_conf), (5, conf), (7, conf)]:
        assert [item["confidence"] for item in result if item["class_id"] == cls] == [threshold, threshold+0.001]


def settings(**kwargs):
    return {"quality_only": False, "model": "fake", "conf": 0.25, "imgsz": 640,
            "device": "cpu", "preprocess": "none", "gamma": 0.8, "clip_limit": 2.0,
            "enhance_flagged_only": False, "review_conf": 0.4, "review_sample": 1.0, **kwargs}


def fixture_inputs(tmp_path):
    images = tmp_path / "images"
    images.mkdir()
    rng = np.random.default_rng(42)
    image = rng.integers(25, 200, (60, 100, 3), dtype=np.uint8)
    for name in ["ภาพดี.png", "repeat.png", "empty.png", "missing_roi.png"]:
        Image.fromarray(image).save(images / name)
    Image.new("RGB", (100, 60), "white").save(images / "blank.png")
    Image.new("RGB", (60, 100), "gray").save(images / "rotated.png")
    (images / "corrupt.jpg").write_bytes(b"not a jpeg")
    names = ["ภาพดี.png", "repeat.png", "empty.png", "blank.png", "corrupt.jpg", "rotated.png",
             "missing_roi.png", "missing.jpg"]
    frame = pd.DataFrame({"image_path": names, "camera_id": ["11"]*6 + ["12", "11"],
                          "captured_at": pd.date_range("2026-08-25 06:00", periods=8, freq="10min"),
                          "is_blank": [False]*8})
    index = tmp_path / "index.csv.gz"
    frame.to_csv(index, index=False)
    rois = tmp_path / "rois.json"
    rois.write_text(json.dumps({"version": 1, "coordinate_system": "normalized_xy", "cameras": {
        "11": {"polygon": POLYGON, "image_width": 100, "image_height": 60}}}), encoding="utf-8")
    return dict(images_root=images, index_path=index, roi_path=rois, output=tmp_path / "output")


def test_quality_measure_original_roi_and_enhancement(tmp_path):
    image = np.full((100, 100, 3), 80, dtype=np.uint8)
    image[:10] = 255  # Outside road ROI must not count as glare.
    metrics, flat = measure(image, POLYGON)
    assert not flat and metrics["bright_ratio"] == 0
    assert metrics["blur_score"] == 0
    assert metrics["brightness_mean"] == 80
    gamma = improve(image, "gamma", gamma=0.5)
    assert gamma[50, 50, 0] > image[50, 50, 0]
    assert improve(image, "clahe").shape == image.shape
    assert np.all(image[50, 50] == 80)  # Original is untouched.
    path = tmp_path / "รูป.png"
    rgb = np.zeros((20, 20, 3), dtype=np.uint8)
    rgb[:, :, 0] = 255
    Image.fromarray(rgb).save(path)
    assert read_image(path)[0, 0].tolist() == [0, 0, 255]


def test_pipeline_roi_nulls_checkpoint_and_review_roundtrip(tmp_path):
    args = fixture_inputs(tmp_path)
    calls = []

    def detector(image):
        calls.append(image.shape)
        if len(calls) == 3:
            return []
        return [{"class_id": 2, "confidence": 0.9, "xyxy": [20, 10, 40, 40]},
                {"class_id": 3, "confidence": 0.3, "xyxy": [50, 10, 60, 45]},
                {"class_id": 7, "confidence": 0.9, "xyxy": [0, 0, 10, 59]}]

    summary = run_pipeline(**args, settings=settings(), detector=detector)
    assert summary["images"] == 8 and len(calls) == 3
    frame = pd.read_csv(args["output"] / "image_cv.csv").set_index("image_path")
    assert frame.loc["ภาพดี.png", "n_vehicle"] == 2
    assert frame.loc["empty.png", "n_vehicle"] == 0
    assert frame.loc["blank.png", "quality_status"] == "invalid"
    assert frame.loc["corrupt.jpg", "processing_status"] == "decode_error"
    for name in ["blank.png", "corrupt.jpg", "rotated.png", "missing_roi.png", "missing.jpg"]:
        assert pd.isna(frame.loc[name, "n_vehicle"])
    assert "exact_repeat" in frame.loc["repeat.png", "quality_flags"]
    detections = [json.loads(line) for line in (args["output"] / "detections.jsonl").read_text().splitlines()]
    assert sum(item["inside_roi"] for item in detections) == 4
    reviews_path = args["output"] / "reviews.csv"
    reviews = pd.read_csv(reviews_path, dtype=object, keep_default_na=False)
    mask = reviews.image_path == "ภาพดี.png"
    reviews.loc[mask, "review_status"] = "corrected"
    for name, count in [("car", 5), ("motorcycle", 3), ("bus", 0), ("truck", 1)]:
        reviews.loc[mask, f"corrected_n_{name}"] = count
    reviews.loc[reviews.image_path == "repeat.png", "review_status"] = "unusable"
    reviews.to_csv(reviews_path, index=False)
    before = reviews_path.read_bytes()
    run_pipeline(**args, settings=settings(), reviews_path=reviews_path,
                 detector=lambda image: pytest.fail("Resume must not rerun YOLO"))
    assert reviews_path.read_bytes() == before
    frame = pd.read_csv(args["output"] / "image_cv.csv").set_index("image_path")
    assert frame.loc["ภาพดี.png", "n_vehicle"] == 2
    assert frame.loc["ภาพดี.png", "corrected_n_vehicle"] == 9
    assert frame.loc["ภาพดี.png", "final_n_vehicle"] == 9
    assert pd.isna(frame.loc["repeat.png", "final_n_vehicle"])
    hourly = pd.read_csv(args["output"] / "camera_hour_cv.csv")
    assert hourly.n_counted.sum() == 2
    assert hourly.n_images.sum() == 8
    with pytest.raises(ValueError, match="different configuration"):
        run_pipeline(**args, settings=settings(preprocess="gamma"), detector=detector)
    # Modified pixels are not reused from a prior checkpoint.
    Image.new("RGB", (100, 60), "white").save(args["images_root"] / "ภาพดี.png")
    run_pipeline(**args, settings=settings(), detector=detector)
    frame = pd.read_csv(args["output"] / "image_cv.csv").set_index("image_path")
    assert frame.loc["ภาพดี.png", "processing_status"] == "blank"
    with pytest.raises(ValueError, match="has changed"):
        run_pipeline(**args, settings=settings(), reviews_path=reviews_path, detector=detector)


def test_quality_only_and_per_camera_flags_do_not_reject(tmp_path):
    args = fixture_inputs(tmp_path)
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"defaults": {"blur_below": 1e10},
                                  "cameras": {"11": {"bright_ratio_above": 0}}}))
    run_pipeline(**args, config_path=config, settings=settings(quality_only=True),
                 detector=lambda image: pytest.fail("Quality-only must not call detector"))
    frame = pd.read_csv(args["output"] / "image_cv.csv").set_index("image_path")
    assert frame.loc["ภาพดี.png", "quality_status"] == "needs_review"
    assert frame.loc["ภาพดี.png", "processing_status"] == "quality_only"
    assert pd.isna(frame.loc["ภาพดี.png", "n_vehicle"])


def test_index_path_traversal_and_bad_thresholds(tmp_path):
    args = fixture_inputs(tmp_path)
    frame = pd.read_csv(args["index_path"])
    frame.loc[0, "image_path"] = "../outside.jpg"
    frame.to_csv(args["index_path"], index=False)
    with pytest.raises(ValueError, match="inside"):
        run_pipeline(**args, settings=settings(quality_only=True))
    config = tmp_path / "bad.json"
    config.write_text('{"defaults": {"dark_ratio_above": 2}}')
    with pytest.raises(ValueError, match="Ratio"):
        load_inputs(args["index_path"], args["roi_path"], config)


def test_detector_failure_preserves_checkpoint_for_resume(tmp_path):
    args = fixture_inputs(tmp_path)
    calls = []

    def failing_detector(image):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("simulated inference failure")
        return []

    with pytest.raises(RuntimeError, match="simulated"):
        run_pipeline(**args, settings=settings(), detector=failing_detector)
    resumed_calls = []

    def recovered(image):
        resumed_calls.append(1)
        return []

    summary = run_pipeline(**args, settings=settings(), detector=recovered)
    assert summary["images"] == 8
    assert len(resumed_calls) == 2  # First successful prediction survived the exception.
