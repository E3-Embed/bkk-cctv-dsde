# Data Engineering — cleansing, preparation และ workflow

ส่วนที่ 1 ของโปรเจกต์: เปลี่ยนภาพดิบ 61,319 ภาพ + ข้อมูลภายนอก ให้เป็นตารางที่นิยามชัดเจน
ตรวจสอบซ้ำได้ และส่งต่อให้ส่วน Data Science กับ BI ได้ทันที

**เอกสารที่เกี่ยวข้อง**: [`external_data.md`](external_data.md) (การดึงข้อมูล 5 แหล่ง) ·
[`../reports/cleaning_audit.md`](../reports/cleaning_audit.md) (ผลตรวจงานทำความสะอาดทีละคอลัมน์) ·
[`../reports/image_check_benchmark.md`](../reports/image_check_benchmark.md) (ทดสอบตัวตรวจจับภาพเสีย)

---

## 1. ผลลัพธ์ที่ส่งต่อ

| ไฟล์ | แถว | คีย์ | ใช้ทำอะไร | commit? |
|---|---|---|---|---|
| `data/processed/images.parquet` | 61,319 | `image_path` | งานระดับภาพ + ผลนับรถรายภาพ (96 คอลัมน์) | ไม่ (สร้างใหม่ได้) |
| `data/processed/camera_hour.parquet` | **11,200** | `camera_id` + `time` | โมเดล DS และ dashboard BI — ข้อมูลภายนอก + ความครบ + ค่านับรถ (72 คอลัมน์) | ไม่ (สร้างใหม่ได้) |
| `data/processed/camera_hour_coverage.csv` | 11,200 | `camera_id` + `time` | ตารางความครบของข้อมูล (เปิด Excel ได้) | ใช่ |
| `data/processed/cameras.parquet` | 100 | `camera_id` | join ระดับกล้อง / แผนที่ | ไม่ |
| `data/processed/image_quality.csv.gz` | 61,319 | `image_path` | **ป้ายคุณภาพภาพที่ตรึงไว้** (0.9 MB) | **ใช่** |

`camera_hour` คือสัญญาหลัก: 1 แถว = 1 กล้อง × 1 ชั่วโมงที่กล้องทำงาน มีทั้งข้อมูลภายนอก
ตัวชี้วัดความครบของข้อมูล และค่านับรถจาก CV อยู่ในแถวเดียวกัน

## 2. วิธีรัน (workflow)

### คำสั่งเดียวตั้งแต่ข้อมูลภายนอกถึง dashboard: `make pipeline`

```bash
pip install -r requirements-pipeline.txt   # requirements.txt + nbclient + ipykernel
python scripts/run_pipeline.py     # หรือ: make pipeline
```

`run_pipeline.py` รัน 7 ขั้นตามลำดับ บันทึก log ที่ `data/interim/pipeline/<run>.log` และหยุดทันทีที่ขั้นใดล้ม
ไม่ยิง API ใหม่ (ข้อมูลภายนอกสร้างจาก cache ใน `data/raw/external/`) และไม่ต้องมีภาพต้นฉบับ

```mermaid
flowchart LR
    subgraph S1["1 external (offline)"]
        RAW["data/raw/external/<br/>cache JSON 5 แหล่ง"] --> EXT["data/external/<br/>camera_hour_external.csv<br/>image_external.csv.gz"]
    end
    subgraph S2["2–3 gold + figures"]
        Q["image_quality.csv.gz<br/>ป้ายคุณภาพที่ตรึงไว้"] --> GOLD
        CV["yolo26s_finetuned_gpu/<br/>ผลนับรถ"] --> GOLD
        EXT --> GOLD["images / camera_hour / cameras<br/>.parquet"]
        GOLD --> FIG["docs/figures/*.png"]
    end
    subgraph S3["4 data science"]
        GOLD --> NB["traffic_data_science.ipynb<br/>(nbclient)"] --> TA["data/processed/<br/>traffic_analysis/*.csv"]
    end
    subgraph S4["5 dashboard"]
        CV --> DD["npm run data<br/>build-data.mjs"]
        EXT --> DD
        TA --> DD
        DD --> JSON["dashboard/src/data/*.json"]
    end
    JSON --> T["6 pytest"] --> D["7 drift check<br/>เทียบเนื้อหากับ commit"]
```

| ขั้น | ทำอะไร | ผลลัพธ์ |
|---|---|---|
| 1 external | `fetch_external.py --offline` | `data/external/*.csv`, `image_external.csv.gz` |
| 2 tables | `build_dataset.py` | ตาราง gold 3 ตาราง + `camera_hour_coverage.csv` |
| 3 figures | `plot_data_quality.py` | `docs/figures/*.png` |
| 4 notebook | รันโน้ตบุ๊ก Data Science ด้วย nbclient | ผลทุกไฟล์ใน `data/interim/traffic_analysis/<run>/` และคัดลอก CSV ที่ตัวเลขเปลี่ยนไป `data/processed/traffic_analysis/` |
| 5 dashboard | `npm run data` ใน `dashboard/` (ข้ามถ้าไม่มี Node.js หรือไม่มีโฟลเดอร์ dashboard) | `dashboard/src/data/*.json` |
| 6 tests | `pytest -q` | — |
| 7 drift | เทียบไฟล์ที่ track ไว้กับ commit ตามเนื้อหา | ล้มถ้าตัวเลขเปลี่ยน (ยอมรับด้วย `--allow-changes`) |

