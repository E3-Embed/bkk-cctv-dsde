"""Build a local HTML contact sheet from a pipeline's review queue."""
import argparse
import base64
import html
from io import BytesIO
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def build_preview(output, limit=50):
    import pandas as pd
    from PIL import Image, ImageDraw
    from bkkcctv.vision.quality import read_image, improve

    manifest = json.loads((output / "run.json").read_text(encoding="utf-8"))
    queue = pd.read_csv(output / "review_queue.csv", dtype=str, keep_default_na=False).head(limit)
    selected = set(queue.image_path)
    detections = {path: [] for path in selected}
    with (output / "detections.jsonl").open(encoding="utf-8") as file:
        for line in file:
            item = json.loads(line)
            if item["image_path"] in selected:
                detections[item["image_path"]].append(item)
    cards = []
    for _, row in queue.iterrows():
        caption = html.escape(f"Camera {row.camera_id} | {row.captured_at} | {row.image_path}")
        detail = html.escape(f"{row.review_reason} | predicted vehicles={row.n_vehicle or 'null'}")
        try:
            path = (Path(manifest["images_root"]) / row.image_path).resolve()
            if not path.is_relative_to(Path(manifest["images_root"]).resolve()):
                raise ValueError("Image path outside root")
            original = read_image(path)
            variants = [("Original + detections", original)]
            if row.preprocess_method != "none":
                settings = manifest["settings"]
                variants.append((row.preprocess_method, improve(original, row.preprocess_method,
                                                                settings["gamma"], settings["clip_limit"])))
            pictures = []
            for label, pixels in variants:
                image = Image.fromarray(pixels[:, :, ::-1])
                draw = ImageDraw.Draw(image)
                roi = manifest["rois"].get(row.camera_id)
                if roi:
                    points = [(x*(image.width-1), y*(image.height-1)) for x, y in roi["polygon"]]
                    draw.line(points + points[:1], fill="yellow", width=2)
                for box in detections[row.image_path]:
                    color = "lime" if box["inside_roi"] else "gray"
                    draw.rectangle(box["xyxy"], outline=color, width=2)
                    draw.text(tuple(box["xyxy"][:2]), f"{box['class_name']} {box['confidence']:.2f}", fill=color)
                image.thumbnail((720, 480))
                buffer = BytesIO()
                image.save(buffer, format="JPEG", quality=85)
                encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
                pictures.append(f'<figure><figcaption>{html.escape(label)}</figcaption>'
                                f'<img alt="{html.escape(label)}" src="data:image/jpeg;base64,{encoded}"></figure>')
            body = "".join(pictures)
        except (OSError, ValueError) as error:
            body = f"<p>{html.escape(str(error))}</p>"
        cards.append(f"<article><h2>{caption}</h2><p>{detail}</p><div>{body}</div></article>")
    page = ('<!doctype html><html lang="en"><meta charset="utf-8"><title>CCTV review preview</title>'
            '<style>body{font:16px system-ui;max-width:1500px;margin:24px auto;background:#eee;padding:16px}'
            'article{background:white;padding:16px;margin:20px 0}h2{font-size:16px;overflow-wrap:anywhere}'
            'article>div{display:flex;flex-wrap:wrap}figure{margin:8px}img{max-width:100%;height:auto}</style>'
            '<h1>CCTV review preview</h1><p>Green boxes: counted. Gray: outside ROI. Yellow: ROI. '
            'Edit reviews.csv to record decisions; this preview does not save edits. '
            'A blank count means unavailable, not zero.</p>' + "".join(cards) + '</html>')
    destination = output / "review.html"
    destination.write_text(page, encoding="utf-8")
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Pipeline output folder")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    print(build_preview(args.out, args.limit))


if __name__ == "__main__":
    main()
