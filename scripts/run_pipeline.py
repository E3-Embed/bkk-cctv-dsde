"""Workflow end-to-end คำสั่งเดียว: ข้อมูลภายนอก → ตาราง gold → Data Science → dashboard → tests

    python scripts/run_pipeline.py                 # หรือ: make pipeline
    python scripts/run_pipeline.py --skip dashboard tests
    python scripts/run_pipeline.py --allow-changes # ยอมรับเมื่อผลลัพธ์ที่ track ไว้มีตัวเลขเปลี่ยน

ขั้นตอน (หยุดทันทีที่ขั้นใดล้ม และบันทึก log ที่ data/interim/pipeline/<run>.log):

1. external   ``fetch_external.py --offline``  สร้างตารางข้อมูลภายนอกจาก cache ใน data/raw/external (ไม่ยิง API)
2. tables     ``build_dataset.py``             ตาราง gold: images / camera_hour / cameras
3. figures    ``plot_data_quality.py``         กราฟคุณภาพข้อมูลใน docs/figures/
4. notebook   รัน ``notebooks/traffic_data_science.ipynb`` ด้วย nbclient แล้วนำ CSV ไปที่
              data/processed/traffic_analysis/ (คัดลอกเฉพาะไฟล์ที่ตัวเลขเปลี่ยน)
5. dashboard  ``npm run data`` ใน dashboard/ ถ้ามี dashboard และ node
6. tests      ``pytest -q``
7. drift      เทียบไฟล์ที่ track ไว้กับ commit ปัจจุบันตามเนื้อหา (ไม่ใช่ไบต์)
              ไฟล์ที่เนื้อหาเท่าเดิมแต่ไบต์ต่าง (เช่น metadata เวอร์ชัน pandas) จะถูกคืนเป็นไฟล์เดิม
              ถ้าตัวเลขเปลี่ยนจะล้ม เว้นแต่ใช้ --allow-changes
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

NOTEBOOK = ROOT / "notebooks" / "traffic_data_science.ipynb"
ANALYSIS_DIR = ROOT / "data" / "processed" / "traffic_analysis"
INTERIM = ROOT / "data" / "interim"
DASHBOARD = ROOT / "dashboard"
# PNG จากโน้ตบุ๊ก → ภาพประกอบรายงาน (ใช้กับ --publish-figures)
NOTEBOOK_FIGURES = {
    "tidal_profiles.png": "traffic_tidal.png",
    "rain_effect.png": "traffic_rain.png",
    "ratchada_lags.png": "traffic_ratchada.png",
    "cluster_profiles.png": "traffic_clusters.png",
}
STEPS = ("external", "tables", "figures", "notebook", "dashboard", "tests", "drift")
RTOL = 1e-9  # ต่างกันระดับหลักสุดท้ายของ float จากต่างเครื่อง ถือว่าเท่ากัน


class Log:
    """พิมพ์ทั้งหน้าจอและไฟล์ log"""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file = path.open("w", encoding="utf-8")
        self.path = path

    def __call__(self, message: str = "") -> None:
        print(message, flush=True)
        self.file.write(message + "\n")
        self.file.flush()


# ---------------------------------------------------------------------------- comparison
def _read_table(path: Path, data: bytes):
    import pandas as pd

    if path.suffix == ".parquet":
        return pd.read_parquet(io.BytesIO(data))
    if path.name.endswith(".csv.gz"):
        data = gzip.decompress(data)
    return pd.read_csv(io.BytesIO(data), encoding="utf-8-sig", low_memory=False)


def same_content(path: Path, old: bytes, new: bytes) -> bool:
    """เนื้อหาเท่ากันหรือไม่ โดยไม่สนใจ metadata ที่ขึ้นกับเครื่องหรือเวลา"""
    if old == new:
        return True
    if path.suffix in {".parquet", ".csv"} or path.name.endswith(".csv.gz"):
        import pandas as pd

        try:
            pd.testing.assert_frame_equal(_read_table(path, old), _read_table(path, new),
                                          check_exact=False, rtol=RTOL)
            return True
        except AssertionError:
            return False
    if path.suffix == ".png":
        from PIL import Image, ImageChops

        a, b = Image.open(io.BytesIO(old)), Image.open(io.BytesIO(new))
        return a.size == b.size and ImageChops.difference(a.convert("RGBA"), b.convert("RGBA")).getbbox() is None
    if path.suffix == ".json":
        strip = lambda raw: {k: v for k, v in json.loads(raw).items() if k != "generatedAt"}  # noqa: E731
        try:
            return strip(old) == strip(new)
        except (ValueError, AttributeError):
            return False
    return False


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def dirty_files() -> set[str]:
    out = git("status", "--porcelain", "--untracked-files=no", "-z")
    return {entry[3:] for entry in out.split("\0") if entry}


# ---------------------------------------------------------------------------- steps
def step_external(log: Log, args) -> int:
    import fetch_external

    return fetch_external.main(["--offline"])


def step_tables(log: Log, args) -> int:
    import build_dataset

    return build_dataset.main([])


def step_figures(log: Log, args) -> int:
    import plot_data_quality

    return plot_data_quality.main([])


def step_notebook(log: Log, args) -> int:
    import nbformat
    from nbclient import NotebookClient

    results_root = INTERIM / "traffic_analysis"
    before = set(results_root.glob("*")) if results_root.exists() else set()
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    NotebookClient(notebook, timeout=1800, kernel_name="python3",
                   resources={"metadata": {"path": str(NOTEBOOK.parent)}}).execute()
    executed = INTERIM / "notebooks" / f"{NOTEBOOK.stem}.executed.ipynb"
    executed.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(notebook, executed)
    log(f"    executed notebook -> {executed.relative_to(ROOT)}")

    runs = sorted(set(results_root.glob("*")) - before)
    if len(runs) != 1:
        log(f"    expected one new results folder in {results_root.relative_to(ROOT)}, found {len(runs)}")
        return 1
    run = runs[0]
    for target in sorted(ANALYSIS_DIR.glob("*.csv")):
        source = run / target.name
        if not source.exists():
            log(f"    MISSING {target.name} in notebook output")
            return 1
        if same_content(target, target.read_bytes(), source.read_bytes()):
            log(f"    unchanged  {target.name}")
        else:
            shutil.copyfile(source, target)
            log(f"    UPDATED    {target.name}")
    if args.publish_figures:
        for name, figure in NOTEBOOK_FIGURES.items():
            shutil.copyfile(run / name, ROOT / "docs" / "figures" / figure)
            log(f"    figure     {name} -> docs/figures/{figure}")
    log(f"    notebook outputs in {run.relative_to(ROOT)}")
    return 0


def step_dashboard(log: Log, args) -> int:
    npm = shutil.which("npm")
    if not (DASHBOARD / "package.json").exists():
        log("    skipped: no dashboard/ in this checkout")
        return 0
    if npm is None:
        log("    skipped: npm not found (install Node.js to rebuild dashboard data)")
        return 0
    if not (DASHBOARD / "node_modules").exists():
        code = subprocess.run([npm, "ci"], cwd=DASHBOARD).returncode
        if code:
            return code
    code = subprocess.run([npm, "run", "data"], cwd=DASHBOARD).returncode
    check = ROOT / "scripts" / "check_dashboard_external.py"
    if code == 0 and check.exists():
        code = subprocess.run([sys.executable, str(check)], cwd=ROOT).returncode
    return code


def step_tests(log: Log, args) -> int:
    return subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT).returncode


def step_drift(log: Log, args) -> int:
    changed = sorted(dirty_files() - args.dirty_before)
    if not changed:
        log("    no tracked file changed")
        return 0
    restored, real = [], []
    for name in changed:
        path = ROOT / name
        if not path.exists():
            real.append(name)
            continue
        old = subprocess.run(["git", "show", f"HEAD:{name}"], cwd=ROOT, capture_output=True).stdout
        (restored if same_content(path, old, path.read_bytes()) else real).append(name)
    if restored:
        git("checkout", "--", *restored)
        for name in restored:
            log(f"    same content, restored committed bytes: {name}")
    for name in real:
        log(f"    CONTENT CHANGED: {name}")
    if real and not args.allow_changes:
        log("    ตัวเลขในไฟล์ที่ track ไว้เปลี่ยน ตรวจด้วย `git diff` ก่อน หรือรันด้วย --allow-changes ถ้าตั้งใจ")
        return 1
    return 0


RUNNERS = {
    "external": ("external data (offline cache)", step_external),
    "tables": ("gold tables", step_tables),
    "figures": ("data quality figures", step_figures),
    "notebook": ("data science notebook", step_notebook),
    "dashboard": ("dashboard data", step_dashboard),
    "tests": ("tests", step_tests),
    "drift": ("reproducibility check", step_drift),
}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument("--skip", nargs="*", default=[], choices=STEPS, help="steps to skip")
    p.add_argument("--allow-changes", action="store_true",
                   help="do not fail when tracked outputs change in content")
    p.add_argument("--publish-figures", action="store_true",
                   help="copy notebook charts over docs/figures/traffic_*.png")
    args = p.parse_args(argv)
    args.dirty_before = dirty_files()

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log = Log(INTERIM / "pipeline" / f"{run_id}.log")
    if args.dirty_before:
        log(f"note: {len(args.dirty_before)} tracked file(s) already modified; the drift check leaves them alone")
    names = [s for s in STEPS if s not in args.skip]
    started = time.time()
    for i, name in enumerate(names, 1):
        label, runner = RUNNERS[name]
        title = f"{i}/{len(names)} {label}"
        log(f"\n=== {title} " + "=" * max(4, 60 - len(title)))
        t0 = time.time()
        try:
            code = runner(log, args)
        except Exception as error:  # noqa: BLE001 - report and stop at the failing step
            log(f"    {type(error).__name__}: {error}")
            code = 1
        if code:
            log(f"FAILED at {title} (exit {code}) after {time.time() - started:.1f}s · log {log.path.relative_to(ROOT)}")
            return code or 1
        log(f"    ok in {time.time() - t0:.1f}s")
    log(f"\npipeline done in {time.time() - started:.1f}s · log {log.path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