ขั้น drift ทำให้ `git status` สะอาดหลังรัน: ไฟล์ที่ตัวเลขเท่าเดิมแต่ไบต์ต่าง เช่น parquet ที่ฝังเวอร์ชัน pandas
หรือ CSV ที่ต่างกันแค่หลักสุดท้ายของ float จากต่างเครื่อง (rtol 1e-9) จะถูกคืนเป็นไฟล์ที่ commit ไว้
ส่วนกราฟจากโน้ตบุ๊กคัดลอกไป `docs/figures/traffic_*.png` เฉพาะเมื่อใช้ `--publish-figures`
ข้ามบางขั้นได้ด้วย `--skip dashboard tests`

### เฉพาะตาราง gold: `make data`

```bash
pip install -r requirements.txt
python scripts/build_all.py        # หรือ: make data
python -m pytest -q
```

`build_all.py` ใช้ป้ายคุณภาพที่ commit ไว้ รัน 2 ขั้นตามลำดับ และหยุดทันทีถ้าขั้นใดพัง:

```
image_quality.csv.gz ─┐
data/external/*.csv ──┴─► [1] build_dataset.py
                              ├─► images.parquet
                              ├─► camera_hour.parquet
                              ├─► camera_hour_coverage.csv
                              └─► cameras.parquet
                                     │
                                    [2] plot_data_quality.py
                                     └─► docs/figures/*.png
```

- **ไม่มี network** — อ่านจาก `data/external/` ซึ่งผลิตโดย `scripts/fetch_external.py` (แคช raw JSON ใน `data/raw/external/`)
- **ไม่ต้องมีภาพ** — ไฟล์ `.jpg` อยู่บน Drive และไม่ถูกอ่านในขั้นนี้ทั้งหมด (ยกเว้นถ้ารัน `image_checks.py` เอง)
- **idempotent** — รันซ้ำได้ผลเท่าเดิม เขียนทับทุกครั้ง
- `build_dataset.py` ต้องการ `image_quality.csv.gz` ก่อน ถ้าไม่มีจะบอกให้รัน `build_quality.py` (ไม่แอบข้าม)

ขั้น build ตรวจคีย์ จำนวนแถว และ `is_blank` ของป้ายที่ตรึงไว้กับข้อมูลต้นทางก่อนเขียนตาราง
ถ้าต้องการสร้างป้ายใหม่จาก FiftyOne export ที่เก็บไว้ในเครื่อง ให้รัน
`python scripts/build_all.py --rebuild-quality` (ต้องมี `data/interim/clean_metadata.csv`)
หรือ `python scripts/build_quality.py --source <path>` สำหรับไฟล์ export ที่อยู่ตำแหน่งอื่น

## 3. Data dictionary — `images.parquet` (79 คอลัมน์)

