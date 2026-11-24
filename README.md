# Bangkok CCTV Image Analysis — DSDE 2110403 (2026/1)

แปลงภาพจากกล้อง CCTV ของ กทม. **100 จุด รวม 61,319 ภาพ** ให้เป็นข้อมูลที่มีโครงสร้าง
นับรถภายในพื้นที่ถนนของแต่ละกล้อง เชื่อมข้อมูลภายนอก วิเคราะห์รูปแบบตามพื้นที่และเวลา แล้วแสดงผลบน dashboard

ส่งงาน: **อาทิตย์ 6 ธ.ค. 2026** (วิดีโอ 15 นาทีบน YouTube, slides PDF, source code)

## ส่วนประกอบของโปรเจกต์

| ส่วน | สถานะ | รายละเอียด |
|---|---|---|
| Required: Web scraping (≥ 3 แหล่ง) | เสร็จ (5 แหล่ง) | [docs/external_data.md](docs/external_data.md) |
| Computer Vision | Pipeline v1 + baseline eval แล้ว | ROI ครบ 100 กล้อง, YOLO, annotation และ evaluation |
| 1. Data Engineering | อยู่ระหว่างดำเนินการ | มี image index, external-data pipeline และ CV workflow; ยังต้องรัน CV ครบชุด |
| 2. Data Science | ยังไม่เสร็จ | วิเคราะห์ pattern และความสัมพันธ์กับข้อมูลภายนอก |
| 3. BI Dashboard | ยังไม่เสร็จ | แสดงผลตามกล้อง พื้นที่ และเวลา |
| 4. Insights | ยังไม่เสร็จ | สรุปข้อค้นพบและข้อจำกัด |

## ข้อมูล

- ภาพ: `cctv_images.zip` จาก Drive ของวิชา (61,319 ภาพ, 25–31 ส.ค. 2026 เวลา 06:00–21:00) — ไม่เก็บใน git
- ข้อมูลกล้อง: `data/raw/cctv_info.csv`
- ข้อมูลภายนอกที่รวมแล้ว: `data/external/image_external.csv.gz` (1 แถวต่อ 1 ภาพ) — ดู [docs/external_data.md](docs/external_data.md)
- พื้นที่นับรถ: `data/annotations/camera_rois.json` — polygon ROI ครบ 100 กล้อง
- Ground truth: `data/annotations/eval_yolo_motorcycle015.json` — annotate แล้ว 100 ภาพจาก 100 กล้อง
- ผล baseline ถาวร: [data/evaluation/pipeline_v1_2026-11-25](data/evaluation/pipeline_v1_2026-11-25/README.md)

ภาพต้นฉบับและ model weights เก็บนอก Git ต้องเตรียมไว้ในเครื่องก่อนรัน
ค่าปริยายอ่านภาพจาก `../Datasets/CCTV/cctv_images` และโมเดลจาก `../yolo26s.pt`
ระบุตำแหน่งอื่นด้วย `--images` และ `--model` ได้

## เริ่มต้น

ตัวอย่างสำหรับ PowerShell บน Windows รันจากโฟลเดอร์ repo:

```powershell
git clone https://github.com/E3-Embed/bkk-cctv-dsde.git
cd bkk-cctv-dsde
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-cv.txt
```

`requirements-cv.txt` รองรับ ROI editor, quality audit, annotation และ evaluation
หากต้องการรัน YOLO ให้ติดตั้งเพิ่ม:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-yolo.txt
```

งานเฉพาะข้อมูลภายนอกใช้ `requirements.txt` ได้ ส่วน GUI ต้องมี Tkinter
บน macOS/Linux เปลี่ยน `.\.venv\Scripts\python.exe` เป็น `.venv/bin/python`

## Computer Vision pipeline v1

```text
ภาพต้นฉบับ + ROI → ตรวจคุณภาพ → ภาพเดิม / Gamma / CLAHE
  → YOLO → กรองตาม ROI → จำนวนรถแยกประเภท → Human review → Output
