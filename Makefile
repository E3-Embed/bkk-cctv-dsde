# คำสั่งหลักของส่วน Data Engineering
# make pipeline  -> ข้อมูลภายนอก (cache) → gold → notebook → dashboard → tests → ตรวจว่าตัวเลขไม่เปลี่ยน
# make data      -> สร้างทุกอย่างใหม่จากข้อมูลใน repo (ไม่ใช้ network, ไม่ใช้ภาพ)
# make figures   -> สร้างรูปสำหรับรายงาน
# make test      -> รัน test ทั้งหมด
PY ?= python

.PHONY: all pipeline data figures test clean coverage help

help:
	@echo "make pipeline  external (offline) -> gold -> notebook -> dashboard -> tests -> drift check"
	@echo "make data      build image_quality + gold tables + figures"
	@echo "make figures   regenerate docs/figures/*.png"
	@echo "make test      run pytest"
	@echo "make clean     remove generated parquet files and figures"

all: data

pipeline:
	$(PY) scripts/run_pipeline.py

data:
	$(PY) scripts/build_all.py

figures:
	$(PY) scripts/plot_data_quality.py

test:
	$(PY) -m pytest -q

coverage:
	$(PY) -c "import pandas as pd; d=pd.read_parquet('data/processed/camera_hour.parquet'); s=d.status.value_counts(); print(s.to_string()); print(f'observed {d.coverage_ok.mean()*100:.2f}% of {len(d):,} camera-hours')"

clean:
	rm -f data/processed/*.parquet docs/figures/*.png
