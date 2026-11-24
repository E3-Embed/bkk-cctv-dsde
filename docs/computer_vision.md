# Road ROI editor

เครื่องมือกำหนดพื้นที่นับรถด้วย polygon หนึ่งชุดต่อกล้อง ทำงานบนเครื่อง ไม่ส่งภาพออกไปภายนอก

## เริ่มใช้งาน (PowerShell จากโฟลเดอร์ repo)

```powershell
python -m pip install -r requirements-cv.txt
python scripts/annotate_roi.py
```

ค่าเริ่มต้นอ่านภาพจาก `../Datasets/CCTV/cctv_images` และรายชื่อภาพจาก
`data/raw/image_index.csv.gz` หากเก็บภาพไว้ที่อื่น ระบุ:

```powershell
python scripts/annotate_roi.py --images "D:\cctv_images"
```

ใช้ `--index PATH` เปลี่ยน image index และ `--out PATH` เปลี่ยนไฟล์ผลลัพธ์
ต้องมี Tkinter (มากับ Python installer บน Windows โดยเลือก Tcl/Tk)

## วิธีวาด

1. เลือกกล้องจาก Camera เครื่องมือเริ่มที่ภาพช่วงเที่ยงเมื่อมี และข้ามภาพที่ index flag ว่าง
2. คลิกตามขอบพื้นที่ถนนตามลำดับ รูปจะปิดเชื่อมจุดสุดท้ายกับจุดแรกให้อัตโนมัติ
   ใช้อย่างน้อย 3 จุด ห้ามลากเส้นตัดกัน และไม่ต้องคลิกจุดแรกซ้ำ
3. ลากจุดสีเหลืองเพื่อแก้ไข ใช้ Undo / คลิกขวา / Ctrl+Z ย้อนการแก้ไข หรือ Clear เริ่มใหม่
4. ใช้ Previous image / Next image ตรวจพื้นที่เดิมกับภาพต่างเวลา โดย polygon จะคงเดิม
5. กด Save ROI / Ctrl+S แล้ว Next camera หน้าต่างจะแจ้งเตือนหากมีการแก้ไขที่ยังไม่บันทึก
6. เปิดโปรแกรมครั้งต่อไปเพื่อโหลด ROI เดิมและแก้ไขต่อได้

ROI หนึ่งชุดใช้สำหรับมุมกล้องเดียว หากกล้องหมุน ซูม หรือเปลี่ยนการ crop ห้ามใช้ ROI เดิม
โดยไม่ตรวจสอบ รุ่นนี้ยังไม่แยก ROI ตามช่วงเวลาหรือทิศทางเดินรถ
Clear เป็นการล้างจุดในหน้าต่าง ไม่ลบ ROI ที่บันทึกไว้จนกว่าจะวาดชุดใหม่และ Save

## ผลลัพธ์และการนำไปนับรถ

บันทึกที่ `data/annotations/camera_rois.json` (นำเข้า git ได้ ไม่มีภาพอยู่ในไฟล์)
ภายใน `cameras` ใช้ camera ID แบบ string เป็น key แต่ละรายการมี:

- `roi_id`: `road_roi`
- `image_path`: ภาพอ้างอิงที่เปิดอยู่ตอนบันทึก
- `image_width`, `image_height`: ขนาดภาพอ้างอิง
- `polygon`: ลิสต์ `[x, y]` แบบสัดส่วน 0–1; จุดกำเนิดอยู่มุมซ้ายบน

เมื่อใช้กับภาพมุมเดิม ขนาด W × H ให้แปลงจุดเป็น `(x * W, y * H)`
จากนั้นตรวจรถบนภาพต้นฉบับและนับเมื่อจุดกึ่งกลางขอบล่างของ bounding box อยู่ใน ROI
ROI เป็นพื้นที่นับ ไม่ใช่ bounding box สำหรับฝึก detector
จำนวนรถจากคนละกล้องยังเปรียบเทียบตรง ๆ ไม่ได้เพราะเห็นพื้นที่ถนนต่างกัน

## ตรวจสอบ

```powershell
python -m pytest -q
```

เมื่อมี Pillow และ Tkinter การทดสอบ editor จะเปิดหน้าต่างชั่วครู่เพื่อตรวจการคลิก ลากจุด
Undo เปลี่ยนภาพ/กล้อง ย่อหน้าต่าง และบันทึก/โหลดพิกัดกลับ หากไม่มี Pillow จะข้าม GUI test

## Image processing pipeline v1

เครื่องมือสร้าง ground truth และวัดประสิทธิภาพ: [annotation_evaluation.md](annotation_evaluation.md)

Subtasks ของ pipeline รุ่นแรก:

