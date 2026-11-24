# Annotate ภาพและวัดผล pipeline

Baseline รอบ 25 พ.ย. 2026 ถูกเก็บถาวรที่
[pipeline_v1_2026-11-25](../data/evaluation/pipeline_v1_2026-11-25/README.md):
ประเมิน 99 ภาพ, unusable 1 ภาพ, MAE รวม 2.7980 คัน/ภาพ, micro F1 57.90% ที่ IoU 0.50
ใช้ snapshot นี้เทียบรอบถัดไป และเก็บผลรอบใหม่คนละโฟลเดอร์

## ภาพทดสอบอยู่ที่ไหน

รอบ `data/interim/cv/yolo_motorcycle015` มีรายชื่อ 100 ภาพจาก 100 กล้องใน `image_cv.csv`
ต้นฉบับยังอยู่ใน `../Datasets/CCTV/cctv_images` ตาม `images_root` ใน `run.json`
pipeline ไม่ได้คัดลอกภาพต้นฉบับมาไว้ใน output และภาพไม่ได้อยู่ใน GitHub
`review.html` มีเพียง preview ที่ย่อและวาดกรอบแล้ว เครื่องมือ annotate จะเปิดต้นฉบับโดยตรง

## เปิดเครื่องมือ

ใช้ Python environment ที่ติดตั้ง `requirements-cv.txt` แล้ว ไม่ต้องรัน YOLO ใหม่:

```powershell
.\.venv\Scripts\python.exe scripts/annotate_vehicles.py
```

ค่าปริยายใช้รอบ `yolo_motorcycle015` ครบทุกภาพ ไม่จำกัดเฉพาะ review queue
ระบุรอบ/ไฟล์อื่นได้ด้วย `--run PATH --labels PATH`
ผลปริยายอยู่ใน `data/annotations/eval_yolo_motorcycle015.json`
มี sample manifest และ ROI snapshot อยู่ในไฟล์ เพื่อระบุชุดประเมินอย่างชัดเจน
เปิดซ้ำเพื่อทำต่อได้; ไม่แสดงหรือเติมกรอบ YOLO ให้ เพื่อให้ ground truth เป็นอิสระจาก prediction

## วิธี annotate

1. ใส่ชื่อใน **Annotator** เลือก class: car, motorcycle, bus, truck
2. โหมด **Draw**: กดเมาส์ลากจากมุมหนึ่งไปมุมตรงข้ามของรถ
3. เมื่อ focus อยู่บนภาพ ใช้ปุ่ม `1` car, `2` motorcycle, `3` bus, `4` truck เปลี่ยน class สำหรับกรอบใหม่
4. โหมด **Edit** (`E`): คลิกเลือกกรอบ/เลือกในรายการขวา ลากมุมเพื่อ resize หรือลากด้านในเพื่อย้าย
   ใช้ **Apply class to selected** เปลี่ยนประเภทกรอบที่เลือก
5. ใช้ **Delete box**, **Undo / Ctrl+Z**, **Clear boxes** เพื่อแก้ไข
6. **Zoom + / -**, **Fit** และ scrollbar ช่วยวาดรถเล็ก พิกัดจะยังอิงภาพต้นฉบับ
7. กด **Save completed / Ctrl+S** แล้ว **Next** หรือ **Next unlabeled**

เส้นเหลืองเป็น ROI; กรอบเส้นประคืออยู่นอก ROI และไม่นับใน metrics
รายการมี `*` เมื่อจุดกึ่งกลางขอบล่างอยู่ใน ROI ใช้กติกาเดียวกับ pipeline
พยายามตีกรอบรถทุกคันที่นับใน ROI และบริเวณใกล้ขอบ อย่าวาดเพียงจุดหรือกรอบถนน
กำหนดวิธีตีกรอบรถที่ถูกบัง/ขาดขอบภาพ และการจัด pickup/van ให้ตรงกันทั้งชุดก่อนเริ่ม

ภาพที่ตรวจแล้วไม่มีรถให้ Save completed โดยไม่มีกรอบ และยืนยัน **Zero vehicles**
ภาพที่ยังไม่ Save จะเป็น **unannotated** ไม่ถูกตีความเป็นรถ 0 คัน
ภาพที่คนไม่สามารถให้คำตอบอ้างอิงได้ เลือก **unusable** พร้อมเหตุผลใน Notes
ภาพดังกล่าวจะถูกแยกออกจาก accuracy metrics และรายงานจำนวนไว้เสมอ
ภาพที่ pipeline ทำพลาดแต่คนยังอ่านได้ ให้ annotate ตามจริง อย่าเลือก unusable เพื่อซ่อนข้อผิดพลาดโมเดล

