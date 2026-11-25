"""Select/copy 600 new CCTV images: six time bands per camera, temporal 400/100/100 split."""
import argparse
import hashlib
from itertools import permutations
import json
from pathlib import Path
import shutil
import sys
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bkkcctv.vision.evaluation import source_path
from bkkcctv.vision.quality import read_image

BANDS = [(6, 9), (9, 12), (12, 15), (15, 18), (18, 19), (19, 22)]


def remove_near_old(frame, old_paths, minutes=60):
    old = frame[frame.image_path.isin(old_paths)]
    keep = []
    for camera, group in frame.groupby("camera_id", sort=True):
        reference = old.loc[old.camera_id == camera, "captured_at"].to_numpy(dtype="datetime64[ns]").astype(np.int64)
        times = group.captured_at.to_numpy(dtype="datetime64[ns]").astype(np.int64)
        reference.sort()
        nearest = np.full(len(times), np.iinfo(np.int64).max, dtype=np.int64)
        if len(reference):
            positions = np.searchsorted(reference, times)
            right = positions < len(reference)
            nearest[right] = np.abs(times[right]-reference[positions[right]])
            left = positions > 0
            nearest[left] = np.minimum(nearest[left], np.abs(times[left]-reference[positions[left]-1]))
        keep.extend(group.index[nearest > minutes*60*1_000_000_000])
    return frame.loc[keep]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT.parent / "cctv_label_600_2026-11-25")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    target = args.out.resolve()
    archive = target.with_suffix(".zip")
    if target.exists() or archive.exists():
        parser.error("Destination already exists; choose a new --out to preserve previous labeling work")
    source = json.loads((ROOT / "data/evaluation/pipeline_v1_2026-11-25/run.json").read_text(encoding="utf-8"))
    images_root = Path(source["images_root"])
    frame = pd.read_csv(ROOT / "data/raw/image_index.csv.gz", dtype={"camera_id": str}, parse_dates=["captured_at"])
    old_paths = set()
    for path in (ROOT / "data").rglob("image_cv.csv"):
        old_paths.update(pd.read_csv(path, usecols=["image_path"]).image_path)
    candidates = remove_near_old(frame, old_paths)
    candidates = candidates[~candidates.is_blank & ~candidates.image_path.isin(old_paths)].copy()
    candidates["day"] = candidates.captured_at.dt.strftime("%Y-%m-%d")
    candidates["band"] = candidates.captured_at.dt.hour.map(
        lambda hour: next((i for i, (start, end) in enumerate(BANDS) if start <= hour < end), -1))
    seen_bytes, seen_pixels = set(), set()
    for number, relative in enumerate(sorted(old_paths), 1):
        path = source_path(images_root, relative)
        try:
            seen_bytes.add(hashlib.sha256(path.read_bytes()).hexdigest())
            seen_pixels.add(hashlib.sha256(read_image(path).tobytes()).hexdigest())
        except (OSError, ValueError):
            pass
    rng = np.random.default_rng(args.seed)
    rejected = []
    inspection_cache = {}

    def inspect(row):
        if row.image_path not in inspection_cache:
            try:
                path = source_path(images_root, row.image_path)
                content = path.read_bytes()
                image = read_image(path)
                if np.all(image == image[0, 0]):
                    inspection_cache[row.image_path] = None
                else:
                    inspection_cache[row.image_path] = (len(content), hashlib.sha256(content).hexdigest(),
                                                       hashlib.sha256(image.tobytes()).hexdigest(),
                                                       image.shape[1], image.shape[0])
            except (OSError, ValueError) as error:
                rejected.append({"image_path": row.image_path, "reason": str(error)})
                inspection_cache[row.image_path] = None
        return inspection_cache[row.image_path]

    selected = []
    for camera_number, camera in enumerate(sorted(frame.camera_id.unique(), key=int)):
        pool = candidates[candidates.camera_id == camera]
        test_days = ["2026-08-30", "2026-08-31"]
        if camera_number % 2:
            test_days.reverse()
        # Prefer different training days; allow outages on one day without leaking validation/test dates.
        plans = list(permutations(range(6)))
        rng.shuffle(plans)
        accepted = None
        for test_day in test_days:
            for bands in plans:
                groups = [pool[pool.day.isin(["2026-08-25", "2026-08-26", "2026-08-27", "2026-08-28"])
                               & (pool.band == band)] for band in bands[:4]]
                groups += [pool[(pool.day == "2026-08-29") & (pool.band == bands[4])],
                           pool[(pool.day == test_day) & (pool.band == bands[5])]]
                if any(group.empty for group in groups):
                    continue
                temporary, local_bytes, local_pixels = [], set(), set()
                for position, group in enumerate(groups):
                    found = None
                    choices = list(rng.permutation(group.index.to_numpy()))
                    day_counts = pd.Series([item["captured_at"][:10] for item in temporary]).value_counts().to_dict()
                    choices.sort(key=lambda index: day_counts.get(group.loc[index, "day"], 0))
                    for index in choices:
                        row = group.loc[index]
                        if position < 4 and day_counts.get(row.day, 0) >= 2:
                            continue
                        info = inspect(row)
                        if info is None:
                            continue
                        size, byte_sha, pixel_sha, width, height = info
                        if byte_sha in seen_bytes or byte_sha in local_bytes or pixel_sha in seen_pixels or pixel_sha in local_pixels:
                            continue
                        split = "train" if position < 4 else "val" if position == 4 else "test"
                        stamp = row.captured_at.strftime("%Y%m%d_%H%M%S")
                        start, end = BANDS[int(row.band)]
                        found = {"split": split, "camera_id": camera, "captured_at": str(row.captured_at),
                                 "time_band": f"{start:02d}:00-{end:02d}:00", "source_image_path": row.image_path,
                                 "image_path": f"images/{split}/cam{camera}_{stamp}.jpg", "width": width,
                                 "height": height, "bytes": size, "sha256": byte_sha,
                                 "pixel_sha256": pixel_sha, "assigned_to": "", "annotation_status": "pending"}
                        local_bytes.add(byte_sha)
                        local_pixels.add(pixel_sha)
                        break
                    if found is None:
                        break
                    temporary.append(found)
                if len(temporary) == 6:
                    accepted = temporary
                    seen_bytes.update(local_bytes)
                    seen_pixels.update(local_pixels)
                    break
            if accepted:
                break
        if not accepted:
            raise ValueError(f"Cannot fill six distinct time bands for camera {camera}; no output images copied")
        selected.extend(accepted)
        if (camera_number+1) % 20 == 0:
            print(f"Selected {len(selected)}/600 images", flush=True)
    manifest = pd.DataFrame(selected).sort_values(["split", "camera_id", "captured_at"]).reset_index(drop=True)
    assert len(manifest) == 600 and manifest.camera_id.nunique() == 100
    assert manifest.groupby("camera_id").size().eq(6).all()
    assert manifest.groupby("camera_id").time_band.nunique().eq(6).all()
    assert manifest.split.value_counts().to_dict() == {"train": 400, "test": 100, "val": 100}
    assert manifest.sha256.is_unique and manifest.pixel_sha256.is_unique and manifest.image_path.is_unique
    assert not set(manifest.source_image_path) & old_paths
    target.mkdir(parents=True)
    for row in manifest.to_dict("records"):
        destination = target / row["image_path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path(images_root, row["source_image_path"]), destination)
        assert hashlib.sha256(destination.read_bytes()).hexdigest() == row["sha256"]
    manifest.to_csv(target / "manifest.csv", index=False, encoding="utf-8-sig")
    for split in ["train", "val", "test"]:
        manifest[manifest.split == split].to_csv(target / f"manifest_{split}.csv", index=False, encoding="utf-8-sig")
        (target / "labels" / split).mkdir(parents=True)
    (target / "classes.txt").write_text("car\nmotorcycle\nbus\ntruck\n", encoding="utf-8")
    # Omitting path makes Ultralytics resolve split paths relative to this YAML file.
    (target / "dataset.yaml").write_text("train: images/train\nval: images/val\ntest: images/test\nnames:\n  0: car\n  1: motorcycle\n  2: bus\n  3: truck\n", encoding="utf-8")
    metadata = {"seed": args.seed, "images": len(manifest), "cameras": 100, "per_camera": 6,
                "split_counts": manifest.split.value_counts().to_dict(), "previously_processed_excluded": len(old_paths),
                "old_image_buffer_minutes": 60, "date_counts": manifest.captured_at.str[:10].value_counts().sort_index().to_dict(),
                "bands": manifest.time_band.value_counts().sort_index().to_dict(), "decode_rejections": len(rejected),
                "source_images_root": str(images_root), "selection": "same cameras; disjoint days; one image per time band per camera"}
    (target / "selection.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    guide = """# CCTV labeling batch — 600 new images

ชุดใหม่ 600 ภาพ จาก 100 กล้อง กล้องละ 6 ภาพ ครบ 6 ช่วงเวลา
Train 400 ภาพ (25–28 ส.ค.), Validation 100 ภาพ (29 ส.ค.), Test 100 ภาพ (30–31 ส.ค. 2026)
ภาพเดิมที่เคยผ่าน pipeline และช่วงห่างไม่เกิน 60 นาทีในกล้องเดียวกันถูกกันออก
ตรวจ decode/ภาพสีเดียวและ exact duplicates แล้ว ยังต้องให้คนตรวจความอ่านได้ของภาพ

## กติกา label

- Label รถทั้งภาพ รวมรถนอก ROI ให้ครบ 4 ประเภท: 0 car, 1 motorcycle, 2 bus, 3 truck
- ใช้กรอบ bounding box ตามส่วนรถที่มองเห็น กำหนดกติกา pickup/van/รถถูกบังร่วมกันก่อนเริ่ม
- อย่าเดารถที่ภาพเล็กจนอ่านไม่ได้ ให้แจ้ง sample/file และเหตุผลกลับมาเพื่อ review
- ภาพที่ไม่มีรถจริงให้ยืนยันว่าได้ตรวจแล้ว จึงค่อยสร้างไฟล์ label ว่าง
- ไม่สร้าง label ว่างให้ทุกภาพล่วงหน้า เพราะจะถูกตีความเป็นไม่มีรถ
- รักษาชื่อไฟล์ภาพและไฟล์ label ให้ตรงกัน ห้ามเปลี่ยนขนาด/crop/upscale ภาพระหว่าง label
- IDs ชุดนี้เป็น 0/1/2/3 สำหรับโมเดล 4 classes ต่างจาก COCO IDs 2/3/5/7 ใน pipeline เดิม

## ส่งต่อให้เพื่อน

ส่ง ZIP นี้หรือทั้งโฟลเดอร์ ใช้ classes.txt ตั้งชื่อ classes ใน CVAT/LabelImg/เครื่องมือที่เลือก
แยก task ตาม images/train, images/val, images/test และใช้ manifest.csv จด assigned_to/annotation_status
CVAT สามารถสร้างหลาย task แบ่งจำนวนภาพให้เพื่อน โดยใช้ label schema เดียวกัน
ส่งกลับแบบ YOLO detection: class_id x_center y_center width height (พิกัด normalized 0–1)
เก็บ .txt ที่ชื่อเดียวกับภาพใต้ labels/train, labels/val, labels/test
dataset.yaml เตรียมไว้สำหรับใช้หลังตรวจว่า annotation ครบแล้ว ยังไม่พร้อม train จนกว่า labels จะครบ

manifest.csv เก็บ source path เดิม ชื่อใหม่ เวลา กล้อง split และ checksums เพื่อตรวจย้อนกลับ
วัน train/val/test แยกกัน แต่กล้องซ้ำกันโดยตั้งใจเพื่อวัดการใช้กับกล้องเดิมในวันใหม่
Test เป็นภาพใหม่ที่ยังไม่ใช้เลือกโมเดล/threshold; เปิดดูเพื่อตรวจ label ได้ แต่เก็บคะแนนไว้ประเมินท้ายสุด
"""
    (target / "LABELING_GUIDE.md").write_text(guide, encoding="utf-8")
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as file:
        for path in sorted(target.rglob("*")):
            file.write(path, path.relative_to(target.parent))
    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    print(f"Copied and verified: {target}\nShare archive: {archive}", flush=True)


if __name__ == "__main__":
    main()
