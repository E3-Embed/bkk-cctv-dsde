# Bangkok CCTV Image Analysis — DSDE 2110403

## ข้อมูลภายนอก (Web scraping)

ดึงจาก API 4 แหล่ง แล้วรวมเป็นตารางรายกล้อง × รายชั่วโมง

| แหล่ง | ข้อมูล |
|---|---|
| Open-Meteo | ฝน อุณหภูมิ ความชื้น (รายชั่วโมง) |
| Open-Meteo Air Quality | PM2.5, PM10 (รายชั่วโมง) |
| OpenStreetMap Overpass | ประเภทถนน, เลน, สถานีรถไฟฟ้า/ป้ายรถเมล์ใกล้กล้อง |
| Sunrise-Sunset | กลางวัน / ใกล้ค่ำ / กลางคืน |

```bash
pip install -r requirements.txt
python scripts/fetch_external.py               # ดึงใหม่ (ช่วงวันที่ถ่ายภาพ 25–31 ส.ค. 2026)
python scripts/fetch_external.py --offline                              # สร้างใหม่จากไฟล์ดิบที่เก็บไว้
python -m pytest -q
```

ไฟล์หลัก: `data/external/camera_hour_external.csv` (key = `camera_id`, `time` เวลาไทยปัดเป็นชั่วโมง)

```python
img["time"] = img["captured_at"].dt.floor("h")
img = img.merge(ext, on=["camera_id", "time"], how="left")
```

หมายเหตุ
- ภาพถ่ายช่วง 25–31 ส.ค. 2026 เวลา 06:00–21:00 (ดูจากชื่อไฟล์ใน cctv_images.zip)
- ฝนและ PM2.5 เป็นค่าจากโมเดล ไม่ใช่สถานีวัด (Air4Thai เรียกจากภายนอกไม่ได้)
- `is_rain` ใช้เกณฑ์ ≥ 0.5 มม./ชม.
