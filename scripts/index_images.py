"""Index the images in cctv_images/ (from cctv_images.zip) -> data/raw/image_index.csv.gz

    python scripts/index_images.py --images ~/Downloads/cctv_images
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bkkcctv.external.images import index_folder  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--images", type=Path, required=True, help="unzipped cctv_images folder")
    p.add_argument("--out", type=Path, default=ROOT / "data/raw/image_index.csv.gz")
    a = p.parse_args(argv)
    df = index_folder(a.images)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False, encoding="utf-8")
    print(f"{len(df):,} images, {df['camera_id'].nunique()} cameras, "
          f"{int(df['is_blank'].sum())} blank -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
