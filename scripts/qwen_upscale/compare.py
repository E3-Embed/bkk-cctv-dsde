"""Compare Qwen 2x with a bicubic 2x control and the unaltered camera frame."""
import json
import sys

import yaml
from PIL import Image, ImageDraw

from run_upscale import DEFAULT_IMAGE, PROJECT, REPO

DATASET = PROJECT / "cctv_label_600_2026-11-25"
sys.path.insert(0, str(REPO / "src"))

from bkkcctv.vision.evaluation import inside_roi, match_boxes, pixel_boxes
from bkkcctv.vision.pipeline import VEHICLE_IDS_BY_NAME, yolo_vehicle_predictor
from bkkcctv.vision.quality import read_image
from ultralytics import YOLO

image = DEFAULT_IMAGE
output = PROJECT / "output/qwen_upscale_1815"
output.mkdir(parents=True, exist_ok=True)
with Image.open(image) as loaded:
    original = loaded.convert("RGB")
size = original.width * 2, original.height * 2
bicubic = original.resize(size, Image.Resampling.BICUBIC)
bicubic_path = output / "bicubic_2x.png"
bicubic.save(bicubic_path)
paths = {"Original": image, "Bicubic 2x": bicubic_path}
for name in ("FSRCNN", "EDSR"):
    candidate = output / f"{name.lower()}_2x.png"
    if candidate.is_file():
        paths[f"{name} 2x"] = candidate
if (output / "run.json").exists():
    result = json.loads((output / "run.json").read_text(encoding="utf-8"))
    if result["image"] != image.name:
        raise ValueError("Qwen result does not match the benchmark frame")
    paths["Qwen 2x"] = output / result["result"]

roi = json.loads((REPO / "data/annotations/camera_rois.json").read_text(encoding="utf-8"))
polygon = roi["cameras"]["1815"]["polygon"]
classes = yaml.safe_load((DATASET / "dataset.yaml").read_text(encoding="utf-8"))["names"]
label = DATASET / "labels/test" / image.with_suffix(".txt").name
truth = []
for row in label.read_text(encoding="utf-8-sig").splitlines():
    cls, cx, cy, w, h = map(float, row.split())
    truth.append({
        "class_id": VEHICLE_IDS_BY_NAME[classes[int(cls)]],
        "xyxy": [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
    })
model_path = DATASET / "training_runs/yolo26s_cctv_v1/weights/best.pt"
detect = yolo_vehicle_predictor(YOLO(str(model_path)), .10, 640, 0, .25)
moto = VEHICLE_IDS_BY_NAME["motorcycle"]
report = {}
for name, path in paths.items():
    image_data = read_image(path)
    height, width = image_data.shape[:2]
    gt = [b for b in pixel_boxes(truth, width, height) if inside_roi(b, polygon, width, height)]
    detections = [b for b in detect(image_data) if inside_roi(b, polygon, width, height)]
    report[name] = {
        "size": [width, height],
        "roi_count": len(detections),
        "roi_count_ground_truth": len(gt),
        "roi_count_absolute_error": abs(len(detections) - len(gt)),
        "roi_motorcycle_count": sum(b["class_id"] == moto for b in detections),
        "roi_motorcycle_ground_truth": sum(b["class_id"] == moto for b in gt),
        "roi_motorcycle_at_iou_0.5": match_boxes(gt, detections, .5)[moto],
    }

zoom = (304, 334, 516, 576)
gap = 12
preview_width, preview_height = size
zoom_size = ((zoom[2] - zoom[0]) * 2, (zoom[3] - zoom[1]) * 2)
board = Image.new("RGB", ((preview_width + gap) * len(paths) - gap, 2 * gap + 48 + preview_height + zoom_size[1]), "#10161b")
draw = ImageDraw.Draw(board)
for i, (name, path) in enumerate(paths.items()):
    x = i * (preview_width + gap)
    with Image.open(path) as source:
        panel = source.convert("RGB").resize(size, Image.Resampling.NEAREST)
    draw.text((x + gap, gap), name, fill="white", font_size=20)
    board.paste(panel, (x, 40))
    crop = panel.crop(zoom).resize(zoom_size, Image.Resampling.NEAREST)
    board.paste(crop, (x + (preview_width - zoom_size[0]) // 2, preview_height + 52))
if "Qwen 2x" in paths:
    board.save(output / "comparison.png")
    metrics_path = output / "metrics.json"
else:
    board.save(output / "controls.png")
    metrics_path = output / "control_metrics.json"
metrics_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