```

| การตั้งค่าเริ่มต้น | ค่า |
|---|---|
| Model | YOLO26s, `imgsz=640`, CPU |
| Confidence: motorcycle | ≥ 0.15 (`--motorcycle-conf`) |
| Confidence: car / bus / truck | ≥ 0.25 (`--conf`) |
| Preprocessing | `none` — ใช้ภาพต้นฉบับ |
| กติกานับรถ | จุดกึ่งกลางขอบล่างของ bounding box อยู่ในหรือบนขอบ ROI |
| Human review | กรอบที่นับมี confidence < 0.40, quality flags และสุ่มภาพอีก 5% |

ภาพ decode ไม่ได้หรือทั้งเฟรมเป็นสีเดียวจะไม่ถูกนับ ส่วน blur/ความมืด/ความสว่างใช้เป็น flags
เมื่อกำหนด quality thresholds แล้ว ภาพที่ประมวลผลไม่ได้มี counts ว่าง; ตรวจสำเร็จแต่ไม่พบรถเป็น `0`
รุ่นนี้ยังไม่แก้ blur/glare อัตโนมัติ และไม่ทำ tracking ข้ามภาพ

ตรวจคุณภาพตัวอย่าง 1,000 ภาพที่กระจายตามกล้องและเวลา:

```powershell
.\.venv\Scripts\python.exe scripts/process_images.py --quality-only --limit 1000 --out data/interim/cv/my_quality_audit
```

รัน YOLO ตัวอย่าง 100 ภาพ โดยใช้ weights ที่มีอยู่ในเครื่อง แล้วสร้าง preview:

```powershell
.\.venv\Scripts\python.exe scripts/process_images.py --model ../yolo26s.pt --limit 100 --out data/interim/cv/my_sample
.\.venv\Scripts\python.exe scripts/preview_cv.py --out data/interim/cv/my_sample --limit 100
```

เปิด `review.html` ใน output folder เพื่อตรวจภาพและกรอบรถ ผลหลักอยู่ใน `image_cv.csv`,
`camera_hour_cv.csv`, `detections.jsonl` และ `review_queue.csv`
รันคำสั่งเดิมเพื่อ resume; เปลี่ยน model/threshold/ROI/preprocessing ให้ใช้ output folder ใหม่
นำ `--limit` ออกเมื่อต้องการประมวลผลครบชุด

รายละเอียด ROI editor, quality thresholds, preprocessing และ human review:
[docs/computer_vision.md](docs/computer_vision.md)

## Annotate และวัดประสิทธิภาพ

สร้าง ground truth ของรอบตัวอย่างใหม่ด้วยการลากกรอบรถ 4 ประเภท พร้อม ROI และเครื่องมือซูม/แก้ไขกรอบ:

```powershell
.\.venv\Scripts\python.exe scripts/annotate_vehicles.py --run data/interim/cv/my_sample --labels data/annotations/eval_my_sample.json
.\.venv\Scripts\python.exe scripts/evaluate_cv.py --run data/interim/cv/my_sample --labels data/annotations/eval_my_sample.json
```

ใส่ชื่อ Annotator แล้วกด **Save completed** ทุกภาพที่ตรวจเสร็จ รวมภาพที่ไม่มีรถ
รถนอก ROI ไม่จำเป็นต้อง annotate; รถคร่อมขอบให้ตีกรอบตามส่วนที่มองเห็น แล้วใช้จุดกึ่งกลางขอบล่างตัดสิน
ภาพที่คนอ่านไม่ได้ให้ระบุ **unusable** พร้อมเหตุผล ภาพที่ยังไม่ annotate จะไม่ถือว่าเป็นรถ 0 คัน

ผลอยู่ใน `<output>/evaluation/metrics.json` และ `per_image.csv` วัด MAE/RMSE/bias ของจำนวนรถ
และ Precision/Recall/F1 จาก raw predictions เทียบกับกรอบของคน
รายละเอียด: [docs/annotation_evaluation.md](docs/annotation_evaluation.md)

## ผล baseline — 25 พ.ย. 2026

Annotate ครบ 100 ภาพ: **ประเมิน 99 ภาพ, unusable 1 ภาพ, ไม่มี pipeline failure**
ใช้ค่า YOLO ตามตารางด้านบน และจับคู่กรอบ class เดียวกันที่ IoU ≥ 0.50 ภายใน ROI

| ประเภทรถ | Count MAE (คัน/ภาพ) | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Car | 1.7374 | 82.04% | 62.92% | 71.22% |
| Motorcycle | 1.5556 | 48.68% | 16.37% | 24.50% |
| Bus | 0.0606 | 84.62% | 73.33% | 78.57% |
| Truck | 0.3333 | 13.16% | 71.43% | 22.22% |
| จำนวนรวม / micro detection | **2.7980** | **71.57%** | **48.61%** | **57.90%** |

จำนวนรถรวมมี bias **−2.3333 คัน/ภาพ** และ RMSE **4.1935 คัน/ภาพ**
ประเด็นปรับปรุงคือ motorcycle recall และ truck precision
ชุดนี้ใช้ตรวจและปรับค่ามาแล้ว จึงเป็น development baseline; คะแนนนี้ไม่ใช่ mAP หรือ held-out test score
Bus/truck มี ground truth เพียง 15/7 คัน ต้องเพิ่มตัวอย่างก่อนสรุปผลของสอง class นี้

[Snapshot baseline](data/evaluation/pipeline_v1_2026-11-25/README.md) เก็บ labels, predictions,
config, metrics, ผลรายภาพ และ checksums สำหรับเทียบรอบถัดไป

## ข้อจำกัดในการใช้ผล

- จำนวนรถคือรถที่มองเห็น ณ เวลานั้น การบวก counts ข้ามภาพไม่ใช่จำนวนรถที่ผ่านถนนจริง
- กล้องเห็นพื้นที่ถนนต่างกัน ต้องพิจารณา ROI ก่อนเปรียบเทียบ counts ข้ามกล้อง
- มุมกล้องที่เปลี่ยนอาจทำให้ ROI ใช้ไม่ได้ แม้สัดส่วนภาพยังเท่าเดิม ต้องตรวจภาพประกอบ
- ต้อง calibrate quality thresholds และประเมิน preprocessing ก่อนเลือกรันครบชุด

## ตรวจสอบและโครงสร้าง repo

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

ตรวจล่าสุดผ่าน **31 tests** ครอบคลุม external data, ROI editor, pipeline, annotation และ evaluation
GUI tests จะเปิดหน้าต่างชั่วครู่เพื่อทดสอบการวาดและแก้ไข

```text
configs/        ตัวอย่าง quality thresholds
data/
  raw/          ข้อมูลต้นทาง, image index และ API cache
  external/     ตารางข้อมูลภายนอกพร้อมใช้
  annotations/  ROI และ ground-truth labels
  evaluation/   Snapshot ผลประเมินที่เก็บใน Git
  interim/      ผลรันและ checkpoint ในเครื่อง (ไม่เก็บใน Git)
docs/           คู่มือแต่ละส่วน
scripts/        คำสั่ง index, fetch, process, annotate และ evaluate
src/bkkcctv/
  external/     Pipeline ข้อมูลภายนอก
  vision/       Quality, ROI, inference และ evaluation
tests/
```
