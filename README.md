# Bangkok CCTV Image Analysis — DSDE 2110403 (2026/1)

แปลงภาพจากกล้อง CCTV ของ กทม. **100 จุด รวม 61,319 ภาพ** ให้เป็นข้อมูลที่มีโครงสร้าง
นับรถภายในพื้นที่ถนนของแต่ละกล้อง เชื่อมข้อมูลภายนอก วิเคราะห์รูปแบบตามพื้นที่และเวลา แล้วแสดงผลบน dashboard

ส่งงาน: **อาทิตย์ 6 ธ.ค. 2026** (วิดีโอ 15 นาทีบน YouTube, slides PDF, source code)

## ลิงก์ส่งงาน

| รายการ | ลิงก์ |
|---|---|
| วิดีโอนำเสนอ (YouTube) | _TODO: ใส่ลิงก์_ |
| Google Drive (source code + slides PDF, anyone with the link) | _TODO: ใส่ลิงก์_ |
| BI Dashboard | _TODO: ใส่ URL_ (รันในเครื่องได้ตาม [dashboard/README.md](dashboard/README.md)) |

ไฟล์ zip ของ source code สำหรับอัปโหลด Drive สร้างด้วย `bash scripts/package_submission.sh`
ผลอยู่ที่ `dist/bkk-cctv-dsde-source.zip` (เฉพาะไฟล์ที่ commit ไว้ ไม่มีภาพ CCTV, `node_modules` และ `.next`)

## ส่วนประกอบของโปรเจกต์

