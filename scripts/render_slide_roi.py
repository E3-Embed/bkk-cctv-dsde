"""สร้างภาพสไลด์ 1920×1080: ROI + กรอบตรวจจับของ YOLO26s fine-tuned 2 กล้อง (กลางวัน / กลางคืน)

ใช้กรอบจากชุดทดสอบที่ commit ไว้ (data/evaluation/finetune_yolo26s_cctv_v1/test/finetuned)
และ ROI จาก run.json ของชุดเดียวกัน ต้องมีภาพต้นฉบับในเครื่อง (ไม่อยู่ใน git)

    python scripts/render_slide_roi.py --images ../Datasets/CCTV/cctv_images

ผลลัพธ์: docs/figures/slides/cv_roi_detections.png
จำนวนรถที่เขียนบนภาพนับจากกรอบใน ROI ตามเกณฑ์ confidence ของรอบรัน และตรวจเทียบกับ image_cv.csv

ข้อความภาษาไทยต้องใช้ Pillow ที่มี raqm (ตรวจด้วย `PIL.features.check("raqm")`)
ถ้าไม่มี สคริปต์จะใช้ข้อความภาษาอังกฤษแทน บน macOS เปิดได้ด้วย
`brew install fribidi` แล้วรันโดยตั้ง `DYLD_LIBRARY_PATH=/opt/homebrew/lib`
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont, features

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "data/evaluation/finetune_yolo26s_cctv_v1/test/finetuned"
OUT = ROOT / "docs/figures/slides/cv_roi_detections.png"
EXAMPLES = (
    ("136/136_สะพานลอยใกล้บิ๊กซีเอ็กซ์ตร_รถมาจากแยกลาดพร้าว-มุ่งหน้า_20260830_105114.jpg", "day"),
    ("395/395_แยกเสาชิงช้า_แยกเสาชิงช้า_20260830_202057.jpg", "night"),
)
# สีตาม DESIGN.md ธีม Daylight
CANVAS, INK, INK2, ACCENT = "#FAFAFA", "#0A0A0B", "#5F6368", "#0077D4"
CLASS_COLORS = {"car": "#0077D4", "motorcycle": "#2E7D52", "bus": "#C23B2B", "truck": "#C23B2B"}
CLASSES = ("car", "motorcycle", "bus", "truck")
TEXT = {
    "th": {
        "car": "รถยนต์", "motorcycle": "จักรยานยนต์", "bus": "รถบัส", "truck": "รถบรรทุก",
        "day": "กลางวัน", "night": "กลางคืน", "month": "ส.ค.", "time": "{t} น.",
        "title": "พื้นที่นับรถ (ROI) และกรอบตรวจจับ",
        "sub": "YOLO26s fine-tuned · confidence ≥ {m} จักรยานยนต์, ≥ {o} รถประเภทอื่น"
               " · นับเมื่อจุดกึ่งกลางขอบล่างของกรอบอยู่ใน ROI",
        "size": "ภาพ {w}×{h} px", "tally": "นับใน ROI {n} คัน ({parts})", "none": "ไม่พบรถ",
        "busTruck": "รถบัส / รถบรรทุก", "outside": "นอก ROI (ไม่นับ)",
    },
    "en": {
        "car": "car", "motorcycle": "motorcycle", "bus": "bus", "truck": "truck",
        "day": "Daytime", "night": "Night", "month": "Aug", "time": "{t}",
        "title": "Counting area (ROI) and detections",
        "sub": "YOLO26s fine-tuned · confidence ≥ {m} motorcycle, ≥ {o} other classes"
               " · counted when the bottom-centre of a box is inside the ROI",
        "size": "{w}×{h} px frame", "tally": "Counted in ROI: {n} ({parts})", "none": "no vehicles",
        "busTruck": "bus / truck", "outside": "outside ROI (not counted)",
    },
}
LANG = "th" if features.check("raqm") else "en"
T = TEXT[LANG]
FONT_CANDIDATES = (
    "/System/Library/Fonts/Supplemental/Thonburi.ttc",
    "/System/Library/Fonts/Supplemental/SukhumvitSet.ttc",
    "C:/Windows/Fonts/LeelawUI.ttf",
    "C:/Windows/Fonts/tahoma.ttf",
    "/usr/share/fonts/truetype/tlwg/Garuda.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf",
)


def font(size: int) -> ImageFont.FreeTypeFont:
    engine = ImageFont.Layout.RAQM if LANG == "th" else ImageFont.Layout.BASIC
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size, layout_engine=engine)
    sys.exit("ไม่พบฟอนต์ที่รองรับภาษาไทย ระบุเพิ่มใน FONT_CANDIDATES")


def counted_boxes(image_path: str, run: dict) -> list[dict]:
    boxes = []
    with (RUN / "detections.jsonl").open(encoding="utf-8") as file:
        for line in file:
            box = json.loads(line)
            if box["image_path"] != image_path:
                continue
            threshold = run["motorcycle_conf"] if box["class_name"] == "motorcycle" else run["other_conf"]
            box["counted"] = box["inside_roi"] and box["confidence"] >= threshold
            boxes.append(box)
    return boxes


def render_panel(images: Path, image_path: str, label: str, run: dict, names: dict, size: tuple[int, int]):
    source = Image.open(images / image_path).convert("RGB")
    width, height = source.size
    scale = min(size[0] / width, size[1] / height)
    panel = source.resize((round(width * scale), round(height * scale)), Image.LANCZOS)

    camera_id = image_path.split("/")[0]
    polygon = run["rois"][camera_id]["polygon"]
    points = [(x * (width - 1) * scale, y * (height - 1) * scale) for x, y in polygon]
    overlay = Image.new("RGBA", panel.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).polygon(points, fill=(0, 119, 212, 40))
    panel = Image.alpha_composite(panel.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(panel)
    draw.line(points + points[:1], fill="#FFD400", width=4)

    boxes = counted_boxes(image_path, run)
    for box in boxes:
        x1, y1, x2, y2 = (v * scale for v in box["xyxy"])
        color = CLASS_COLORS[box["class_name"]] if box["counted"] else "#9AA0A8"
        draw.rectangle((x1, y1, x2, y2), outline="white", width=5)
        draw.rectangle((x1, y1, x2, y2), outline=color, width=3)

    counts = {name: sum(b["counted"] and b["class_name"] == name for b in boxes) for name in CLASSES}
    expected = pd.read_csv(RUN / "image_cv.csv", encoding="utf-8-sig").set_index("image_path").loc[image_path]
    for name in CLASSES:
        if counts[name] != int(expected[f"n_{name}"]):
            sys.exit(f"{image_path}: นับ {name} ได้ {counts[name]} แต่ image_cv.csv บันทึก {expected[f'n_{name}']}")
    captured = pd.Timestamp(expected["captured_at"])
    caption = f"#{camera_id} {names.get(int(camera_id), '')}"
    meta = " · ".join((
        T[label],
        f"{captured.day} {T['month']} 2026 " + T["time"].format(t=f"{captured:%H:%M}"),
        T["size"].format(w=width, h=height),
    ))
    parts = " · ".join(f"{T[k]} {v}" for k, v in counts.items() if v) or T["none"]
    return panel, caption, meta, T["tally"].format(n=sum(counts.values()), parts=parts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--images", type=Path, default=ROOT.parent / "Datasets/CCTV/cctv_images")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    missing = [p for p, _ in EXAMPLES if not (args.images / p).exists()]
    if missing:
        sys.exit("ไม่พบภาพต้นฉบับ:\n  " + "\n  ".join(str(args.images / p) for p in missing))

    run = json.loads((RUN / "run.json").read_text(encoding="utf-8"))
    info = pd.read_csv(ROOT / "data/external/cameras.csv")
    names = dict(zip(info["camera_id"], info["name_th" if LANG == "th" else "name_en"].fillna("")))
    if LANG == "en":
        print("Pillow ไม่มี raqm จึงใช้ข้อความภาษาอังกฤษ (ดูวิธีเปิดภาษาไทยใน docstring)")

    canvas = Image.new("RGB", (1920, 1080), CANVAS)
    draw = ImageDraw.Draw(canvas)
    draw.text((96, 56), T["title"], font=font(48), fill=INK)
    draw.text((96, 126), T["sub"].format(m=run["motorcycle_conf"], o=run["other_conf"]), font=font(26), fill=INK2)
    slot = (840, 660)
    for i, (image_path, label) in enumerate(EXAMPLES):
        panel, caption, meta, tally = render_panel(args.images, image_path, label, run, names, slot)
        x = 96 + i * (slot[0] + 48) + (slot[0] - panel.width) // 2
        canvas.paste(panel, (x, 190))
        y = 190 + panel.height + 18
        while draw.textlength(caption, font=font(30)) > slot[0] and len(caption) > 8:
            caption = caption[:-2].rstrip() + "…"
        draw.text((x, y), caption, font=font(30), fill=INK)
        draw.text((x, y + 44), meta, font=font(24), fill=INK2)
        draw.text((x, y + 80), tally, font=font(24), fill=ACCENT)

    legend_y = 1030
    x = 96
    for text, color in (
        ("ROI", "#FFD400"),
        (T["car"], CLASS_COLORS["car"]),
        (T["motorcycle"], CLASS_COLORS["motorcycle"]),
        (T["busTruck"], CLASS_COLORS["bus"]),
        (T["outside"], "#9AA0A8"),
    ):
        draw.rectangle((x, legend_y + 6, x + 22, legend_y + 26), outline=color, width=4)
        draw.text((x + 32, legend_y), text, font=font(22), fill=INK2)
        x += 52 + draw.textlength(text, font=font(22)) + 24

    args.out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(args.out)
    print(f"saved {args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out}")


if __name__ == "__main__":
    main()
