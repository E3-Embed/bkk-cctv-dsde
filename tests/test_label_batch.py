"""Ensure the labeling sample cannot leak adjacent frames from previous evaluation."""
import importlib.util
from pathlib import Path

import pandas as pd


def test_old_image_buffer_includes_boundary_and_respects_camera():
    script = Path(__file__).resolve().parents[1] / "scripts/prepare_label_batch.py"
    spec = importlib.util.spec_from_file_location("label_batch", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    frame = pd.DataFrame({
        "camera_id": ["11"]*5 + ["12"],
        "image_path": ["old.jpg", "before61.jpg", "before60.jpg", "after60.jpg", "after61.jpg", "other.jpg"],
        "captured_at": pd.to_datetime(["2026-08-25 12:00", "2026-08-25 10:59", "2026-08-25 11:00",
                                       "2026-08-25 13:00", "2026-08-25 13:01", "2026-08-25 12:00"]),
    })
    selected = module.remove_near_old(frame, {"old.jpg"})
    assert set(selected.image_path) == {"before61.jpg", "after61.jpg", "other.jpg"}
