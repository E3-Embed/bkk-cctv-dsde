"""ตรวจตัวเลขข้อมูลภายนอกบน dashboard เทียบกับการคำนวณซ้ำด้วย pandas

อ่าน dashboard/src/data/dashboard.json (สร้างด้วย `npm run data` ใน dashboard/)
แล้วคำนวณค่าเดียวกันจาก CSV ใน repo:

- Spearman ρ ระหว่างจำนวนรถเฉลี่ยต่อภาพกับ PM2.5 ต่อกล้อง (ชั่วโมงที่มีทั้งสองค่า, n ≥ 30)
- ค่ากลางของ ρ และจำนวนกล้องที่ ρ > 0
- จำนวนเรื่อง Traffy Fondue ในรัศมี 500 ม. ทั้งสัปดาห์ (ทั้งหมด / หมวดจราจร)
- ค่าเฉลี่ยรายชั่วโมงของวันระดับเมือง (รถ และ PM2.5)

รัน: python scripts/check_dashboard_external.py
คืนค่า exit code 1 ถ้ามีค่าใดไม่ตรง
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CV = ROOT / "data/processed/yolo26s_finetuned_gpu/camera_hour_cv.csv"
EXT = ROOT / "data/external/camera_hour_external.csv"
DASH = ROOT / "dashboard/src/data/dashboard.json"
MIN_HOURS = 30
SPOT_CHECK = (395, 136)


def expected() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    cv = pd.read_csv(CV, encoding="utf-8-sig", parse_dates=["time"])
    ext = pd.read_csv(EXT, parse_dates=["time"])
    cols = ["camera_id", "time", "pm2_5", "traffy_week_all_500m", "traffy_week_traffic_500m"]
    joined = cv.merge(ext[cols], on=["camera_id", "time"], how="left", validate="one_to_one")

    both = joined.dropna(subset=["mean_n_vehicle", "pm2_5"])
    per_camera = both.groupby("camera_id").apply(
        lambda d: pd.Series(
            {
                "n": len(d),
                "rho": d["mean_n_vehicle"].corr(d["pm2_5"], method="spearman")
                if len(d) >= MIN_HOURS
                else float("nan"),
            }
        ),
        include_groups=False,
    )
    traffy = ext.groupby("camera_id")[["traffy_week_all_500m", "traffy_week_traffic_500m"]].agg(
        ["min", "max"]
    )
    # Traffy เป็นยอดทั้งสัปดาห์: ต้องเป็นค่าเดียวทุกชั่วโมงของกล้อง
    for col in ("traffy_week_all_500m", "traffy_week_traffic_500m"):
        assert (traffy[(col, "min")] == traffy[(col, "max")]).all(), f"{col} ไม่คงที่ภายในกล้อง"
    traffy = traffy.xs("min", axis=1, level=1)

    hourly = joined.assign(hour=joined["time"].dt.hour).groupby("hour")[["mean_n_vehicle", "pm2_5"]].mean()
    rho = per_camera["rho"].dropna()
    summary = {
        "unmatched": int(joined["pm2_5"].isna().sum()),
        "median": float(rho.median()),
        "positive": int((rho > 0).sum()),
        "cameras": int(rho.size),
    }
    return per_camera.join(traffy), hourly, summary


def main() -> int:
    if not DASH.exists():
        print(f"ไม่พบ {DASH.relative_to(ROOT)} — รัน `npm run data` ใน dashboard/ ก่อน")
        return 1
    dash = json.loads(DASH.read_text(encoding="utf-8"))
    per_camera, hourly, summary = expected()
    cams = {c["id"]: c for c in dash["cameras"]}
    ext = dash["external"]
    failures: list[str] = []

    def check(label: str, got, want, tol: float = 0.0) -> None:
        ok = (got is None and pd.isna(want)) or (got is not None and abs(float(got) - float(want)) <= tol)
        print(f"{'ok ' if ok else 'BAD'} {label}: dashboard={got} pandas={want if not isinstance(want, float) else round(want, 4)}")
        if not ok:
            failures.append(label)

    check("join ไม่พบคู่", summary["unmatched"], 0)
    check("ค่ากลาง ρ", ext["rho"]["median"], summary["median"], 5e-4)
    check("จำนวนกล้อง ρ > 0", ext["rho"]["positive"], summary["positive"])
    check("จำนวนกล้องที่มี ρ", ext["rho"]["cameras"], summary["cameras"])
    for cid in SPOT_CHECK:
        row = per_camera.loc[cid]
        check(f"กล้อง {cid} ρ", cams[cid]["pmRho"], row["rho"], 5e-4)
        check(f"กล้อง {cid} ชั่วโมงที่ใช้", cams[cid]["pmHours"], row["n"])
        check(f"กล้อง {cid} Traffy ทั้งหมด", cams[cid]["traffyAll"], row["traffy_week_all_500m"])
        check(f"กล้อง {cid} Traffy จราจร", cams[cid]["traffyTraffic"], row["traffy_week_traffic_500m"])

    # ทุกกล้องและทุกชั่วโมง (ไม่พิมพ์ทีละแถว)
    bad_rho = [
        cid
        for cid, row in per_camera.iterrows()
        if not (
            (pd.isna(row["rho"]) and cams[cid]["pmRho"] is None)
            or abs(cams[cid]["pmRho"] - row["rho"]) <= 5e-4
        )
        or cams[cid]["traffyAll"] != row["traffy_week_all_500m"]
        or cams[cid]["traffyTraffic"] != row["traffy_week_traffic_500m"]
    ]
    check("กล้องที่ ρ/Traffy ไม่ตรง (ทั้ง 99 กล้อง)", len(bad_rho), 0)
    bad_hours = [
        h["hour"]
        for h in ext["hourly"]
        if abs(h["vehicles"] - hourly.loc[h["hour"], "mean_n_vehicle"]) > 5e-3
        or abs(h["pm25"] - hourly.loc[h["hour"], "pm2_5"]) > 5e-3
    ]
    check("ชั่วโมงที่ค่าเฉลี่ยเมืองไม่ตรง (06–21)", len(bad_hours), 0)

    if failures:
        print(f"\nไม่ผ่าน {len(failures)} รายการ: {', '.join(failures)}")
        return 1
    print("\nผ่านทั้งหมด")
    return 0


if __name__ == "__main__":
    sys.exit(main())
