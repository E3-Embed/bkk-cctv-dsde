# ภาพสำหรับสไลด์ (1920×1080)

| ไฟล์ | เนื้อหา |
|---|---|
| `dashboard_overview.png` | หน้า `/` ภาพรวมสัปดาห์: heatmap วัน×ชั่วโมง จังหวะรายชั่วโมง ส่วนผสมของรถ |
| `dashboard_map.png` | หน้า `/map` แผนที่ 99 กล้องแยกตามกลุ่มรูปแบบรายวัน |
| `dashboard_camera_395.png` | หน้า `/camera/395` แยกเสาชิงช้า (กล้องที่ผ่านการทดสอบเรื่องฝน) พร้อมเส้น PM2.5 |
| `dashboard_camera_150.png` | หน้า `/camera/150` ใกล้โรงเรียนสามเสน |
| `dashboard_insights_tidal.png` | หน้า `/insights` ข้อค้นพบที่ 1 ทิศทาง |
| `dashboard_insights_pm25.png` | หน้า `/insights` ส่วนเสริม จราจรกับ PM2.5 และเรื่องร้องเรียน Traffy |
| `cv_roi_detections.png` | ROI + กรอบตรวจจับ 2 กล้อง กลางวัน/กลางคืน (ต้องสร้างในเครื่องที่มีภาพต้นฉบับ ดูด้านล่าง) |

ภาพ dashboard ใช้ธีม Daylight ภาษาไทย สร้างใหม่ได้ด้วย

```powershell
cd dashboard
npm run build
npm start                     # อีกหน้าต่างหนึ่ง
npm i --no-save playwright
npx playwright install chromium
node scripts/slide-screenshots.mjs http://localhost:3000
```

ภาพ ROI ต้องมีภาพต้นฉบับ (ไม่อยู่ใน git) แล้วรันจากโฟลเดอร์ repo:

```powershell
python scripts/render_slide_roi.py --images ../Datasets/CCTV/cctv_images
```

สคริปต์ใช้กรอบจากชุดทดสอบของโมเดล fine-tuned ที่ commit ไว้ และตรวจจำนวนรถที่นับได้กับ `image_cv.csv` ก่อนบันทึก
ข้อความภาษาไทยต้องใช้ Pillow ที่มี raqm ถ้าไม่มีจะใช้ภาษาอังกฤษแทน