ไฟล์บันทึกใช้ normalized `xyxy`: `[x1/W, y1/H, x2/W, y2/H]` ช่วง 0–1
พร้อม class ID ของ COCO, ขนาดภาพ, SHA-256 ของต้นฉบับ, ชื่อผู้ annotate และเวลา UTC
บันทึกแบบ atomic และเตือนก่อนออก/เปลี่ยนภาพเมื่อมีข้อมูลยังไม่ save
อย่าเปิดสองหน้าต่างเขียน label file เดียวกันพร้อมกัน

## วัดผล

หลัง Save อย่างน้อยหนึ่งภาพ:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_cv.py
```

ผลอยู่ใน `data/interim/cv/yolo_motorcycle015/evaluation/`:

- `metrics.json`: MAE, RMSE, bias (prediction − GT), exact count rate แยกประเภทรถและยอดรวม
  พร้อม Precision, Recall, F1 แบบ micro และแยก class
- `per_image.csv`: จำนวนรถจริง/ทำนายและความคลาดเคลื่อนต่อภาพ พร้อมสถานะ pipeline failure

ใช้เฉพาะภาพสถานะ `annotated` ภาพ `unusable` และ `unannotated` จะแสดง coverage แยก
ไม่มี completed annotation จะหยุดพร้อมข้อความ ไม่แสดงคะแนนปลอมจากชุดว่าง
ค่า precision/recall/F1 ที่ไม่มี denominator จะเป็น `null` แทนการสมมติเป็น 0 หรือ 1

การประเมินกรอบใช้ raw detections จาก `detections.jsonl` ที่ผ่าน confidence ของ run แล้ว
ไม่นำ `corrected_*` / `final_*` จาก human review มาเป็น prediction
กรองทั้ง GT และ prediction ด้วย ROI เดียวกัน จากนั้นเรียง prediction ตาม confidence
จับคู่กับ GT class เดียวกันที่มี IoU สูงสุดและยังไม่ถูกใช้ โดย IoU ≥ 0.50 (เปลี่ยนด้วย `--iou`)
กรอบซ้ำจะเป็น FP และรถที่ตรวจไม่พบจะเป็น FN
นี่คือ Precision/Recall/F1 ณ confidence ที่ใช้ใน pipeline **ไม่ใช่ mAP หรือคะแนน `model.val()`**
อ้างอิงความหมาย metrics: [Ultralytics Performance Metrics](https://docs.ultralytics.com/guides/yolo-performance-metrics/)

หาก pipeline ประมวลผลภาพที่คน annotate ได้ไม่สำเร็จ จะนับเป็นไม่มี prediction:
รถจริงทั้งหมดในภาพนั้นเป็น FN และยังรวมใน count error เพื่อวัด end-to-end performance
ต้องรายงาน `pipeline_failures` คู่กับคะแนนเสมอ โดยเฉพาะภาพถนนว่างที่อาจมี count error = 0 แม้ pipeline ล้มเหลว

นำ label ชุดเดียวกันไปเทียบ run อื่นได้ โดย input fingerprints และ ROI ของภาพที่ annotate ต้องเหมือนเดิม:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_cv.py --run data/interim/cv/yolo_sample --labels data/annotations/eval_yolo_motorcycle015.json
```

เครื่องมือเช็กไฟล์ต้นฉบับเทียบรอบ inference ก่อน annotate และเช็ก SHA-256 อีกครั้งก่อนประเมิน
ถ้าต้นฉบับเปลี่ยน ให้ rerun pipeline และใช้ label file ใหม่ ไม่ฝืนใช้คะแนนจากภาพคนละชุด
เก็บโฟลเดอร์ต้นฉบับกับ output ไว้ด้วย ไฟล์ labels ไม่ได้ฝังรูปภาพ

100 ภาพนี้เคยถูกเปิดตรวจและใช้ปรับ threshold แล้ว จึงเหมาะเป็น development benchmark
หากต้องการคะแนนสุดท้ายที่ไม่เอนเอียงจากการปรับค่า ควรมี held-out set ใหม่แยกจากชุดนี้
