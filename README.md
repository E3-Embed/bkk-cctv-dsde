# Bangkok CCTV Image Analysis — DSDE 2110403

## ข้อมูลภายนอก (Web scraping)

ดึงจาก API 5 แหล่ง แล้วรวมเป็นตารางรายกล้อง × รายชั่วโมง และรายภาพ

| แหล่ง | ข้อมูล |
|---|---|
| Open-Meteo | ฝน อุณหภูมิ ความชื้น (รายชั่วโมง) |
| Open-Meteo Air Quality | PM2.5, PM10 (รายชั่วโมง) |
| OpenStreetMap Overpass | ประเภทถนน, เลน, สถานีรถไฟฟ้า/ป้ายรถเมล์ใกล้กล้อง |
| Sunrise-Sunset | กลางวัน / ใกล้ค่ำ / กลางคืน |
| Traffy Fondue (กทม.) | เรื่องร้องเรียนในรัศมี 500 ม. (จราจร น้ำท่วม ถนน ทางเท้า ไฟ) |

```bash
pip install -r requirements.txt
python scripts/index_images.py --images ~/Downloads/cctv_images   # (ทำครั้งเดียว) สร้าง data/raw/image_index.csv.gz
python scripts/fetch_external.py                                   # ดึงใหม่ (ช่วงวันที่ถ่ายภาพ 25–31 ส.ค. 2026)
python scripts/fetch_external.py --offline                         # สร้างใหม่จากไฟล์ดิบที่เก็บไว้
python -m pytest -q
```

ไฟล์หลัก
- `data/external/image_external.csv.gz` — 1 แถวต่อ 1 ภาพ (61,319) พร้อมข้อมูลภายนอกทั้งหมด ใช้ `image_path` โยงกับไฟล์ภาพ
- `data/external/camera_hour_external.csv` — รายกล้องรายชั่วโมง (key = `camera_id`, `time` เวลาไทยปัดเป็นชั่วโมง)

หมายเหตุ
- ภาพถ่ายช่วง 25–31 ส.ค. 2026 เวลา 06:00–21:00 (ดูจากชื่อไฟล์ใน cctv_images.zip)
- ฝนและ PM2.5 เป็นค่าจากโมเดล ไม่ใช่สถานีวัด (Air4Thai เรียกจากภายนอกไม่ได้)
- `is_rain` ใช้เกณฑ์ ≥ 0.5 มม./ชม.
- `is_blank` = ภาพขาวล้วน (504 ภาพ) ควรกรองออกก่อนวิเคราะห์
- หมวดของ Traffy จัดจากคำในข้อความแจ้ง (API ไม่มีหมวดให้ในช่วงนี้)