| # | column | dtype | nulls | หน่วย/ความหมาย |
|---|---|---|---|---|
| 1 | `camera_id` | int16 | 0% | BMA camera id (จาก `cctv_info.csv`) |
| 2 | `image_path` | str | 0% | `<camera_id>/<camera_id>_<ชื่อจุด>_…_<YYYYMMDD>_<HHMMSS>.jpg` — primary key |
| 3 | `captured_at` | datetime64 | 0% | เวลาท้องถิ่น กรุงเทพฯ (naive, ไม่มี timezone) |
| 4 | `time` | datetime64 | 0% | `captured_at` ปัดลงเป็นชั่วโมง — คีย์ที่ใช้ join กับ `camera_hour` |
| 5 | `date` | datetime64 | 0% | `time` ตัดเหลือวันที่ |
| 6 | `hour` | int8 | 0% | ชั่วโมงของวัน 6–21 |
| 7 | `dow` | int8 | 0% | วันในสัปดาห์ 0 = จันทร์ |
| 8 | `is_weekend` | bool | 0% | เสาร์–อาทิตย์ |
| 9 | `light_phase` | category | 0% | day / twilight / night จาก sunrise–sunset (คำนวณใหม่ ไม่ใช้ค่าที่ตรวจด้วยตา) |
| 10 | `bytes` | int32 | 0% | ขนาดไฟล์ JPEG (ไบต์) |
| 11 | `is_blank` | bool | 0% | ภาพขาวล้วนจากต้นทาง: `bytes < 2000` |
| 12 | `is_corrupted` | bool | 0% | ป้ายที่ตรวจด้วยตา: ใช้วิเคราะห์ไม่ได้ — **661 ภาพ** |
| 13 | `is_garbled` | bool | 0% | `is_corrupted & ~is_blank` — ภาพเสียแต่ขนาดไฟล์ปกติ (**157**) |
| 14 | `is_usable` | bool | 0% | `~is_corrupted` — ตัวกรองที่แนะนำสำหรับการวิเคราะห์ |
| 15 | `is_odd_size` | bool | 0% | FiftyOne: ขนาดไฟล์ผิดปกติ (ซ้ำกับตระกูล exact duplicate) |
| 16 | `is_low_information` | bool | 0% | FiftyOne: ข้อมูลในภาพน้อย — **ตรงกับ 504 ภาพขาวล้วนพอดี** |
| 17 | `is_light` | bool | 0% | FiftyOne: แสงผิดปกติ — **ตรงกับ 504 ภาพขาวล้วนพอดี** |
| 18 | `is_blurry` | bool | 0% | FiftyOne: เบลอ (77 ภาพ — ไวเกินไปสำหรับภาพกลางคืน) |
| 19 | `is_exact_duplicate` | bool | 0% | FiftyOne: ไบต์ซ้ำกับภาพอื่น |
| 20 | `is_near_duplicate` | bool | 0% | FiftyOne: ภาพคล้ายกันมาก — **คาดไว้แล้วสำหรับฉากนิ่ง ห้ามตัดทิ้ง** |
| 21 | `precipitation` | float64 | 0% | ปริมาณน้ำฝนรวม มม./ชม. — **ตัวที่ใช้วิเคราะห์** |
| 22 | `is_rain` | bool | 0% | `precipitation >= 0.5` มม./ชม. |
| 23 | `is_heavy_rain` | bool | 0% | `precipitation >= 5` มม./ชม. |
| 24 | `precip_prev3h` | float64 | 0% | ฝนสะสม 3 ชั่วโมงก่อนหน้า (ถนนเปียก/รถติดค้าง) |
| 25 | `rain` | float64 | 0% | ฝนจากระบบขนาดใหญ่เท่านั้น (ไม่รวมฝนซู่) — **ไม่ใช้วิเคราะห์** |
| 26 | `temperature_2m` | float64 | 0% | อุณหภูมิที่ 2 ม. (°C) |
| 27 | `apparent_temperature` | float64 | 0% | อุณหภูมิที่รู้สึกได้ (°C) |
| 28 | `dew_point_2m` | float64 | 0% | จุดน้ำค้าง (°C) |
| 29 | `relative_humidity_2m` | Int16 | 0% | ความชื้นสัมพัทธ์ (%) |
| 30 | `cloud_cover` | Int16 | 0% | เมฆปกคลุม (%) |
| 31 | `wind_speed_10m` | float64 | 0% | ความเร็วลมที่ 10 ม. (กม./ชม.) |
| 32 | `weather_code` | Int8 | 0% | รหัส WMO 4677 ดิบจาก Open-Meteo |
| 33 | `weather_label` | category | 0% | ป้ายภาษาอังกฤษ (เช่น `light_drizzle`) |
| 34 | `weather_label_th` | category | 0% | ป้ายภาษาไทย (เช่น ฝนละอองเบา) |
| 35 | `pm2_5` | float64 | 0% | ฝุ่น PM2.5 (µg/m³, CAMS) |
| 36 | `pm10` | float64 | 0% | ฝุ่น PM10 (µg/m³) |
| 37 | `carbon_monoxide` | Int32 | 0% | CO (µg/m³) |
| 38 | `nitrogen_dioxide` | float64 | 0% | NO₂ (µg/m³) |
| 39 | `us_aqi` | Int16 | 0% | ดัชนีคุณภาพอากาศแบบ US AQI |
| 40 | `name_en` | string | 5% | ชื่อจุดภาษาอังกฤษ |
| 41 | `name_th` | string | 0% | ชื่อจุดภาษาไทย |
| 42 | `lat` | float64 | 0% | ละติจูด |
| 43 | `lon` | float64 | 0% | ลองจิจูด |
| 44 | `road_name` | string | 0% | ชื่อถนนจาก OSM (ไทย) |
| 45 | `road_name_en` | string | 0% | ชื่อถนนจาก OSM (อังกฤษ) |
| 46 | `road_class` | category | 0% | ชั้นถนน OSM — ordered categorical |
| 47 | `road_lanes` | float64 | **25%** | จำนวนช่องจราจร (OSM ไม่ครบ) |
| 48 | `road_oneway` | bool | 0% | ถนนทางเดียว |
| 49 | `road_maxspeed` | float64 | **21%** | ความเร็วสูงสุดที่กำหนด (กม./ชม.) |
| 50 | `road_is_bridge` | bool | 0% | อยู่บนสะพาน/ทางยกระดับ |
| 51 | `n_named_roads_60m` | Int32 | 0% | จำนวนถนนที่มีชื่อภายใน 60 ม. |
| 52 | `is_intersection` | bool | 0% | ทางแยก (≥3 แขน) |
| 53 | `n_amenity_300m` | Int32 | 0% | สิ่งอำนวยความสะดวกใน 300 ม. |
| 54 | `n_shop_300m` | Int32 | 0% | ร้านค้าใน 300 ม. |
| 55 | `n_bus_stop_300m` | Int32 | 0% | ป้ายรถเมล์ใน 300 ม. |
| 56 | `n_school_300m` | Int32 | 0% | โรงเรียนใน 300 ม. |
| 57 | `n_hospital_300m` | Int32 | 0% | โรงพยาบาลใน 300 ม. |
| 58 | `n_rail_station_300m` | Int32 | 0% | สถานีรถไฟฟ้า/รถไฟใน 300 ม. |
| 59 | `nearest_station` | string | **79%** | สถานีที่ใกล้ที่สุด |
| 60 | `nearest_station_m` | float64 | **79%** | ระยะถึงสถานีที่ใกล้ที่สุด (เมตร) |
| 61–65 | `traffy_week_*_500m` | Int32 | 0% | เรื่องร้องเรียน Traffy Fondue ใน 500 ม. สัปดาห์นั้น (all / traffic / flood / road / sidewalk) |
| 66–69 | `traffy_*_500m_3h` | Int32 | 0% | เช่นเดียวกัน แต่เป็น 3 ชั่วโมงก่อนหน้า |
| 70 | `light_phase_override_eyeballed` | bool | 0% | ค่าที่ตรวจด้วยตาแก้ไว้ 155 แถว — **เก็บไว้อ้างอิง ไม่ได้ใช้** |
| 71–79 | `*_score` | float64 | 0% | คะแนน 0–1 จาก FiftyOne plugin (คู่กับ flag ด้านบน) |

### `cameras.parquet` (16 คอลัมน์ — metadata + เรขาคณิตของ ROI)

