import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
from PIL import Image
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
pytest.importorskip("cv2")
from bkkcctv.vision.evaluation import (evaluate, file_sha256, load_run, match_boxes, open_labels,
                                       save_annotation, validate_boxes)
from bkkcctv.vision.pipeline import run_pipeline


def sample_run(tmp_path):
    images = tmp_path / "images"
    images.mkdir()
    for name in ["ภาพหนึ่ง.png", "empty.png"]:
        pixels = np.random.default_rng(1).integers(20, 200, size=(100, 100, 3), dtype=np.uint8)
        Image.fromarray(pixels).save(images / name)
    index = tmp_path / "index.csv"
    pd.DataFrame({"camera_id": [11, 11], "image_path": ["ภาพหนึ่ง.png", "empty.png"],
                  "captured_at": ["2026-08-25 06:00:00", "2026-08-25 06:10:00"]}).to_csv(index, index=False)
    rois = tmp_path / "rois.json"
    rois.write_text(json.dumps({"version": 1, "coordinate_system": "normalized_xy", "cameras": {
        "11": {"image_width": 100, "image_height": 100, "polygon": [[0, 0], [1, 0], [1, 1], [0, 1]]}}}))
    settings = {"quality_only": False, "model": "fake", "conf": 0.25, "motorcycle_conf": 0.15,
                "imgsz": 640, "device": "cpu", "preprocess": "none", "gamma": 0.8, "clip_limit": 2,
                "enhance_flagged_only": False, "review_conf": 0.4, "review_sample": 0}
    calls = []

    def detector(image):
        calls.append(1)
        return ([{"class_id": 2, "confidence": 0.9, "xyxy": [10, 10, 30, 30]},
                 {"class_id": 2, "confidence": 0.8, "xyxy": [10, 10, 30, 30]},
                 {"class_id": 5, "confidence": 0.9, "xyxy": [50, 50, 70, 70]}] if len(calls) == 1 else [])

    folder = tmp_path / "run"
    run_pipeline(images_root=images, index_path=index, roi_path=rois, output=folder,
                 settings=settings, detector=detector)
    return folder, images, tmp_path / "labels.json"


def test_independent_labels_counts_and_detection_matching(tmp_path):
    run, images, destination = sample_run(tmp_path)
    _, labels = open_labels(run, destination)
    with pytest.raises(ValueError, match="No completed"):
        destination.write_text(json.dumps(labels))
        evaluate(run, destination, tmp_path / "metrics")
    first, second = labels["samples"]
    boxes = [{"class_id": 2, "xyxy": [0.1, 0.1, 0.3, 0.3]},
             {"class_id": 3, "xyxy": [0.5, 0.5, 0.7, 0.7]}]
    labels = save_annotation(labels, destination, first, images / first["image_path"], 100, 100,
                             boxes, "annotated", "Tester", "")
    assert len(labels["images"]) == 1  # Unannotated second image must not be treated as empty.
    result = evaluate(run, destination, tmp_path / "metrics")
    assert result["evaluated_images"] == 1 and result["unannotated_images"] == 1
    assert result["detection_metrics"]["micro"] == {"tp": 1, "fp": 2, "fn": 1,
                                                     "precision": 1/3, "recall": 0.5, "f1": 0.4}
    labels = save_annotation(labels, destination, second, images / second["image_path"], 100, 100,
                             [], "annotated", "Tester", "No vehicles")
    result = evaluate(run, destination, tmp_path / "metrics")
    assert result["count_metrics"]["total"]["mae"] == 0.5
    assert result["count_metrics"]["total"]["exact_count_rate"] == 0.5
    assert result["detection_metrics"]["truck"]["precision"] is None
    frame_path = run / "image_cv.csv"
    frame = pd.read_csv(frame_path)
    failed_frame = frame.copy()
    failed_frame.loc[0, "processing_status"] = "decode_error"
    failed_frame.to_csv(frame_path, index=False)
    failed = evaluate(run, destination, tmp_path / "metrics")
    assert failed["pipeline_failures"] == 1
    assert failed["detection_metrics"]["micro"]["fn"] == 2
    frame.to_csv(frame_path, index=False)
    # Exact IoU threshold is inclusive; two duplicate predictions cannot match one GT twice.
    truth = [{"class_id": 2, "xyxy": [0, 0, 10, 10]}]
    predicted = [{"class_id": 2, "confidence": 0.9, "xyxy": [0, 0, 5, 10]}]*2
    assert match_boxes(truth, predicted, 0.5)[2] == {"tp": 1, "fp": 1, "fn": 0}
    with pytest.raises(ValueError, match="positive area"):
        validate_boxes([{"class_id": 2, "xyxy": [0.1, 0.1, 0.1, 0.2]}])
    labels = save_annotation(labels, destination, second, images / second["image_path"], 100, 100,
                             [], "unusable", "Tester", "Unreadable road")
    assert evaluate(run, destination, tmp_path / "metrics")["unusable_images"] == 1
    (images / first["image_path"]).write_bytes(b"changed image")
    with pytest.raises(ValueError, match="changed after annotation"):
        evaluate(run, destination, tmp_path / "metrics")