| ส่วน | สถานะ | รายละเอียด |
|---|---|---|
| Required: Web scraping (≥ 3 แหล่ง) | เสร็จ (5 แหล่ง) | [docs/external_data.md](docs/external_data.md) |
| Computer Vision | มีผลรันพร้อมวิเคราะห์ | YOLO26s fine-tuned บนภาพต้นฉบับจาก 99 กล้อง |
| 1. Data Engineering | เสร็จ | [docs/data_engineering.md](docs/data_engineering.md) — ทำความสะอาด ตรวจคุณภาพภาพ ตาราง gold (images / camera_hour / cameras) นโยบายความครบของข้อมูล และ workflow คำสั่งเดียว (`make data`) |
| 2. Data Science | เสร็จ | [โน้ตบุ๊กวิเคราะห์](notebooks/traffic_data_science.ipynb) — ความไม่สมดุลระหว่างทิศทาง ฝน เวลาหน่วงบนรัชดาฯ และรูปแบบรายวัน |
| 3. BI Dashboard | เสร็จ | [dashboard/README.md](dashboard/README.md) — Next.js 5 หน้า: ภาพรวม แผนที่ 99 กล้อง รายละเอียดรายกล้อง 4 ข้อค้นพบ และที่มาข้อมูล · รันด้วย `cd dashboard && npm ci && npm run dev` ([วิธีรัน](#bi-dashboard)) |
| 4. Insights | เสร็จ | [ข้อค้นพบ 4 ข้อ](reports/traffic_insights.md) พร้อมตัวเลข ข้อเสนอแนะ และข้อจำกัด |

## ข้อมูล

- ภาพ: `cctv_images.zip` จาก Drive ของวิชา (61,319 ภาพ, 25–31 ส.ค. 2026 เวลา 06:00–21:00) — ไม่เก็บใน git
- ข้อมูลกล้อง: `data/raw/cctv_info.csv`
- ข้อมูลภายนอกที่รวมแล้ว: `data/external/image_external.csv.gz` (1 แถวต่อ 1 ภาพ) — ดู [docs/external_data.md](docs/external_data.md)
- ตารางพร้อมวิเคราะห์ (gold): `data/processed/{images,camera_hour,cameras}.parquet` — สร้างด้วย `make data` จากข้อมูลใน repo
  หรือดาวน์โหลดชุดที่ build ไว้แล้วได้ที่ [release `data-v1`](../../releases/tag/data-v1) ดู [docs/data_engineering.md](docs/data_engineering.md)
- พื้นที่นับรถ: `data/annotations/camera_rois.json` — polygon ROI ครบ 100 กล้อง
- Ground truth: `data/annotations/eval_yolo_motorcycle015.json` — annotate แล้ว 100 ภาพจาก 100 กล้อง
- ผล baseline ถาวร: [data/evaluation/pipeline_v1_2026-11-25](data/evaluation/pipeline_v1_2026-11-25/README.md)

ภาพต้นฉบับและ model weights เก็บนอก Git ต้องเตรียมไว้ในเครื่องก่อนรัน
ค่าปริยายอ่านภาพจาก `../Datasets/CCTV/cctv_images` และโมเดลจาก `../yolo26s.pt`
ระบุตำแหน่งอื่นด้วย `--images` และ `--model` ได้

## ผลนับรถสำหรับวิเคราะห์

ชุดผล [`data/processed/yolo26s_finetuned_gpu/`](data/processed/yolo26s_finetuned_gpu)
มาจากการรัน YOLO26s ที่ fine-tune แล้ว (`best.pt`) บน GPU โดยใช้ภาพต้นฉบับ
(`preprocess=none`, `imgsz=640`) เกณฑ์ confidence คือ `0.25` สำหรับมอเตอร์ไซค์
และ `0.10` สำหรับรถยนต์ รถบัส และรถบรรทุก
นับกรอบที่จุดกึ่งกลางขอบล่างอยู่ในหรือบนขอบ ROI

| ไฟล์ | ใช้ทำอะไร |
|---|---|
| [`image_cv.csv.gz`](data/processed/yolo26s_finetuned_gpu/image_cv.csv.gz) | หนึ่งแถวต่อภาพ เชื่อมกับ `data/external/image_external.csv.gz` ด้วย `image_path` และอ่าน gzip ได้โดยตรงด้วย `pandas.read_csv` |
| [`camera_hour_cv.csv`](data/processed/yolo26s_finetuned_gpu/camera_hour_cv.csv) | หนึ่งแถวต่อกล้องและชั่วโมง เชื่อมกับ `data/external/camera_hour_external.csv` ด้วย `camera_id` และ `time` โดยปรับชนิดข้อมูลและเวลาให้ตรงกันก่อน join |
| [`run.json`](data/processed/yolo26s_finetuned_gpu/run.json) · [`summary.json`](data/processed/yolo26s_finetuned_gpu/summary.json) | การตั้งค่าโมเดลและ ROI พร้อมยอดภาพตามสถานะสำหรับตรวจสอบย้อนกลับ |

รอบนี้ครอบคลุม **60,704 ภาพจาก 99 กล้อง** หลังตัดกล้อง `1815` ออก
ประมวลผลสำเร็จ **60,204 ภาพ** และอีก **500 ภาพ** มีสถานะ `roi_mismatch`
จากสัดส่วนภาพที่ไม่ตรงกับ ROI อ้างอิง ให้เก็บค่านับของภาพเหล่านี้เป็น missing
ส่วน `0` หมายถึงภาพที่ประมวลผลสำเร็จและโมเดลนับรถได้ศูนย์คัน

- **รายภาพ** ใช้ `final_n_vehicle` หรือ `final_n_car`, `final_n_motorcycle`, `final_n_bus`, `final_n_truck` สำหรับค่าผลลัพธ์ และใช้ `n_*` สำหรับผลทำนายดิบ ตรวจ `processing_status` และ `review_status` ก่อนกรองข้อมูล
- **รายชั่วโมง** `mean_n_vehicle` และ `mean_n_*` คือจำนวนรถเฉลี่ยต่อภาพที่มีค่านับ ใช้ `n_counted` คู่กับ `n_images` เพื่อตรวจความครอบคลุมของกล้องในชั่วโมงนั้น ชั่วโมงที่ไม่มีภาพนับได้มีค่าเฉลี่ยว่าง
- **Human review** มี **41,797 ภาพ** ในคิวของรอบรัน แบ่งเป็นภาพที่ถูก flag **40,802 ภาพ** และภาพสุ่มตรวจ **995 ภาพ** ผลที่เผยแพร่รอบนี้ยังเป็นค่าทำนายจากโมเดล แม้ชื่อคอลัมน์จะขึ้นต้นด้วย `final_`

## เริ่มต้น

สำหรับ Data Science ให้ติดตั้ง `requirements.txt` และ Jupyter แล้วรัน `python scripts/build_dataset.py`
จากโฟลเดอร์ repo เพื่อสร้างตาราง gold จากไฟล์ที่ commit ไว้ จากนั้นเปิด
[`notebooks/traffic_data_science.ipynb`](notebooks/traffic_data_science.ipynb) และกด **Run All**
ทุกครั้งที่รัน ผลสรุป CSV และกราฟจะอยู่ในโฟลเดอร์ย่อยของ `data/interim/traffic_analysis/`

ผลสรุปสำหรับนำไปใช้กับ Dashboard มีพร้อมดาวน์โหลดใน [`data/processed/traffic_analysis/`](data/processed/traffic_analysis)
ชุดนี้คำนวณจากภาพวันที่ 25–31 ส.ค. 2026 และตาราง gold ที่สร้างจาก commit `aefa64c` เวลาในตารางเป็นเวลาไทย (ICT)

| ผลวิเคราะห์ | CSV พร้อมใช้ | ระดับข้อมูล |
|---|---|---|
| Q1 ทิศทาง | [tidal_hour_profiles.csv](data/processed/traffic_analysis/tidal_hour_profiles.csv) · [tidal_swing.csv](data/processed/traffic_analysis/tidal_swing.csv) | คู่กล้อง × ชั่วโมงของวัน พร้อมดัชนีหลังปรับสเกลตามกล้อง (`mean_imbalance`) และดัชนีดิบ · หนึ่งแถวต่อคู่ พร้อมชั่วโมงสูงสุด/ต่ำสุด ระยะแกว่ง และ p-value |
| Q2 ฝน | [rain_camera_effect.csv](data/processed/traffic_analysis/rain_camera_effect.csv) | หนึ่งแถวต่อกล้อง พร้อมค่าเฉลี่ยฝน–แห้ง ผลต่าง ช่วง leave-one-day-out และ p-value จากการสลับป้าย (`p_camera`, `p_family`) |
| Q3 รัชดาฯ | [ratchada_lag_peaks.csv](data/processed/traffic_analysis/ratchada_lag_peaks.csv) | หนึ่งแถวต่อคู่กล้อง พร้อมค่าสหสัมพันธ์สูงสุดและที่ lag ศูนย์ |
| Q4 รูปแบบรายวัน | [cluster_profiles.csv](data/processed/traffic_analysis/cluster_profiles.csv) · [cluster_members.csv](data/processed/traffic_analysis/cluster_members.csv) | โปรไฟล์รายชั่วโมงของแต่ละกลุ่ม และคีย์ `camera_id` สำหรับเชื่อมกล้องกับกลุ่ม |
| ข้อมูลเสริม Traffy | [traffy_cluster_summary.csv](data/processed/traffic_analysis/traffy_cluster_summary.csv) · [traffy_tests.csv](data/processed/traffic_analysis/traffy_tests.csv) | เรื่องร้องเรียนหมวดจราจรในรัศมี 500 ม. แยกตามกลุ่มรูปแบบรายวัน · ผลทดสอบระหว่างกลุ่มและ Spearman กับจำนวนรถ |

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

## BI Dashboard

[dashboard/](dashboard/) เป็นเว็บ Next.js ที่อ่านตาราง gold และผลวิเคราะห์ใน repo โดยตรง
มี 5 หน้า: ภาพรวมสัปดาห์, แผนที่ 99 กล้อง, รายละเอียดรายกล้อง, 4 ข้อค้นพบ และที่มาข้อมูล
รองรับภาษาไทย/อังกฤษ

```powershell
cd dashboard
npm install
npm run data
npm run dev
```

เปิด <http://localhost:3000> · รายละเอียดเพิ่มเติมที่ [dashboard/README.md](dashboard/README.md)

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

- **ความหมายของค่านับ** แต่ละภาพคือภาพถ่าย ณ เวลาหนึ่ง รถคันเดิมอาจอยู่ในหลายภาพ การวิเคราะห์ควรใช้จำนวนรถที่มองเห็นต่อภาพหรือค่าเฉลี่ยตามช่วงเวลา ผลชุดนี้ครอบคลุมวันที่ 25–31 ส.ค. 2026 และชั่วโมงที่มีภาพบันทึกเท่านั้น
- **เปรียบเทียบระหว่างกล้อง** มุมมอง ความยาวถนน และขนาด ROI ต่างกัน ใช้เทียบแนวโน้มตามเวลาภายในกล้องได้โดยตรงกว่า ควรตรวจ ROI และจำนวนภาพที่ใช้คำนวณก่อนเทียบค่าข้ามกล้อง การเปลี่ยนมุมหรือการซูมอาจทำให้ ROI คลาดเคลื่อนแม้สัดส่วนภาพเท่าเดิม
- **ความแม่นยำของโมเดล** บน [ชุด test ที่มีป้ายกำกับ 98 ภาพ](data/evaluation/finetune_yolo26s_cctv_v1/comparison.csv) โมเดล fine-tuned มี Count MAE ใน ROI **2.51 คัน/ภาพ** และ bias **−1.69 คัน/ภาพ** สำหรับมอเตอร์ไซค์ precision อยู่ที่ **76.3%** และ recall **48.3%** ที่ IoU ≥ 0.50 ค่านี้อ้างอิงชุดทดสอบ จึงอาจต่างกันตามกล้อง สภาพแสง ความละเอียดของภาพ และการบังกันของรถ
- **ข้อมูลหายและคิวตรวจ** เก็บ `roi_mismatch` เป็น missing และรายงานสัดส่วนภาพที่มีค่านับเมื่อสรุปตามเวลา ภาพในคิวตรวจเป็นภาพที่ควรตรวจเพิ่มเติมตามกติกาของ pipeline รวมถึงตัวอย่างสุ่มตรวจ

## ตรวจสอบและโครงสร้าง repo

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

ตรวจล่าสุด (6 ธ.ค. 2026) ผ่าน **79 tests** ข้าม 1–2 (test ที่ต้องใช้ torch และ test ที่ต้องมี `images.parquet` จาก `make data`) ครอบคลุม external data, ETL, quality freeze, coverage policy, ROI editor, pipeline, annotation และ evaluation
GUI tests จะเปิดหน้าต่างชั่วครู่เพื่อทดสอบการวาดและแก้ไข

```text
configs/        ตัวอย่าง quality thresholds
data/
  raw/          ข้อมูลต้นทาง, image index และ API cache
  external/     ตารางข้อมูลภายนอกพร้อมใช้
  annotations/  ROI และ ground-truth labels
  evaluation/   Snapshot ผลประเมินที่เก็บใน Git
  processed/    ผลนับรถรายภาพและรายกล้องรายชั่วโมงสำหรับวิเคราะห์
  interim/      ผลรันและ checkpoint ในเครื่อง (ไม่เก็บใน Git)
docs/           คู่มือแต่ละส่วน
scripts/        คำสั่ง index, fetch, process, annotate และ evaluate
src/bkkcctv/
  external/     Pipeline ข้อมูลภายนอก
  vision/       Quality, ROI, inference และ evaluation
tests/
```