| column | ความหมาย |
|---|---|
| `camera_id`, `name_th`, `direction_th`, `name_en`, `direction_en`, `lat`, `lon`, `image_count` | จาก `cameras.csv` (ค่า `0` / `""` ที่เป็นตัวแทน "ไม่มีข้อมูล" ถูกเปลี่ยนเป็น NULL) |
| `roi_id`, `roi_n_vertices` | รหัส ROI และจำนวนจุดยอดของ polygon |
| **`roi_area_frac`** | พื้นที่ ROI คิดเป็นสัดส่วนของภาพ (0–1) — **ตัวที่ใช้ทำให้ค่านับเทียบข้ามกล้องได้** |
| `roi_pixel_area` | พื้นที่เดียวกันในหน่วยพิกเซลของภาพอ้างอิง |
| `ref_width`, `ref_height`, `roi_aspect_ratio` | ขนาดภาพที่วาด polygon ไว้ — ถ้าอัตราส่วนไม่ตรงกับภาพจริง ภาพทั้งกล้องจะถูกตัดสินเป็น `roi_mismatch` (นี่คือสาเหตุที่กล้อง `1815` ใช้ไม่ได้: อ้างอิง 348×261 ขณะที่กล้องอื่นใช้ 352×288) |
| `has_cv` | กล้องนี้มีผล CV หรือไม่ (99 จาก 100 กล้อง) |

**วิธีใช้ตัวปรับเทียบ**: `roi_area_frac` อยู่ระหว่าง **7.2%–87.5%** ของภาพ (มัธยฐาน 40.9%) — ต่างกัน
12 เท่า การเทียบค่าเฉลี่ยจำนวนรถดิบข้ามกล้องจึงผิดทันที ต้องหารด้วยพื้นที่ก่อน:

```python
ch.merge(cams[["camera_id", "roi_area_frac"]], on="camera_id").assign(
    veh_per_roi_area=lambda d: d.mean_n_vehicle / d.roi_area_frac)
```

### `camera_hour.parquet` (ชุดเดียวกับ `images` + คอลัมน์ความครบ + คอลัมน์ CV)

| column | ความหมาย |
|---|---|
| `camera_id`, `time`, `date`, `hour`, `dow`, `is_weekend` | คีย์และปฏิทินของชั่วโมงนั้น |
| `n_images` | จำนวนภาพทั้งหมดในช่วงชั่วโมง |
| `n_usable` | จำนวนภาพที่ใช้ได้ (`is_usable`) |
| `n_flagged` | `n_images - n_usable` |
| `n_blank` | จำนวนภาพขาวล้วน |
| `n_blurry` | จำนวนภาพที่ FiftyOne จัดว่าเบลอ |
| `first_captured_at`, `last_captured_at` | ภาพแรก/สุดท้ายในช่วงชั่วโมง |
| `status` | `ok` / `all_flagged` / `no_images` |
| `coverage_ok` | `status == 'ok'` — ใช้เป็นตัวกรองมาตรฐาน |

## 4. กฎที่ใช้ และหลักฐานของแต่ละกฎ

ทุกกฎมีตัวเลขกำกับ เพื่อให้ตรวจย้อนได้และเถียงได้ ไม่ใช่ "เพราะคิดว่าน่าจะดี"

