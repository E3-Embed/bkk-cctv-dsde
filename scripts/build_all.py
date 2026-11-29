"""รัน pipeline ทั้งหมดตามลำดับ ด้วยคำสั่งเดียว (one command, one order).

    python scripts/build_all.py            # ทุกขั้น
    python scripts/build_all.py --no-figures
    make data                              # เทียบเท่า

Steps, in the only order that is correct:

1. ``build_quality.py``   FiftyOne export -> data/processed/image_quality.csv.gz (validated)
2. ``build_dataset.py``   quality file + external tables -> images / camera_hour / cameras
3. ``plot_data_quality.py``  gold tables -> docs/figures/*.png (needs matplotlib)

Every step validates before it writes, and the run stops at the first failure — a stale
quality file or a broken join can never silently reach the parquet files.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import build_dataset            # noqa: E402
import build_quality            # noqa: E402
import plot_data_quality        # noqa: E402

STEPS = {
    "quality": ("1/3 quality", build_quality.main),
    "tables": ("2/3 gold tables", build_dataset.main),
    "figures": ("3/3 figures", plot_data_quality.main),
}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--no-figures", action="store_true", help="skip step 3 (needs matplotlib)")
    args = p.parse_args(argv)

    names = ["quality", "tables", "figures"] if not args.no_figures else ["quality", "tables"]
    started = time.time()
    for name in names:
        label, func = STEPS[name]
        print(f"\n=== {label} " + "=" * (60 - len(label)))
        t0 = time.time()
        code = func([])
        if code:
            print(f"FAILED at {label} (exit {code}) after {time.time() - started:.1f}s")
            return code
        print(f"    ok in {time.time() - t0:.1f}s")
    print(f"\nall steps done in {time.time() - started:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