def test_label_editor_draw_edit_undo_save_reload(tmp_path, monkeypatch):
    import tkinter as tk

    run, images, destination = sample_run(tmp_path)
    spec = importlib.util.spec_from_file_location("vehicle_editor", ROOT / "scripts/annotate_vehicles.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.messagebox, "askyesno", lambda *args: True)
    args = SimpleNamespace(run=run, labels=destination)
    root = tk.Tk()
    try:
        editor = module.Editor(root, args)
        root.update()
        assert not editor.boxes  # No YOLO prefilling.
        editor.annotator.set("Tester")

        def event(x, y):
            return SimpleNamespace(x=editor.ox+x*editor.w-editor.canvas.canvasx(0),
                                   y=editor.oy+y*editor.h-editor.canvas.canvasy(0))

        editor.press(event(0.1, 0.1))
        editor.motion(event(0.3, 0.3))
        editor.release(event(0.3, 0.3))
        assert editor.boxes[0]["xyxy"] == pytest.approx([0.1, 0.1, 0.3, 0.3], abs=0.003)
        editor.class_var.set("motorcycle")
        editor.reclassify()
        assert editor.boxes[0]["class_id"] == 3
        editor.mode.set("Edit")
        editor.press(event(0.3, 0.3))
        editor.motion(event(0.4, 0.4))
        editor.release(event(0.4, 0.4))
        assert editor.boxes[0]["xyxy"][2:] == pytest.approx([0.4, 0.4], abs=0.003)
        editor.undo()
        assert editor.boxes[0]["xyxy"] == pytest.approx([0.1, 0.1, 0.3, 0.3], abs=0.003)
        editor.change_zoom(2)
        root.update()
        assert editor.boxes[0]["xyxy"] == pytest.approx([0.1, 0.1, 0.3, 0.3], abs=0.003)
        editor.press(event(0.2, 0.2))
        editor.motion(event(0.3, 0.3))
        editor.release(event(0.3, 0.3))
        assert editor.boxes[0]["xyxy"] == pytest.approx([0.2, 0.2, 0.4, 0.4], abs=0.003)
        editor.undo()
        assert editor.save()
        editor.navigate(1)
        assert not editor.boxes
        assert editor.save()  # Explicitly confirmed zero-vehicle image.
        editor.navigate(-1)
        assert editor.boxes[0]["class_id"] == 3
        editor.selected = 0
        editor.delete()
        assert not editor.boxes
        editor.undo()
        assert len(editor.boxes) == 1
        loaded = module.Editor(tk.Toplevel(root), args)
        assert loaded.boxes[0]["class_id"] == 3
    finally:
        root.destroy()
