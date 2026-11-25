from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
pytest.importorskip("cv2")
from bkkcctv.vision.resolution import crop_bounds, prepare_view, restore_boxes
from bkkcctv.vision.evaluation import inside_roi


def test_crop_scale_roundtrip_preserves_original_roi_decision():
    image = np.zeros((100, 200, 3), dtype=np.uint8)
    polygon = [[0.3, 0.2], [0.7, 0.2], [0.7, 0.8], [0.3, 0.8]]
    bounds = crop_bounds(polygon, 200, 100, margin=16)
    original = {"class_id": 3, "confidence": 0.8, "xyxy": [70, 30, 100, 70]}
    expected = inside_roi(original, polygon, 200, 100)
    for method in ["A", "B", "C", "D", "E"]:
        sr = lambda a: np.repeat(np.repeat(a, 2, axis=0), 2, axis=1)
        view, geometry = prepare_view(image, method, bounds, sr)
        mapped = {**original, "xyxy": [(value-(geometry["x0"] if i % 2 == 0 else geometry["y0"]))
                                        * (geometry["scale_x"] if i % 2 == 0 else geometry["scale_y"])
                                        for i, value in enumerate(original["xyxy"])]}
        restored = restore_boxes([mapped], geometry)[0]
        assert restored["xyxy"] == pytest.approx(original["xyxy"])
        assert inside_roi(restored, polygon, 200, 100) == expected
        assert view.shape[1] == geometry["prepared_width"]
    assert crop_bounds([[0, 0], [1, 0], [1, 1], [0, 1]], 200, 100) == [0, 0, 200, 100]
    with pytest.raises(ValueError, match="exactly 2x"):
        prepare_view(image, "C", bounds, lambda x: x)


def test_bgr_rgb_super_resolution_adapter(tmp_path, monkeypatch):
    torch = pytest.importorskip("torch")
    from types import SimpleNamespace
    from bkkcctv.vision.resolution import load_super_resolver

    class Descriptor:
        scale = 2

        def eval(self):
            return self

        def __call__(self, tensor):
            assert tensor[0, :, 0, 0].tolist() == [1, 0, 0]  # Red RGB
            return tensor.repeat_interleave(2, dim=2).repeat_interleave(2, dim=3)

    monkeypatch.setitem(sys.modules, "spandrel", SimpleNamespace(
        ImageModelDescriptor=Descriptor,
        ModelLoader=lambda **kwargs: SimpleNamespace(load_from_file=lambda path: Descriptor())))
    image = np.zeros((3, 5, 3), dtype=np.uint8)
    image[:, :, 2] = 255  # Red BGR
    result = load_super_resolver(tmp_path / "fake.pth")(image)
    assert result.shape == (6, 10, 3)
    assert result[0, 0].tolist() == [0, 0, 255]