| กฎ | เกณฑ์ | หลักฐานจากข้อมูล | จำนวน | ผลต่อการใช้งาน |
|---|---|---|---|---|
| ภาพขาวล้วน | `bytes < 2000` | ภาพขาวล้วนทุกภาพอยู่ที่ 1,402–1,404 ไบต์ · **ไม่มีภาพใดเลยในช่วง 2,000–3,000 ไบต์** · ภาพปกติที่เล็กที่สุด 7,103 ไบต์ (มัธยฐาน 24,073) → เกณฑ์อยู่ในช่องว่าง 5.7 KB | 504 (0.82%) | ตั้ง `is_blank` ไม่ลบแถว |
| ภาพเสีย (visual review) | ตรวจตาผ่าน FiftyOne | **คำนวณซ้ำไม่ได้**: กฎขนาดดีที่สุด (`bytes < 0.6 × ค่ากลางของกล้อง`) จับได้ 582/661 แต่ผิด 104 และพลาด 79 | 661 (1.08%) | `is_corrupted` เป็นป้าย ตรึงใน `image_quality.csv.gz` |
| ภาพเสียแต่ขนาดปกติ | `is_corrupted & ~is_blank` | ขนาด 0.20–1.48 เท่าของค่ากลางกล้อง (มัธยฐาน 0.62) ใหญ่สุด 42.6 KB = เปอร์เซ็นไทล์ที่ 94 ของทั้งตาราง → เป็นภาพเพี้ยน ไม่ใช่ภาพขาด | 157 (0.26%) | `is_garbled` — ตัวที่กล่อง/library ทั่วไปจับไม่ได้ |
| ใช้ได้/ใช้ไม่ได้ | `is_usable = ~is_corrupted` | ภาพขาวล้วนทั้ง 504 เป็นสับเซตของ 661 | 60,658 ใช้ได้ | **ไม่ลบแถว** กรองตอนวิเคราะห์ |
| ภาพซ้ำแบบเบลอ | FiftyOne near-duplicate | 4,331 แถว 80 กล้อง ห่างจากภาพที่ถูกธงก่อนหน้า 20 นาที (มัธยฐาน) · 38% ห่าง ≤ 11 นาที | 4,331 (7.1%) | **ไม่ใช่ข้อบกพร่อง** ฉากนิ่งย่อมคล้ายกัน ถ้าตัดทิ้งจะเอียงไปทาง "มีรถ" |
| เวลาของภาพ | `time = floor(captured_at, 1h)` | ตรวจทุกแถว: `time` ตรงกับ `captured_at` ที่ปัดลงเสมอ | 61,319 | คีย์ join ที่ใช้ร่วมกับ `camera_hour` |
| หน้าต่างทำงาน | 06:00–21:59 | ไม่มีภาพนอกหน้าต่างนี้เลย · ภาพแรกของวันอยู่ที่ 06:00 (603 กล้อง-วัน), 07:00 (69), 08:00 (28) · ภาพสุดท้าย 20:00 (346) หรือ 21:00 (354) | 16 ชั่วโมง/วัน | ตัวหารคือ 11,200 ไม่ใช่ 16,800 |
| รหัสอากาศ | `weather_code` → `weather_label` (+ ไทย) | พบ 11 รหัส: 1, 2, 3, 51, 53, 55, 80, 81, 82, 95, 96 · รหัสนอกตารางได้ `wmo_<code>` (เห็นได้ ไม่กลายเป็น NULL) | 11 | BI อ่านชื่อได้โดยไม่ต้องเปิดเอกสาร WMO |
| ชั้นถนน | ordered categorical: motorway > trunk > primary > secondary > tertiary | พบ 5 ชั้น (primary 33,708 · secondary 19,620 · motorway 3,694 · tertiary 3,069 · trunk 1,228) · ชั้นอื่นถูกต่อท้าย ไม่ถูกยุบเป็น NULL | 5 | เรียงกราฟได้ตามลำดับศักยภาพถนน |
| day/night | คำนวณจาก sunrise–sunset ที่กึ่งกลางชั่วโมง | day 52,588 · night 8,731 · twilight 0 (ไม่มีชั่วโมงใดตกใน twilight) | 2 | ใช้ค่าคำนวณ ไม่ใช้ค่าที่ตรวจตา (ดูข้อจำกัด ข้อ 7) |
| ค่า NULL | **ไม่เติมค่าใด ๆ** | `nearest_station` 79%, `road_lanes` 25%, `road_maxspeed` 21%, `name_en` 5% — เป็นช่องว่างของ OSM ไม่ใช่ข้อมูลหาย | 4 คอลัมน์ | DS เลือกวิธีเองต่อการวิเคราะห์ **ห้าม `fillna(0)` กับ `road_lanes`** |
| ข้อความ | trim + `""` → NULL | 5 คอลัมน์ข้อความ | — | กันการ join พลาดเพราะช่องว่าง |
| ชนิดข้อมูล | int16 / int32 / int8 / Int8 / Int16 / Int32 | ตรวจว่าไม่มีค่าตกขอบ (เช่น `camera_id` สูงสุด 1,815 < 32,767) | 79 คอลัมน์ | ไฟล์เล็กลง ชนิดข้อมูลตรงกับความหมาย |
| ฝน | `precipitation` เป็นตัวหลัก · `is_rain ≥ 0.5` (19% ของชั่วโมง) · `is_heavy_rain ≥ 5` | โมเดลพยากรณ์ drizzle บ่อยเกินไป: เกณฑ์ 0.1 มม. จะนับ 43% ของชั่วโมงเป็น "ฝนตก" · `rain` เป็นฝนระบบใหญ่ไม่รวมฝนซู่ (สหสัมพันธ์กับ `precipitation` เพียง 0.61) | 40,773 แถวมีฝน | ใช้ `precipitation` + flag เท่านั้น |

## 5. นโยบายความครบของข้อมูล (coverage & gap policy)

**ตัวเลขที่เคยเข้าใจผิด และแก้แล้ว**: เดิมรายงานว่า "5,872 จาก 16,800 camera-hour ว่าง = 35%"
— ตัวหารนั้นผิด เพราะกล้องไม่ได้ทำงาน 24 ชั่วโมง 8 ชั่วโมงต่อวัน (22:00–05:59) จึงว่างโดยธรรมชาติ
= 5,600 แถวที่ควรมีอยู่แต่แรก

| ตาราง | camera-hour | มีภาพอย่างน้อย 1 | ว่างหลังกรอง |
|---|---|---|---|
| grid 24 ชั่วโมง (ผิด) | 16,800 | 10,728 | 6,072 (36%) — 5,600 แถวว่างโดยโครงสร้าง |
| **grid 06:00–21:00 (ใช้จริง)** | **11,200** | **10,728 (95.8%)** | **546 (4.9%)** |
| … แยกตามสถานะ | `ok` 10,654 (95.1%) · `all_flagged` 74 · `no_images` 472 | | |

ต่อกล้อง: มีภาพ 104–110 ชั่วโมงจาก 112 (ต่ำสุด 104, มัธยฐาน 107) — ไม่มีกล้องใดต่ำกว่า 100

**ช่องว่างระหว่างภาพ**: 685 ช่องว่างที่มากกว่า 20 นาที — **600 ในนั้นคือช่องว่างข้ามคืน**
(มัธยฐาน 545 นาที = หน้าต่างที่กล้องปิด ไม่ใช่เหตุขัดข้อง) เหลือช่องว่างจริงในเวลากลางวัน **85**
ช่องว่าง และ 69 ในนั้นคือ 90 นาทีพอดี (ระบบหยุดพัก) ช่องว่างกลางวันที่แย่ที่สุด 95 นาที

**กฎที่ทุกคนต้องใช้เหมือนกัน**

