# ข้อมูลภายนอก (Web scraping / APIs)

[← กลับ README หลัก](../README.md)

งานส่วนนี้ตรงกับ **Required Task: Additional Data Collection** ในโจทย์ (ต้องมีอย่างน้อย 3 แหล่ง) ดึงจาก API สาธารณะ 5 แหล่ง แล้วรวมเป็นตารางที่ join กับภาพได้ทันที

## สรุป

| แหล่ง | Endpoint | ได้อะไร | ความละเอียด |
|---|---|---|---|
| Open-Meteo | `historical-forecast-api.open-meteo.com/v1/forecast` | ฝน อุณหภูมิ ความชื้น เมฆ ลม | รายชั่วโมง × กล้อง |
| Open-Meteo Air Quality | `air-quality-api.open-meteo.com/v1/air-quality` | PM2.5 PM10 CO NO₂ US AQI | รายชั่วโมง × กล้อง |
| OpenStreetMap Overpass | `overpass-api.de/api/interpreter` | ถนนที่กล้องจับ, เลน, ทางแยก, สถานที่รอบกล้อง | รายกล้อง |
| Sunrise-Sunset | `api.sunrise-sunset.org/json` | เวลาพระอาทิตย์ขึ้น/ตก/ช่วงใกล้ค่ำ | รายวัน |
| Traffy Fondue (กทม.) | `publicapi.traffy.in.th/share/teamchadchart/search` | เรื่องร้องเรียนของประชาชน | รายเรื่อง → รายกล้อง × ชั่วโมง |

ช่วงข้อมูล = ช่วงที่ภาพถูกถ่าย: **25–31 ส.ค. 2026 เวลา 06:00–21:00** (อ่านจากชื่อไฟล์ใน `cctv_images.zip`, ประมาณ 1 ภาพ / 10 นาที / กล้อง)

## วิธีรัน

```bash
pip install -r requirements.txt
python scripts/index_images.py --images ~/Downloads/cctv_images   # ทำครั้งเดียว -> data/raw/image_index.csv.gz
python scripts/fetch_external.py                                   # ดึงจาก API จริง (ใช้ cache ถ้ามี)
python scripts/fetch_external.py --offline                         # ไม่ใช้เน็ต สร้างตารางจาก data/raw/external
python -m pytest -q                                                # 20 tests ไม่ใช้เน็ต
```

ตัวเลือกอื่น: `--start 2026-08-25 --end 2026-08-31`, `--cameras`, `--out`, `--raw`

## ไฟล์ผลลัพธ์ (`data/external/`)

| ไฟล์ | key | แถว | ใช้ทำอะไร |
|---|---|---|---|
| `image_external.csv.gz` | `image_path` | 61,319 | **ไฟล์ที่ควรใช้** — 1 ภาพต่อแถว พร้อมข้อมูลภายนอกทั้งหมด |
| `camera_hour_external.csv` | `camera_id`, `time` | 16,800 | รายกล้อง × รายชั่วโมง (100 × 168 ชม.) |
| `osm_camera_features.csv` | `camera_id` | 100 | ลักษณะถนน/พื้นที่รอบกล้อง (ค่าคงที่) |
| `traffy_reports.csv` | `ticket_id` | 1,127 | เรื่องร้องเรียนในรัศมี 500 ม. พร้อมกล้องที่ใกล้สุด |
| `weather_hourly.csv`, `air_quality_hourly.csv` | `camera_id`, `time` | 16,800 | ข้อมูลดิบแยกแหล่ง |
| `sun_daily.csv` | `date` | 7 | เวลาพระอาทิตย์ |
| `cameras.csv` | `camera_id` | 100 | ข้อมูลกล้องที่ทำความสะอาดแล้ว |

`time` = เวลาไทย (ไม่มี timezone) ปัดลงเป็นชั่วโมง

