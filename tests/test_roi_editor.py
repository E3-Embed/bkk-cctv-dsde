"""Check persisted ROI coordinates and editor interactions without manual clicks."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location(
    "annotate_roi", Path(__file__).resolve().parents[1] / "scripts/annotate_roi.py")
roi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(roi)


def test_polygon_and_atomic_save(tmp_path):
    points = [(0.2, 0.2), (0.8, 0.2), (0.8, 0.9), (0.2, 0.9)]
    roi.validate_polygon(points)
    for invalid in [points[:2], [(0, 0), (0.5, 0.5), (1, 1)],
                    [(0, 0), (1.1, 0), (0, 1)], [points[0], points[0], points[1]],
                    [(0, 0), (1, 1), (0, 1), (0.8, 0)]]:
        with pytest.raises(ValueError):
            roi.validate_polygon(invalid)
    output = tmp_path / "annotations/rois.json"
    roi.save_rois(output, {"11": {"polygon": points}})
    roi.save_rois(output, {"12": {"polygon": points}})
    saved = json.loads(output.read_text())
    assert saved["coordinate_system"] == "normalized_xy"
    assert set(saved["cameras"]) == {"12"}
    assert not output.with_suffix(".json.tmp").exists()


def test_editor_save_reload_and_camera_switch(tmp_path):
    # A real Tk window checks image scaling, input events and JSON round-tripping.
    Image = pytest.importorskip("PIL.Image")
    tk = pytest.importorskip("tkinter")
    index = tmp_path / "index.csv"
    index.write_text("camera_id,image_path,is_blank\n"
                     "11,11_noon_120000.jpg,False\n"
                     "11,11_night_200000.jpg,False\n"
                     "12,12_noon_120000.jpg,False\n"
                     "13,blank.jpg,True\n", encoding="utf-8")
    for name in ["11_noon_120000.jpg", "11_night_200000.jpg", "12_noon_120000.jpg"]:
        Image.new("RGB", (640, 360), "gray").save(tmp_path / name)
    args = SimpleNamespace(index=index, images=tmp_path, out=tmp_path / "rois.json")
    root = tk.Tk()
    try:
        editor = roi.Editor(root, args)
        root.update()
        assert list(editor.cameras) == ["11", "12"]
        for x, y in [(0.2, 0.2), (0.8, 0.2), (0.8, 0.9), (0.2, 0.9)]:
            editor.click(SimpleNamespace(x=editor.ox+x*editor.w, y=editor.oy+y*editor.h))
        original = editor.points.copy()
        editor.clear()
        editor.undo()
        assert editor.points == original
        editor.click(SimpleNamespace(x=editor.ox+0.2*editor.w, y=editor.oy+0.2*editor.h))
        editor.move(SimpleNamespace(x=editor.ox+0.3*editor.w, y=editor.oy+0.3*editor.h))
        assert editor.points[0] == pytest.approx((0.3, 0.3))
        editor.undo()
        assert editor.save()
        assert not editor.dirty
        editor.step_image(1)
        assert editor.points == original
        editor.step_camera(1)
        assert editor.camera == "12" and not editor.points
        editor.step_camera(-1)
        assert editor.points == original
        root.geometry("800x600")
        root.update()
        assert editor.points == original
        loaded = roi.Editor(tk.Toplevel(root), args)
        assert loaded.points == original
    finally:
        root.destroy()