1. ตัวหารคือ `camera_hour.parquet` (11,200 แถว) — **อย่า reindex เป็น 24 ชั่วโมง**
2. ชั่วโมงที่ว่าง **ยังคงมีแถว** พร้อม `status` — อย่าลบเงียบ ๆ เพราะกล้องที่ดับกลางวัน
   มักดับตอนรถน้อย ถ้าลบจะทำให้ค่าเฉลี่ยเอียงไปทางชั่วโมงที่รถติด
3. กรองด้วย `coverage_ok` (หรือ `n_usable >= 3` ถ้าต้องการค่าเฉลี่ยที่นิ่งกว่า) และ
   **รายงานจำนวนชั่วโมงกำกับทุกค่าเฉลี่ย**
4. ห้ามเติมค่าชั่วโมงที่ว่างด้วย 0 — 0 แปลว่า "ไม่มีรถ" ซึ่งไม่จริง มันแปลว่า "ไม่รู้"

## 6. ผล CV (YOLO) — ส่วนที่ DE ตัดสินใจ

ผลนับรถผลิตโดย `src/bkkcctv/vision/` และเก็บใน `data/processed/yolo26s_finetuned_gpu/`
**ถือเป็นข้อมูลต้นทางที่แก้ไม่ได้** (เหมือน `data/external/`) — `src/bkkcctv/etl/cv.py` อ่านอย่างเดียว
ไม่เคยเขียนทับ สิ่งที่ DE ตัดสินใจคือ "ภาพไหนคือการวัดที่ใช้ได้"

### สามสถานะที่ต้องแยก (`cv_scope`)

| `cv_scope` | จำนวน | ค่าในตาราง |
|---|---|---|
| `in_scope` | 60,204 | ตัวเลขจริง รวม `0` ที่แปลว่า "นับแล้วไม่พบรถ" |
| `rejected_roi_mismatch` | 500 | **missing** (`NaN`) ไม่ใช่ 0 — ตรงกับภาพขาวล้วน 500 จาก 504 ภาพ |
| `not_in_cv_scope` | 615 | **missing** — คือกล้อง `1815` ทั้งกล้อง (ถูกตัดออกจาก CV เพราะ ROI ไม่ตรง) 4 ภาพในนั้นเป็นภาพขาวล้วน |

`0` กับ `missing` ต่างกัน: 0 = วัดแล้วไม่พบรถ, missing = วัดไม่ได้ ถ้ารวมกันเป็น 0 ค่าเฉลี่ยจะต่ำเกินจริง

### กฎ: ภาพที่เสียไม่เข้านับค่าเฉลี่ย

โมเดลนับรถในภาพเพี้ยนทั้ง **157 ภาพ** (เพราะภาพเหล่านั้นผ่านการ decode และมีขนาดปกติ)
ในจำนวนนี้ **111 ภาพได้ค่ามากกว่า 0** ค่าเฉลี่ย 4.29 คัน/ภาพ เทียบกับภาพปกติ 8.76 คัน/ภาพ
— เป็นสัญญาณรบกวน ไม่ใช่การจราจร

| คอลัมน์ใน `camera_hour` | ความหมาย |
|---|---|
| `mean_n_car` … `mean_n_vehicle` | ค่าเฉลี่ยต่อภาพ **เฉพาะภาพที่วัดได้และไม่เสีย** ← ตัวที่ใช้วิเคราะห์ |
| `mean_n_vehicle_all` | ค่าเฉลี่ยแบบรวมภาพเสีย (เก็บไว้ให้ตรวจย้อน ไม่ใช่ค่าที่ควรใช้) |
| `n_counted` | จำนวนภาพที่นับได้และใช้ในการเฉลี่ย |
| `n_corrupt_excluded` | จำนวนภาพที่ CV นับไว้แต่ถูกกันออกเพราะเสีย |
| `n_cv_missing` | จำนวนภาพในชั่วโมงนั้นที่วัดไม่ได้ (roi_mismatch หรือไม่มีผล CV) |
| `n_needs_review` | จำนวนภาพที่ CV ติดธง `needs_review` (เบลอ/มืด/จ้า/คอนทราสต์ต่ำ) **และอยู่ในค่าเฉลี่ย** — ไม่รวมภาพเสียที่ถูกกันออก จึงไม่เกิน `n_counted` |
| `cv_ok` | `n_counted > 0` — False เมื่อไม่มีภาพให้นับ (ต่างจาก `coverage_ok` ที่เป็น True ได้ทั้งที่ไม่มีค่านับ เช่นกล้อง 1815) |
| `std_n_vehicle`, `median_n_vehicle` | การกระจายของค่านับในชั่วโมงนั้น (6 ภาพ = 12,12,12,12,12,12 ต่างจาก 1,3,18,4,2,12 มาก) |
| `mean_cv_brightness_mean`, `mean_cv_dark_ratio`, `mean_cv_bright_ratio`, `mean_cv_blur_score`, `mean_cv_contrast_std` | คุณภาพภาพเฉลี่ยของเฟรมที่ถูกนำมาเฉลี่ย — ใช้เป็นตัวแปรควบคุมได้โดยไม่ต้องโหลด `images.parquet` |

ชั่วโมงที่ไม่มีภาพให้นับเลย (`n_counted == 0`) มี **653 ชั่วโมง** และ `mean_n_*` เป็น `NaN` — ถูกต้องแล้ว
อย่าเติม 0

### ผลตรวจเทียบกับไฟล์ที่ CV เผยแพร่

`build_dataset.py` คำนวณค่าเฉลี่ยใหม่เองจากระดับภาพ แล้วเทียบกับ `camera_hour_cv.csv`:

