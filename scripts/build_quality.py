"""ตรึงผลตรวจคุณภาพภาพ -> data/processed/image_quality.csv.gz (เล็ก, commit ได้).

    python scripts/build_quality.py
    python scripts/build_quality.py --source data/interim/clean_metadata.csv

The input is the FiftyOne export of the image-quality review (``clean_metadata.csv``). It is
56 MB and never committed; this step keeps only the booleans that carry information, keyed on
``image_path``, so the gold tables can be rebuilt offline without the JPEGs.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bkkcctv.etl import clean, quality                       # noqa: E402
from bkkcctv.etl.config import QUALITY_CSV, QUALITY_SOURCE  # noqa: E402

LEGACY_SOURCE = ROOT / "clean_metadata.csv"                 # old location, pre-move


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--source", type=Path, default=None,
                   help=f"FiftyOne export (default: {QUALITY_SOURCE}, else {LEGACY_SOURCE.name})")
    p.add_argument("--out", type=Path, default=QUALITY_CSV)
    args = p.parse_args(argv)

    source = args.source or (QUALITY_SOURCE if QUALITY_SOURCE.exists() else LEGACY_SOURCE)
    if not source.exists():
        print(f"quality export not found: {source}", file=sys.stderr)
        return 1

    images = clean.read_external()
    table = quality.build(source, images)          # validates keys, counts and definitions
    out = quality.save(table, args.out)

    print(f"quality: {source.name} -> {out} ({out.stat().st_size / 1024:.0f} KB, "
          f"{len(table):,} rows x {table.shape[1]} cols)")
    for key, value in quality.summarise(table).items():
        print(f"  {key:22s} {value:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
