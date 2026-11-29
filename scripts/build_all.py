"""รัน pipeline ทั้งหมดตามลำดับ ด้วยคำสั่งเดียว (one command, one order).

    python scripts/build_all.py            # use committed quality labels
    python scripts/build_all.py --no-figures
    python scripts/build_all.py --rebuild-quality  # requires the local FiftyOne export
    make data                              # เทียบเท่า

Steps, in the only order that is correct:

1. ``build_quality.py``   regenerate frozen labels only with --rebuild-quality
2. ``build_dataset.py``   quality file + external tables -> images / camera_hour / cameras
3. ``plot_data_quality.py``  gold tables -> docs/figures/*.png (needs matplotlib)

The table build validates the frozen labels against the source images before writing.
The run stops at the first failure.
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
    "quality": ("quality", build_quality.main),
    "tables": ("gold tables", build_dataset.main),
    "figures": ("figures", plot_data_quality.main),
}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--no-figures", action="store_true", help="skip figures (needs matplotlib)")
    p.add_argument("--rebuild-quality", action="store_true",
                   help="regenerate frozen labels from the local FiftyOne export")
    args = p.parse_args(argv)

    names = (["quality"] if args.rebuild_quality else []) + ["tables"]
    if not args.no_figures:
        names.append("figures")
    started = time.time()
    for step, name in enumerate(names, 1):
        label, func = STEPS[name]
        label = f"{step}/{len(names)} {label}"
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