```python
import pandas as pd
df = pd.read_csv("data/external/image_external.csv.gz", parse_dates=["captured_at", "time"])
df = df[~df["is_blank"]]                       # ตัดภาพขาวล้วน
path = "~/Downloads/cctv_images/" + df["image_path"]
```

## คอลัมน์

**เวลา / ภาพ**
| คอลัมน์ | ความหมาย |
|---|---|
| `image_path` | path ภาพภายใต้โฟลเดอร์ `cctv_images/` |
| `captured_at` | เวลาที่ถ่าย (จากชื่อไฟล์) |
| `bytes`, `is_blank` | ขนาดไฟล์; `is_blank` = ไฟล์เล็กกว่า 2 KB คือภาพขาวล้วน |
| `date`, `hour`, `dow`, `is_weekend` | วัน ชั่วโมง วันในสัปดาห์ (0 = จันทร์) |
| `light_phase` | `day` / `twilight` / `night` เทียบกับพระอาทิตย์ขึ้น-ตก |
| `n_images`, `n_blank` | (เฉพาะตารางรายชั่วโมง) จำนวนภาพ / ภาพว่างในชั่วโมงนั้น |

**อากาศ (Open-Meteo)**
| คอลัมน์ | ความหมาย |
|---|---|
| `precipitation`, `rain` | ปริมาณฝน มม./ชม. |
| `is_rain`, `is_heavy_rain` | ฝน ≥ 0.5 และ ≥ 5 มม./ชม. |
| `precip_prev3h` | ฝนรวม 3 ชม. ก่อนหน้า (ถนนยังเปียก / รถยังติดหลังฝน) |
| `temperature_2m`, `apparent_temperature`, `dew_point_2m` | °C |
| `relative_humidity_2m`, `cloud_cover` | % |
| `weather_code`, `wind_speed_10m` | รหัสสภาพอากาศ WMO, ลม km/h |

**คุณภาพอากาศ (Open-Meteo Air Quality)**: `pm2_5`, `pm10`, `carbon_monoxide`, `nitrogen_dioxide` (µg/m³), `us_aqi`

**ถนนและพื้นที่ (OSM)**
| คอลัมน์ | ความหมาย |
|---|---|
| `road_name`, `road_name_en`, `road_class` | ถนนที่ใกล้กล้องที่สุด (เลือกถนนหลักก่อนทางเชื่อม) และประเภท motorway / trunk / primary / … |
| `road_lanes`, `road_oneway`, `road_maxspeed`, `road_is_bridge` | จาก tag ของถนนนั้น (ว่างได้ถ้า OSM ไม่มี) |
| `n_named_roads_60m`, `is_intersection` | จำนวนถนนชื่อต่างกันใน 60 ม.; ≥ 2 = ทางแยก |
| `n_amenity_300m`, `n_shop_300m`, `n_bus_stop_300m`, `n_school_300m`, `n_hospital_300m` | จำนวนสถานที่ในรัศมี 300 ม. |
| `n_rail_station_300m`, `nearest_station`, `nearest_station_m` | สถานีรถไฟฟ้า/รถไฟ |

**เรื่องร้องเรียน (Traffy Fondue)**
| คอลัมน์ | ความหมาย |
|---|---|
| `traffy_{all,traffic,flood,road}_500m_3h` | จำนวนเรื่องในรัศมี 500 ม. ช่วง 3 ชม. ล่าสุด (รวมชั่วโมงปัจจุบัน) |
| `traffy_week_{all,traffic,flood,road,sidewalk}_500m` | รวมทั้งสัปดาห์ต่อกล้อง — บอกว่าจุดนั้นมีปัญหาประจำหรือไม่ |

หมวดของ Traffy: API ช่วงนี้ไม่มีหมวดให้ (`type` ว่างทั้งหมด) จึงจัดจากคำในข้อความแจ้งตามลำดับ
`flood` (น้ำท่วม/ท่อระบาย) → `traffic` (จราจร/รถติด/จอดขวาง) → `road` (ถนนเป็นหลุม/ชำรุด) → `sidewalk` (ทางเท้า/หาบเร่) → `light` (ไฟดับ) → `other`
ดู regex ใน `src/bkkcctv/external/traffy.py`

