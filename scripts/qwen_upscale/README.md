# Qwen Edit 2509 Upscale LoRA

สคริปต์สำหรับ upscale ภาพ CCTV 2× และทดสอบ Lightning 4/8 steps บน GPU ภายในเครื่อง

## ตั้งค่า

ใช้ Python 3.12 กับ PyTorch และ torchvision รุ่น CUDA ที่เข้าคู่กัน แล้วติดตั้ง dependencies เพิ่มจาก root ของ repo

```powershell
rtk proxy python -m pip install -r scripts/qwen_upscale/requirements.txt
rtk proxy python -m pip install ultralytics pandas
```

ตั้ง `QWEN_COMFYUI_DIR` เป็นโฟลเดอร์ ComfyUI ที่มี `nodes.py` หากใช้โฟลเดอร์เดิมของโปรเจกต์ สคริปต์จะค้นที่ `../tmp/qwen-upscale/ComfyUI` รุ่นที่ใช้ทดสอบคือ [ComfyUI v0.3.76](https://github.com/Comfy-Org/ComfyUI/tree/30c259cac8c08ff8d015f9aff3151cb525c9b702) พร้อม [ComfyUI-GGUF](https://github.com/city96/ComfyUI-GGUF/tree/6ea2651e7df66d7585f6ffee804b20e92fb38b8a) ใน `custom_nodes/ComfyUI-GGUF`

| โฟลเดอร์ใต้ ComfyUI | ไฟล์โมเดล | แหล่ง |
|---|---|---|
| `models/unet` | `Qwen-Image-Edit-2509-Q3_K_M.gguf` | [QuantStack](https://huggingface.co/QuantStack/Qwen-Image-Edit-2509-GGUF) |
| `models/text_encoders` | `Qwen_Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf`, `mmproj-Qwen_Qwen2.5-VL-7B-Instruct-bf16.gguf` | [bartowski](https://huggingface.co/bartowski/Qwen_Qwen2.5-VL-7B-Instruct-GGUF) |
| `models/vae` | `qwen_image_vae.safetensors` | [Comfy-Org](https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI/tree/main/split_files/vae) |
| `models/loras` | `qwen-edit-enhance_64-v3_000001000.safetensors`, `qwen-edit-enhance_000004250.safetensors` | [Upscale LoRA](https://huggingface.co/vafipas663/Qwen-Edit-2509-Upscale-LoRA) |
| `models/loras` | `Qwen-Image-Edit-2509-Lightning-4steps-V1.0-fp32.safetensors`, `Qwen-Image-Edit-2509-Lightning-8steps-V1.0-fp32.safetensors` | [Lightx2v](https://huggingface.co/lightx2v/Qwen-Image-Lightning/tree/main/Qwen-Image-Edit-2509) |

## รันภาพเดียว

```powershell
rtk proxy python scripts/qwen_upscale/run_upscale.py --image path/to/frame.jpg --steps 4 --output path/to/output
```

สคริปต์บันทึก PNG, workflow และเวลารันรวมการโหลดโมเดล ใช้ `--steps 8` สำหรับ Lightning 8 steps หรือ `--validate-only` เพื่อตรวจ workflow ก่อน inference

## เทียบ 4 กับ 8 steps

ชุดทดสอบใช้ภาพจาก `../Datasets/CCTV/cctv_images` และ `best.pt` จาก `../cctv_label_600_2026-11-25/training_runs/yolo26s_cctv_v1/weights/best.pt` สคริปต์จะใช้ ground truth ชุด test ที่บันทึกไว้ใน repo เพื่อเลือกภาพ 12 ภาพแบบจับคู่

```powershell
rtk proxy python scripts/qwen_upscale/ab_lightning.py prepare
rtk proxy python scripts/qwen_upscale/ab_lightning.py 8
rtk proxy python scripts/qwen_upscale/ab_lightning.py 4
rtk proxy python scripts/qwen_upscale/ab_lightning.py score
```

ผลอยู่ใน `../output/qwen-lightning-ab-2026-11-29` หากหยุดกลางทาง รันคำสั่งของจำนวน steps เดิมซ้ำเพื่อทำภาพที่ยังขาด `score` สร้าง `metrics.json` และ `per-image.csv` สำหรับ Count MAE ใน ROI, motorcycle precision/recall ที่ IoU 0.50 และเวลา upscale

`compare.py` ใช้ทำภาพเทียบสำหรับภาพตัวอย่างกล้อง 1815 โดยอ่านผลจาก `../output/qwen_upscale_1815` และเพิ่ม FSRCNN/EDSR เมื่อมีไฟล์ผลจากสองวิธีนั้น