- [x] ตรวจ decode ภาพจริง, ภาพ uniform, ROI หาย/สัดส่วนภาพเปลี่ยน และวัดคุณภาพใน ROI
- [x] ติด flags ด้วย threshold ที่ตั้งรายกล้องได้; ภาพคุณภาพต่ำยังผ่านเข้า YOLO
- [x] เลือกภาพเดิม (default), Gamma หรือ CLAHE บน L ของ LAB โดยคง geometry เดิม
- [x] YOLO COCO vehicle classes → นับจุดกึ่งกลางขอบล่างของกรอบที่อยู่ใน ROI รวมขอบเขต
- [x] Checkpoint/resume, manifest, ผลต่อภาพ/รายชั่วโมง, คิวตรวจ, preview และ merge คำตอบคน
- [x] Tests สำหรับภาพเสีย, Unicode path, ROI, zero/null, resume และ human correction
- [ ] ทีมตรวจภาพเพื่อ calibrate quality thresholds รายกล้องและประเมิน count MAE
- [ ] ทดลอง preprocessing บนชุดทดสอบแยกก่อนเลือกรันเต็มชุด

### เริ่มจาก quality audit

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-cv.txt
.\.venv\Scripts\python.exe scripts/process_images.py --quality-only --limit 1000 --out data/interim/cv/quality_audit
```

`--limit` เลือกตัวอย่างกระจายตามลำดับกล้อง/เวลา ไม่ได้เลือกเฉพาะ 1,000 ภาพแรก
ใส่ `--cameras 11 1028` เพื่อจำกัดกล้อง ถ้าไม่ใส่ limit จะทำทุกภาพใน index
ค่าเริ่มต้นไม่ตัดภาพจากขนาดไฟล์/blur/dark/glare: reject อัตโนมัติเฉพาะ decode ไม่ได้หรือภาพทั้งเฟรมสีเดียว
ส่วน `index_blank_hint` เป็นเพียง flag เท่านั้น ภาพ offline ที่มีข้อความ/ภาพเบลอหนักต้องตรวจโดยคน

ผลคุณภาพประกอบด้วย `blur_score` (variance of Laplacian), `brightness_mean`, `contrast_std`,
`dark_ratio` (gray ≤ 10), `bright_ratio` (gray ≥ 245) วัดบน ROI ของภาพต้นฉบับ
Laplacian คำนวณก่อนเลือก ROI และตัดขอบ mask ออก เพื่อลดขอบปลอม; bright_ratio เป็นสัดส่วน
พิกเซลสว่าง ไม่ใช่ข้อพิสูจน์ว่ามี glare เพราะรถสีขาวก็สว่างได้

### ตั้ง quality flags หลังดูตัวอย่างจริง

คัดลอก `configs/quality.example.json` แล้วตั้งค่าใน `defaults` หรือ override ใน `cameras`
รองรับ `blur_below`, `contrast_below`, `dark_ratio_above`, `bright_ratio_above`
ratio อยู่ช่วง 0–1 ค่าเหล่านี้ส่งเข้า review เท่านั้น ไม่ทำให้จำนวนรถหายไป
ตัวอย่าง syntax (ตัวเลขสาธิต ต้อง calibrate กับภาพจริงก่อนใช้):

```json
{"defaults": {}, "cameras": {"11": {"blur_below": 20, "dark_ratio_above": 0.7}}}
```

ใช้ `--quality-config configs/my_quality.json` ไม่มี threshold blur ค่าเดียวที่รับประกันใช้ได้ทุกกล้อง

### รัน YOLO baseline

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-yolo.txt
.\.venv\Scripts\python.exe scripts/process_images.py --model ../yolo26s.pt --limit 100 --out data/interim/cv/yolo_sample
```

ต้องมี weights อยู่ในเครื่องก่อน pipeline ไม่ download model ให้เอง ตั้ง `--device 0` หากใช้ CUDA
ที่ติดตั้งถูกต้อง; default เป็น CPU ใช้ `--conf` และ `--imgsz` เปลี่ยน detection settings
ค่าเริ่มต้น motorcycle ใช้ confidence ≥ 0.15 (`--motorcycle-conf`) ส่วน car/bus/truck ใช้ ≥ 0.25 (`--conf`)
ขั้น candidate detection ใช้ค่าต่ำสุดของสอง threshold แล้วกรองแยก class ก่อนนับและ export
ค่า `--review-conf 0.4` ยังเป็นเกณฑ์เรียกคนตรวจ ไม่ใช่เกณฑ์ตัด detection
เปลี่ยน threshold ต้องใช้ output folder ใหม่ เพื่อไม่ใช้ checkpoint จากค่าเดิม
โมเดลต้องใช้ COCO class IDs: car=2, motorcycle=3, bus=5, truck=7

ทดลอง preprocessing ให้ใช้คนละ output folder เพื่อเทียบกับ baseline:

```powershell
.\.venv\Scripts\python.exe scripts/process_images.py --model ../yolo26s.pt --limit 100 --preprocess gamma --gamma 0.8 --out data/interim/cv/gamma_sample
```