| ผล | จำนวน |
|---|---|
| ชั่วโมงที่เทียบได้ | 10,547 |
| **เหมือนกันทุกหลัก** | **10,547 (100%)** — ยืนยันว่าการคำนวณใหม่ไม่เพี้ยน |
| ชั่วโมงที่มีแต่ภาพเสียถูกนับ → ไม่เผยแพร่ค่าเฉลี่ย | 5 |
| ชั่วโมงที่ค่าเปลี่ยนเพราะการกันภาพเสีย | 99 (มากสุด 11.67 คัน/ชั่วโมง) |

ตัวเลขชุดนี้แปลว่า: ไฟล์ของ CV กับตาราง gold **ไม่ขัดกัน** — ต่างกันเฉพาะจุดที่เราตั้งใจกรอง

### คอลัมน์ CV ใน `images.parquet` (17 คอลัมน์)

| column | ความหมาย |
|---|---|
| `cv_scope` | สถานะตามตารางด้านบน |
| `cv_processing_status`, `cv_quality_status`, `cv_review_status`, `cv_quality_flags` | สถานะจาก CV ตามจริง |
| `cv_n_car`, `cv_n_motorcycle`, `cv_n_bus`, `cv_n_truck`, `cv_n_vehicle` | จำนวนรถต่อภาพ (`final_n_*`) — `NaN` เมื่อวัดไม่ได้ |
| `cv_blur_score`, `cv_brightness_mean`, `cv_contrast_std`, `cv_dark_ratio`, `cv_bright_ratio` | ค่าที่ CV วัดใน ROI ใช้คัดกรอง/จัดลำดับคิวตรวจ |
| `cv_width`, `cv_height` | ขนาดภาพที่ CV อ่านได้จริง |

### ข้อจำกัดของผล CV ที่ต้องบอกต่อ

1. **`cv_quality_status = needs_review` ครอบคลุม 40,802 จาก 60,704 ภาพ (67%)** — เป็น *ประตูกัน*
   ใน pipeline ไม่ใช่ป้ายบอกว่าภาพเสีย อย่าใช้เป็นตัวกรองคุณภาพ ให้ใช้ `is_corrupted` ของเรา
   และถ้าจะจัดลำดับคิวตรวจ ใช้ `cv_quality_flags` + `cv_blur_score` / `cv_dark_ratio`
   → ใน `camera_hour` ดู `n_needs_review`: **6,756 จาก 10,654 ชั่วโมง (63%) มีภาพติดธงเกินครึ่ง**
   นั่นคือสภาพปกติของชุดข้อมูลนี้ ไม่ใช่ข้อยกเว้น — ให้แบ่งชั้น (stratify) หรือถ่วงน้ำหนัก ไม่ใช่กรองทิ้ง
2. **`review_status` ยังเป็น `not_reviewed` ทั้งหมด** — คอลัมน์ `final_*` จึงยังเป็นค่าทำนายของโมเดล
   (ตรงกับที่ `docs/computer_vision.md` ระบุ)
3. **ความแม่นของโมเดล** จากชุดทดสอบของ CV: Count MAE 2.51 คัน/ภาพ, bias −1.69 คัน/ภาพ
   → ความต่างระดับ 1–2 คันระหว่างสองชั่วโมงยังอยู่ในความคลาดเคลื่อน อย่าตีความเกิน
4. **ภาพ 1 ภาพ = เวลาเดียว** ไม่ใช่การนับรถไม่ซ้ำ ใช้เป็น "จำนวนรถที่มองเห็นต่อภาพ" เท่านั้น
5. **กล้อง `1815` ไม่มีผล CV** — ใช้ได้เฉพาะระดับภาพ ไม่มีค่านับรถ

## 7. สิ่งที่จงใจ *ไม่* ทำ

| ไม่ทำ | เพราะ |
|---|---|
| ลบแถวที่เสีย | 61,319 แถวคงเดิมทุกแถว การกรองเป็นเรื่องของการวิเคราะห์ ไม่ใช่ของ pipeline ทำให้ย้อนกลับได้และตรวจได้ |
| เติมค่า NULL จาก OSM | ช่องว่างคือ "OSM ไม่มีข้อมูล" การเติมคือการกุข้อมูล — และจะทำให้แบบจำลอง DS เข้าใจผิดว่าเป็นค่าจริง |
| ใช้ `is_corrupted` เป็นกฎอัตโนมัติ | ทดสอบแล้วทำไม่ได้: 157 ภาพเพี้ยนแยกไม่ออกด้วยสถิติราคาถูก (ดู [`image_check_benchmark.md`](../reports/image_check_benchmark.md)) |
| ฝึกโมเดลจับภาพเสีย | ป้ายมีเพียง 157 ภาพ และ "ภาพเสีย" เป็นคลาสเปิด (เสียแบบใหม่ ๆ จะโผล่มาอีก) โมเดลจะรายงานความแม่นสูงแต่พลาดของใหม่ — เหตุผลละเอียดอยู่ในรายงาน benchmark |
| คำนวณ brightness/blur เอง | FiftyOne ทำไว้แล้ว 9 คะแนน และเก็บครบในคอลัมน์ `*_score` |
| ลบภาพ near-duplicate | ฉากนิ่งทำให้นับซ้ำโดยธรรมชาติ การลบจะทำให้ข้อมูลเอียง (ดูตารางกฎ) |

## 8. ข้อจำกัดที่ต้องบอกต่อ

1. **`is_corrupted` คำนวณซ้ำไม่ได้** — ต้องตรวจภาพใหม่บน Drive ถ้าจะยืนยัน สิ่งที่ commit ไว้คือ
   ป้าย ไม่ใช่ตัวสร้างป้าย (`image_quality.csv.gz` 0.9 MB)
