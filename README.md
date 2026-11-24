# Bangkok CCTV Image Analysis — DSDE 2110403 (2026/1)

แปลงภาพจากกล้อง CCTV ของ กทม. 100 จุด (ประมาณ 600 ภาพต่อกล้อง) ให้เป็นข้อมูลที่มีโครงสร้าง วิเคราะห์รูปแบบตามพื้นที่และเวลา แล้วแสดงผลบน dashboard

ส่งงาน: **อาทิตย์ 6 ธ.ค. 2026** (วิดีโอ 15 นาทีบน YouTube, slides PDF, source code)

## ส่วนประกอบของโปรเจกต์

| ส่วน | สถานะ | รายละเอียด |
|---|---|---|
| Required: Web scraping (≥ 3 แหล่ง) | เสร็จ (5 แหล่ง) | [docs/external_data.md](docs/external_data.md) |
| 1. Data Engineering (cleansing, preparation, workflow) | ⬜ | |
| 2. Data Science (วิเคราะห์ pattern / insight) | ⬜ | |
| 3. BI Dashboard | ⬜ | |
| 4. Insights | ⬜ | |

## ข้อมูล

- ภาพ: `cctv_images.zip` จาก Drive ของวิชา (61,319 ภาพ, 25–31 ส.ค. 2026 เวลา 06:00–21:00) — ไม่เก็บใน git
- ข้อมูลกล้อง: `data/raw/cctv_info.csv`
- ข้อมูลภายนอกที่รวมแล้ว: `data/external/image_external.csv.gz` (1 แถวต่อ 1 ภาพ) — ดู [docs/external_data.md](docs/external_data.md)

## เริ่มต้น

```bash
git clone https://github.com/E3-Embed/bkk-cctv-dsde.git
cd bkk-cctv-dsde
pip install -r requirements.txt
python -m pytest -q
```

## โครงสร้าง repo

เครื่องมือวาดพื้นที่นับรถ (ROI): ดู [docs/computer_vision.md](docs/computer_vision.md)
Image pipeline **v1** (quality audit, preprocessing, YOLO, review และ resume): `python scripts/process_images.py --help`
Annotate รถและวัดผล pipeline: [docs/annotation_evaluation.md](docs/annotation_evaluation.md)

```
data/
  raw/          ข้อมูลต้นทาง + คำตอบดิบจาก API (data/raw/external/)
  external/     ตารางข้อมูลภายนอกที่พร้อมใช้
docs/           เอกสารแต่ละส่วน
scripts/        สคริปต์ที่รันจาก command line
src/bkkcctv/    โค้ดหลัก (external/ = ส่วนข้อมูลภายนอก)
tests/
```