## วิธีทำงาน

```
cctv_info.csv ──► cameras.py (ทำความสะอาดชื่อ, เช็กพิกัด)
                     │
   ┌─────────────┬───┴─────────┬──────────────┬──────────────┐
openmeteo.py   openmeteo.py   osm.py        sun.py        traffy.py
(weather)      (air)          (1 query bbox) (ต่อวัน)      (ทุกหน้า → กรอง 500 ม.)
   └─────────────┴───────┬─────┴──────────────┴──────────────┘
                     pipeline.py ── camera_hour_external.csv
                         │
cctv_images/ ─► images.py (ชื่อไฟล์ → camera_id, captured_at, is_blank)
                         └──────── image_external.csv.gz
```

- **http.py** — ทุก request ผ่าน `CachedClient`: retry + backoff เมื่อเจอ 429/5xx, หน่วง 1 วิระหว่าง request, เก็บคำตอบดิบไว้ที่ `data/raw/external/<แหล่ง>/<sha1>.json` → รันซ้ำได้ผลเหมือนเดิมและรันแบบ `--offline` ได้
- **Open-Meteo** — ส่งพิกัดทีละ 50 กล้องต่อ request (API รับหลายพิกัดพร้อมกัน)
- **Overpass** — ยิง query เดียวครอบพื้นที่ทุกกล้อง แล้วคำนวณระยะกล้อง→เส้นถนนเอง (ยิงรายกล้อง 100 ครั้งโดน rate limit)
- **Sunrise-Sunset** — กล้องห่างกันไม่เกิน ~25 กม. เวลาพระอาทิตย์ต่างกันไม่ถึงนาที จึงใช้จุดกึ่งกลางจุดเดียวต่อวัน
- **Traffy** — API กรองวันตามเวลา UTC จึงขอเผื่อ 1 วันแล้วตัดตามเวลาไทย; เรื่องหนึ่งนับให้ทุกกล้องที่อยู่ในรัศมี 500 ม.

## ข้อจำกัด

- ฝนและ PM2.5 เป็นค่าจากโมเดล (grid ~9 ช่องครอบ 100 กล้อง) ไม่ใช่สถานีวัด — Air4Thai ของกรมควบคุมมลพิษเรียกจากภายนอกไม่ได้
- ไฟล์ดิบของ Overpass และ Traffy ใน repo เป็น **subset** (เฉพาะข้อมูลใกล้กล้อง ตัดฟิลด์ที่ไม่ใช้) เพื่อให้ repo เล็ก — รายละเอียดอยู่ในฟิลด์ `note` ของไฟล์
- Traffy: API บอก total 8,613 เรื่อง แต่ดึงได้จริง 8,510 เรื่อง (บางเรื่องถูกซ่อน); การจัดหมวดด้วยคำเป็นแบบประมาณ มีเรื่อง `other` ราวครึ่งหนึ่ง
- ภาพขาวล้วน 504 ภาพ (`is_blank`) ไม่มีข้อมูลจากกล้อง ควรตัดออก

## โครงสร้างโค้ด

```
src/bkkcctv/external/
  http.py        CachedClient, build_url, cache_key
  cameras.py     load_cameras, haversine_m
  openmeteo.py   อากาศ + คุณภาพอากาศ
  osm.py         ถนน / POI / สถานี
  sun.py         light_phase
  traffy.py      เรื่องร้องเรียน + จัดหมวด + นับรายชั่วโมง
  images.py      index ภาพ, is_blank, link กับข้อมูลภายนอก
  pipeline.py    รวมทุกอย่าง -> data/external/
scripts/fetch_external.py, scripts/index_images.py
tests/test_external.py
```
