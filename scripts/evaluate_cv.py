"""Evaluate saved raw pipeline predictions against independently drawn vehicle boxes."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bkkcctv.vision.evaluation import evaluate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "data/interim/cv/yolo_motorcycle015")
    parser.add_argument("--labels", type=Path, default=ROOT / "data/annotations/eval_yolo_motorcycle015.json")
    parser.add_argument("--out", type=Path, help="Defaults to <run>/evaluation")
    parser.add_argument("--iou", type=float, default=0.5)
    args = parser.parse_args()
    try:
        summary = evaluate(args.run, args.labels, args.out or args.run / "evaluation", args.iou)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
