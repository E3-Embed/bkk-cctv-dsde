# ตรวจจับภาพเสียอัตโนมัติได้แค่ไหน? — ทดสอบกับป้ายที่ตรวจด้วยตา 661 ภาพ

**คำถาม**: เรามีป้าย `is_corrupted` (661 ภาพ จาก 61,319) ซึ่งตรวจด้วยตาแล้ว
จะใช้มัน "สอน" ให้ระบบหาภาพเสียเองได้หรือไม่ — หรือต้องตรวจด้วยตาต่อไป

**คำตอบสั้น**: ภาพขาวล้วนตรวจได้อัตโนมัติอยู่แล้ว (กฎขนาดไฟล์) แต่ภาพ **เพี้ยน 157 ภาพ**
แยกไม่ออกด้วยสถิติราคาถูก และการฝึกโมเดลจาก 157 ตัวอย่างเป็นทางที่ผิด → **คงป้ายไว้เป็น
แหล่งความจริง** และใช้ตัวตรวจเชิงโครงสร้างคัดกรองส่วนที่ทำได้

---

## 1. ข้อมูลและคุณสมบัติที่ใช้

ทดสอบด้วยคุณสมบัติที่ **มีอยู่แล้วโดยไม่ต้องเปิดไฟล์ภาพ** (จึงรันซ้ำได้ใน repo นี้):

| คุณสมบัติ | ที่มา |
|---|---|
| `log(bytes / ค่ากลางของกล้องตัวนั้น)` | ขนาดไฟล์เทียบกับกล้องเดียวกัน |
| 9 คะแนนจาก FiftyOne image-quality plugin | `odd_size`, `odd_aspect_ratio`, `low_information`, `light`, `grayscale`, `dark`, `blurry`, `exact_duplicate`, `near_duplicate` |

การหารด้วยค่ากลางของกล้องเป็นสิ่งจำเป็น เพราะแต่ละกล้องบีบอัดภาพไม่เท่ากัน

**โปรโตคอล**: `StratifiedKFold(5, shuffle=True, random_state=0)` · `StandardScaler` +
`LogisticRegression(class_weight="balanced")` · รายงาน ROC-AUC, PR-AUC และจุดใช้งานที่
"ยอมให้flagged 1% ของภาพ" (ซึ่งใกล้เคียงกับจำนวนภาพเสียจริง 1.08%)

## 2. ผล — `is_corrupted` (661 ภาพ, 1.08%)

| คุณสมบัติเดี่ยว | AUC |
|---|---|
| `blurry_score` | **0.950** |
| `low_information_score` | 0.931 |
| `log_size_ratio` | 0.919 |
| `exact_duplicate_score` | 0.905 |
| `odd_size_score` | 0.898 |
| `light_score` | 0.862 |
| `odd_aspect_ratio_score` | 0.855 |
| `dark_score` | 0.839 |
| `near_duplicate_score` | 0.536 |

โมเดลรวม 10 คุณสมบัติ: **ROC-AUC 0.958 · PR-AUC 0.888**

| จุดใช้งาน | ตรวจจับได้ | ผิดพลาด | recall | precision |
|---|---|---|---|---|
| flagged 1.0% แรก | 578 / 661 | 36 | 0.87 | 0.94 |
| flagged 0.5% แรก | 307 / 661 | 0 | 0.46 | 1.00 |

## 3. ผล — `is_garbled` (157 ภาพ, 0.26%) ← เป้าหมายจริง

| คุณสมบัติเดี่ยว | AUC |
|---|---|
| `blurry_score` | 0.783 |
| `low_information_score` | 0.704 |
| `log_size_ratio` | 0.655 |
| `odd_aspect_ratio_score` | 0.612 |
| `odd_size_score` | 0.598 |
| `exact_duplicate_score` | 0.595 |
| `light_score` | 0.586 |
| `dark_score` | 0.556 |
| `near_duplicate_score` | 0.535 |

โมเดลรวม 10 คุณสมบัติ: **ROC-AUC 0.848 · PR-AUC 0.396** (เทียบกับ baseline แบบสุ่ม = 0.0026)

| จุดใช้งาน | ตรวจจับได้ | ผิดพลาด | recall | precision |
|---|---|---|---|---|
| flagged 1.0% แรก | 75 / 157 | 539 | 0.48 | **0.12** |
| flagged 0.5% แรก | 68 / 157 | 239 | 0.43 | **0.22** |

## 4. อ่านผลอย่างไร

**ตัวเลข `is_corrupted` ที่ดูดี (0.958) ไม่ได้แปลว่าเราจับภาพเพี้ยนได้** — เพราะ 504 จาก 661
เป็นภาพขาวล้วน ซึ่งมีลักษณะชัดเจนมาก (ไม่มีรายละเอียด → `blurry_score` = 0.950 คือการวัด
"ภาพเรียบ" ไม่ใช่การวัด "ภาพเสีย") เมื่อแยก 504 ออกแล้ว เหลือ 157 ที่ต้องจับจริง ๆ และผลหลุดทันที

