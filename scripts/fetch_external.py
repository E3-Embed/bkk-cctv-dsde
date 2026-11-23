"""Fetch all external data for the CCTV project.

    python scripts/fetch_external.py                       # default window
    python scripts/fetch_external.py --start 2026-08-25 --end 2026-08-31
    python scripts/fetch_external.py --offline             # rebuild tables from data/raw only

Default window = the image capture period (file names in cctv_images.zip run from
2026-08-25 06:00 to 2026-08-31 21:01, one image about every 10 minutes per camera).
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bkkcctv.external.pipeline import Config, run  # noqa: E402

DEFAULT_START = date(2026, 8, 25)
DEFAULT_END = date(2026, 8, 31)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--cameras", type=Path, default=ROOT / "data/raw/cctv_info.csv")
    p.add_argument("--out", type=Path, default=ROOT / "data/external")
    p.add_argument("--raw", type=Path, default=ROOT / "data/raw/external")
    p.add_argument("--start", type=date.fromisoformat, default=DEFAULT_START)
    p.add_argument("--end", type=date.fromisoformat, default=DEFAULT_END)
    p.add_argument("--images-index", type=Path, default=ROOT / "data/raw/image_index.csv.gz",
                   help="from scripts/index_images.py; skipped if missing")
    p.add_argument("--offline", action="store_true", help="use cached raw responses only")
    a = p.parse_args(argv)
    if a.end < a.start:
        p.error("--end is before --start")
    run(Config(a.cameras, a.out, a.raw, a.start, a.end, a.offline, a.images_index))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