Gamma ใช้ `output = 255 * (input/255)^gamma` ดังนั้น gamma < 1 ทำให้สว่างขึ้น
เลือก `--preprocess clahe --clip-limit 2` เพื่อทดลอง CLAHE
ถ้าใช้ `--enhance-flagged-only` จะปรับเฉพาะภาพที่มี flag `dark` หรือ `low_contrast`
ต้องมี quality config ที่กำหนด thresholds ก่อน flag เหล่านี้จึงจะเกิด
ไม่มีการ deblur/inpaint/glare removal อัตโนมัติ: ยังไม่มีผลประเมินว่าช่วยให้นับรถดีขึ้น
แนวทางอ้างอิง: [Ultralytics Predict](https://docs.ultralytics.com/modes/predict/),
[OpenCV CLAHE](https://docs.opencv.org/4.x/d5/daf/tutorial_py_histogram_equalization.html)

### Human check และ output

แต่ละ output folder มี:

| ไฟล์ | หน้าที่ |
|---|---|
| `image_cv.csv` | 1 แถวต่อภาพ เชื่อม external data ด้วย `image_path` |
| `camera_hour_cv.csv` | ค่าเฉลี่ยจำนวนรถต่อภาพ รายกล้อง/ชั่วโมง และ `n_images`, `n_counted` |
| `detections.jsonl` | กรอบรถทั้งหมด confidence และ `inside_roi` สำหรับตรวจย้อนกลับ |
| `review_queue.csv` | ภาพมี flags/invalid รวม deterministic random sample (default 5%) |
| `reviews.csv` | สำเนาคิวสำหรับคนแก้ ไม่เขียนทับเมื่อรันซ้ำ |
| `run.json`, `summary.json` | config, ROI, versions, model hash, run ID และสรุปสถานะ |
| `checkpoint.sqlite` | ผลระหว่างทาง รันคำสั่งเดิมเพื่อ resume |

`quality_only`, ภาพเสีย, ROI หาย/สัดส่วนผิด จะมี counts ว่าง; ตรวจสำเร็จแต่ไม่พบรถคือ 0
สัดส่วนภาพเปลี่ยนจาก reference เกิน 2% จะหยุดนับภาพนั้นให้ตรวจ ROI แต่การหมุน/ซูมมุมกล้อง
ที่สัดส่วนไม่เปลี่ยนยังต้องตรวจเอง `exact_repeat` เป็นเพียงภาพพิกเซลตรงกันในกล้องเดียวกัน
ไม่ได้แปลว่ากล้องค้างแน่นอน และ timestamp overlay ที่เปลี่ยนทำให้ตรวจซ้ำแบบนี้ไม่เจอ

สร้างภาพ preview เพื่อเปิดดูใน browser (local HTML มีภาพฝังในไฟล์ ไม่มีการอัปโหลด):

```powershell
.\.venv\Scripts\python.exe scripts/preview_cv.py --out data/interim/cv/yolo_sample --limit 50
```

เปิด `review.html` ใน output folder: กรอบเขียว = นับ, เทา = อยู่นอก ROI, เหลือง = ROI
ภาพปรับคุณภาพมี original/processed เทียบกัน จากนั้นแก้ `reviews.csv`:

- `review_status` ว่าง: ยังไม่ตรวจ
- `accepted`: ยอมรับ prediction เดิม ใช้กับภาพที่ YOLO สำเร็จเท่านั้น
- `corrected`: ใส่ `corrected_n_car`, `corrected_n_motorcycle`, `corrected_n_bus`, `corrected_n_truck`
  ให้ครบ 4 ค่า รวมค่า 0; pipeline คำนวณยอดรวมให้
- `unusable`: คนตัดสินว่าอ่านข้อมูลไม่ได้ จำนวน final เป็นค่าว่าง
- ใส่ `reviewer`, `notes` เพื่อเก็บเหตุผล โดยไม่แก้ prediction เดิมหรือ run/input fingerprint

Merge โดยรันคำสั่งเดิมเพิ่ม `--reviews`:

```powershell
.\.venv\Scripts\python.exe scripts/process_images.py --model ../yolo26s.pt --limit 100 --out data/interim/cv/yolo_sample --reviews data/interim/cv/yolo_sample/reviews.csv
```

ผลโมเดลอยู่ใน `n_*`, ผลคนแก้ใน `corrected_n_*`, ผลใช้งานใน `final_n_*`
final ของภาพที่ยังไม่ตรวจเป็น prediction เดิม จึงต้องดู `review_status` ด้วยหากต้องการเฉพาะข้อมูลตรวจแล้ว
ไม่เติม counts จาก external data และค่าเฉลี่ยรายชั่วโมงไม่ใช่จำนวนรถที่ผ่านถนนจริง

Resume ใช้ขนาดไฟล์+mtime และข้อมูล index เพื่อ invalidation ภาพที่เปลี่ยน (ไม่อ่าน hash ทุกไฟล์ซ้ำ)
checkpoint commit ทุก 50 ภาพและเมื่อออกตามปกติ/exception อาจทำซ้ำไม่เกิน 49 ภาพหาก process ถูก kill
เปลี่ยน ROI/model/threshold/preprocessing/dependency versions ต้องเลือก output folder ใหม่
อย่ารันสอง process เขียน output folder เดียวกันพร้อมกัน
หากขยาย limit ภายหลัง คิวที่สร้างใหม่อยู่ใน `review_queue.csv` แต่ `reviews.csv` เดิมยังคงอยู่
เพื่อรักษางานคน ต้องนำรายการใหม่มาเพิ่มเองหรือใช้ไฟล์คิวใหม่เป็น `--reviews`