**ที่จุดใช้งานจริง 12% precision หมายถึง** ถ้าส่งภาพให้คนตรวจทุกภาพที่โมเดลธง จะได้ภาพเสียจริง
1 ใน 8 — แย่กว่าการตรวจด้วยตาเปล่า และจะทำให้ทีมเลิกเชื่อ flag นี้

**ทำไมการฝึกโมเดลจึงเป็นทางที่ผิดในเคสนี้** (นอกเหนือจากตัวเลข):

1. **คลาสเป้าหมายเป็น "อะไรก็ตามที่พัง"** ซึ่งเป็นเซตเปิด — โมเดลที่เรียนจาก 157 ตัวอย่างของ
   การเพี้ยนแบบหนึ่ง จะจับได้เฉพาะแบบนั้น พอต้นทางพังแบบใหม่ (สีสลับ, ครึ่งเฟรมซ้ำ) โมเดล
   จะตอบว่า "ปกติ" และ pipeline จะรายงานความแม่นสูงพร้อมส่งภาพเสียออกไป
2. **157 ตัวอย่างน้อยเกินกว่าจะกันชุดทดสอบ** — 5-fold บน 157 แถวแปลว่าแต่ละ fold มี ~126
   ตัวอย่างฝึก ตัวเลขที่ได้จึงเป็นค่าที่ดีเกินจริงอยู่แล้ว
3. **ภาพที่แยกไม่ออกด้วยสถิติ อาจแยกได้ด้วยการเทียบกับฉาก** — กล้องนิ่งเห็นฉากเดิมทุกวัน
   ค่ากลาง (median) ของทั้งวันคือพื้นหลัง ภาพเพี้ยนจะเบี่ยงเป็นบริเวณกว้างและเบี่ยงค้าง
   ในขณะที่รถจริงเคลื่อนที่ → นี่คือวิธีที่ควรลงทุน ถ้าจะลงทุน (ต้องมีไฟล์ภาพ)

## 5. สิ่งที่ทำแทน

| ประเภทความเสียหาย | วิธี | สถานะ |
|---|---|---|
| ไฟล์ขาด / decode ไม่ได้ / ไม่มี `FFD9` | Pillow `verify()` + `load()` + ตรวจ marker (`image_checks.py`) | ✅ พร้อมใช้ แม่นยำ 100% ในกลุ่มนี้ |
| ภาพเรียบ/ขาวล้วน | `bytes < 2000` (calibrated — ดู `docs/data_engineering.md`) | ✅ ใช้อยู่ใน `is_blank` |
| ภาพเพี้ยนแต่ขนาดปกติ | ป้ายที่ตรวจด้วยตา + ตัวคัดกรองเบื้องต้น (block-seam, row-tear) ที่ยังไม่ calibrate | ⚠️ คงป้ายไว้เป็นแหล่งความจริง |
| "ไม่เหมือนที่กล้องนี้เคยเห็น" | median frame ของกล้อง-วัน เทียบต่อภาพ | 🕓 ต้องมีไฟล์ภาพก่อน |

## 6. จะทำให้ตัวเลขนี้ดีขึ้นได้อย่างไร

มีภาพอยู่ในมือ → ทำ 3 อย่างนี้ (ทั้งหมด ~1 ชั่วโมง):

1. รัน `image_checks.scan()` กับ **157 ภาพเพี้ยน + ตัวอย่างภาพปกติ ~2,000 ภาพ** แล้วเลือก
   threshold ของ `block_seam` / `row_jump` จากกราฟ → ได้ recall/precision จริง ไม่ใช่ค่าจากภาพสังเคราะห์
2. รัน `temporal_outliers()` ต่อกล้อง-วันที่ถูกธง เพื่อดูว่าภาพเพี้ยนเบี่ยงจาก median frame
   มากกว่าภาพปกติแค่ไหน (นี่คือหลักฐานว่า "วิธีที่ควรใช้" ได้ผลหรือไม่)
3. ถ้าตัวเลขยังไม่พอ → ลอง one-class บน **60,658 ภาพปกติ** (ไม่ใช่ 157 ภาพเสีย) เพราะ
   "เรียนรู้อะไรคือปกติ" ทนต่อความเสียหายแบบใหม่ได้มากกว่า

## 7. รันซ้ำตัวเลขในเอกสารนี้

```python
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, average_precision_score

i = pd.read_parquet("data/processed/images.parquet")
i["log_size_ratio"] = np.log(i.bytes / i.groupby("camera_id").bytes.transform("median"))
feats = ["log_size_ratio", "odd_size_score", "low_information_score", "light_score",
         "blurry_score", "exact_duplicate_score", "near_duplicate_score",
         "grayscale_score", "dark_score", "odd_aspect_ratio_score"]

for target in ["is_corrupted", "is_garbled"]:
    y = i[target].to_numpy().astype(int)
    pipe = make_pipeline(StandardScaler(),
                         LogisticRegression(class_weight="balanced", max_iter=2000))
    prob = cross_val_predict(pipe, np.nan_to_num(i[feats].to_numpy(float)), y,
                             cv=StratifiedKFold(5, shuffle=True, random_state=0),
                             method="predict_proba")[:, 1]
    print(target, round(roc_auc_score(y, prob), 3), round(average_precision_score(y, prob), 3))
```