2. **day/night จากดวงอาทิตย์ผิดพลาดได้ช่วงโพล้เพล้** — การตรวจด้วยตาแก้ไว้ 155 แถว (130 แถว
   day→night ที่ 18:00–20:00, 25 แถว night→day ที่ 06:00) แต่เพราะเป็นการดูตาทีละภาพ
   จึง**ไม่นำมาใช้** (ทำซ้ำไม่ได้) แต่เก็บไว้เป็น `light_phase_override_eyeballed`
   → ถ้า DS ใช้ `light_phase` ควรรู้ว่าขอบช่วง 18:00–20:00 มีความไม่แน่นอนประมาณ 130 ภาพ (0.2%)
3. **7 วัน ไม่พอสำหรับฤดูกาล** — 25–31 ส.ค. 2026 เป็นสัปดาห์เดียว ช่วงฝนใกล้เคียงกัน
   ข้อสรุปเรื่องสภาพอากาศใช้ได้เฉพาะสัปดาห์นี้
4. **ข้อมูลภายนอกเป็นค่าประมาณระดับกริด ไม่ใช่ค่าที่กล้อง** — Open-Meteo/CAMS เป็นกริด
   หลายกิโลเมตร ฝนที่กล้องหนึ่งอาจไม่ตกจริง
5. **Traffy Fondue เป็นข้อมูลที่ประชาชนร้องเรียน** ไม่ใช่จำนวนเหตุจริง — ขึ้นกับว่ามีคนร้องหรือไม่
6. **`is_blurry` (77 ภาพ) ไวเกินไป** สำหรับภาพกลางคืน — ใช้ `blurry_score` เป็นตัวแปรต่อเนื่อง
   ดีกว่าตัดสินแบบ yes/no
7. **threshold ของตัวตรวจภาพ** (`image_checks.py`) ยังไม่ได้ calibrate กับภาพจริงในชุดนี้
   — ใช้เป็นตัวคัดกรองเบื้องต้นเท่านั้น

## 9. การตรวจสอบ (verification)

ทุกตัวเลขข้างบนถูก assert ไว้ใน `tests/test_etl.py` และ `tests/test_image_checks.py` (46 tests):

```
จำนวนแถวคงเดิม         61,319 → 61,319        ✓ assert
คีย์ซ้ำ                0                      ✓ assert
ภาพนอกหน้าต่างทำงาน    0                      ✓ assert
join ป้ายคุณภาพ        1:1 ไม่มีแถวหลุด        ✓ assert
grid ความครบ           100 × 7 × 16 = 11,200   ✓ assert
สถานะ                  ok 10,654 / all_flagged 74 / no_images 472 ✓ assert
cv_scope               in 60,204 / roi_mismatch 500 / no CV row 615 ✓ assert
ค่า CV                 ไม่มีตัวเลขในชั่วโมงที่ไม่มีภาพให้นับ (653 ชั่วโมง) ✓ assert
ความเท่าเทียมกับ CV    10,547/10,547 ชั่วโมงเหมือนกันทุกหลัก        ✓ build log
```

`clean.validate()` ตรวจก่อนเขียนไฟล์ทุกครั้ง: คีย์ซ้ำ, ค่าว่างในคีย์, ภาพนอกหน้าต่าง,
`time` ไม่ตรงกับ `captured_at` ที่ปัดลง, `date` ไม่ตรงกับ `time` → **หยุดทันที** ไม่เขียนไฟล์เพี้ยน

## 10. วิธีใช้ต่อ (DS / BI)

```python
import pandas as pd
ch = pd.read_parquet("data/processed/camera_hour.parquet")

# 1. ค่าเฉลี่ยที่ซื่อสัตย์: กรองเฉพาะชั่วโมงที่กล้องทำงาน และรายงานจำนวนด้วย
ok = ch[ch.coverage_ok]
ok.groupby("hour").agg(n_hours=("n_usable", "size"), mean_usable=("n_usable", "mean"))

# 2. ฝน vs ไม่ฝน โดยไม่ปนชั่วโมงที่กล้องดับ
ok.groupby("is_rain")["n_usable"].agg(["mean", "size"])

# 3. ภาพระดับภาพ (เช่น หา time-of-day ของ congestion)
img = pd.read_parquet("data/processed/images.parquet")
img[img.is_usable].groupby(["road_class", "hour"], observed=True).size().unstack()
```

**ข้อควรระวังเดียวที่สำคัญที่สุด**: `N` ไม่เท่ากันทุกกลุ่ม เพราะกล้องดับไม่เท่ากัน
ถ้าจะเทียบสัดส่วน ให้ใช้ `n_usable` เป็นตัวถ่วงน้ำหนัก หรือรายงาน `n_hours` กำกับเสมอ

**เรื่องคุณภาพภาพที่ต้องรายงานคู่กับค่าเฉลี่ยเสมอ**: `n_needs_review` คือจำนวนภาพในชั่วโมงนั้นที่ CV
ติดธงว่าคุณภาพไม่ดี (เบลอ/มืด/จ้า) แต่ยังนับรถ — 6,756 จาก 10,654 ชั่วโมงมีภาพติดธงเกินครึ่ง
ดังนั้น *อย่า* กรองชั่วโมงเหล่านี้ออก (จะเอียงไปทางกลางวันที่ภาพชัด) แต่ให้รายงานสัดส่วนกำกับ
หรือใช้ `n_needs_review / n_counted` เป็นตัวแปรร่วม/น้ำหนัก
