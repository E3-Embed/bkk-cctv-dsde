"""Draw one road ROI per camera. Run with --help for image/output options."""
from __future__ import annotations

import argparse
import csv
import gzip
import json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

ROOT = Path(__file__).resolve().parents[1]


def load_images(index: Path) -> dict[str, list[str]]:
    cameras: dict[str, list[str]] = {}
    opener = gzip.open if index.suffix == ".gz" else open
    with opener(index, "rt", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if row.get("is_blank", "").lower() in {"true", "1"}:
                continue
            cameras.setdefault(row["camera_id"], []).append(row["image_path"])
    return {key: sorted(paths) for key, paths in sorted(cameras.items(), key=lambda x: int(x[0]))}


def validate_polygon(points):
    if len(points) < 3:
        raise ValueError("Add at least 3 points before saving.")
    if any(not (0 <= x <= 1 and 0 <= y <= 1) for x, y in points):
        raise ValueError("All points must be inside the image.")
    if len(set(map(tuple, points))) != len(points):
        raise ValueError("Remove duplicate points.")
    area = sum(x * points[(i + 1) % len(points)][1] - points[(i + 1) % len(points)][0] * y
               for i, (x, y) in enumerate(points))
    if abs(area) < 1e-8:
        raise ValueError("The polygon must enclose an area.")

    def cross(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])

    def on_segment(a, b, p):
        return (abs(cross(a, b, p)) < 1e-12
                and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
                and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))

    for i, a in enumerate(points):
        b = points[(i+1) % len(points)]
        for j in range(i+1, len(points)):
            if j == i+1 or (i == 0 and j == len(points)-1):
                continue  # Adjacent edges share a vertex by design.
            c, d = points[j], points[(j+1) % len(points)]
            intersects = (cross(a, b, c)*cross(a, b, d) < 0
                          and cross(c, d, a)*cross(c, d, b) < 0)
            if intersects or any((on_segment(a, b, c), on_segment(a, b, d),
                                  on_segment(c, d, a), on_segment(c, d, b))):
                raise ValueError("Polygon edges cross or touch. Move points or use Undo.")


def save_rois(path: Path, records: dict):
    """Replace atomically so an interrupted write leaves the previous file intact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps({"version": 1, "coordinate_system": "normalized_xy",
                                     "cameras": records}, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


class Editor:
    def __init__(self, root, args):
        from PIL import Image, ImageTk

        self.Image, self.ImageTk = Image, ImageTk
        self.root, self.args = root, args
        self.cameras = load_images(args.index)
        if not self.cameras:
            raise ValueError("No usable images in the index.")
        if args.out.exists():
            saved = json.loads(args.out.read_text(encoding="utf-8"))
            if saved.get("version") != 1 or saved.get("coordinate_system") != "normalized_xy":
                raise ValueError("Unsupported ROI file format; choose another --out path.")
            self.records = saved["cameras"]
            for record in self.records.values():
                validate_polygon(record["polygon"])
        else:
            self.records = {}
        self.camera = None
        self.points, self.history = [], []
        self.image = None
        self.dirty = False
        self.drag = None
        root.title("Bangkok CCTV - Road ROI Editor")
        root.geometry("1200x820")
        bar = ttk.Frame(root, padding=8)
        bar.pack(fill="x")
        ttk.Label(bar, text="Camera:").pack(side="left")
        self.camera_var = tk.StringVar()
        self.combo = ttk.Combobox(bar, textvariable=self.camera_var, values=list(self.cameras),
                                  state="readonly", width=12)
        self.combo.pack(side="left", padx=6)
        self.combo.bind("<<ComboboxSelected>>", self.select_camera)
        for label, command in [("Previous camera", lambda: self.step_camera(-1)),
                               ("Next camera", lambda: self.step_camera(1)),
                               ("Previous image", lambda: self.step_image(-1)),
                               ("Next image", lambda: self.step_image(1)),
                               ("Undo", self.undo), ("Clear", self.clear), ("Save ROI", self.save)]:
            ttk.Button(bar, text=label, command=command).pack(side="left", padx=2)
        ttk.Label(root, text="Click: add point | Drag point: move | Right-click / Ctrl+Z: undo | Ctrl+S: save"
                  " | Draw points around the road in order; do not cross edges.", padding=6).pack(fill="x")
        self.info = tk.StringVar()
        ttk.Label(root, textvariable=self.info, padding=6, wraplength=1150).pack(fill="x")
        self.canvas = tk.Canvas(root, background="#20252b", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<B1-Motion>", self.move)
        self.canvas.bind("<ButtonRelease-1>", lambda e: setattr(self, "drag", None))
        self.canvas.bind("<Button-3>", lambda e: self.undo())
        root.bind("<Control-z>", lambda e: self.undo())
        root.bind("<Control-s>", lambda e: self.save())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.open_camera(next(iter(self.cameras)))

    def confirm_leave(self):
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel("Unsaved ROI", "Save the current ROI before leaving?")
        return self.save() if answer is True else answer is False

    def select_camera(self, event=None):
        target = self.camera_var.get()
        if target != self.camera and self.confirm_leave():
            self.open_camera(target)
        else:
            self.camera_var.set(self.camera)

    def step_camera(self, offset):
        keys = list(self.cameras)
        position = keys.index(self.camera) + offset
        if 0 <= position < len(keys):
            self.camera_var.set(keys[position])
            self.select_camera()

    def open_camera(self, camera):
        self.camera = camera
        self.camera_var.set(camera)
        record = self.records.get(camera, {})
        self.points = [tuple(point) for point in record.get("polygon", [])]
        self.history = []
        self.dirty = False
        paths = self.cameras[camera]
        source = record.get("image_path")
        # Start near noon when available; every indexed image remains accessible.
        self.position = paths.index(source) if source in paths else next(
            (i for i, path in enumerate(paths) if Path(path).stem.rsplit("_", 1)[-1].startswith("12")), 0)
        self.load_image()

    def step_image(self, offset):
        position = self.position + offset
        if 0 <= position < len(self.cameras[self.camera]):
            self.position = position
            self.load_image()

    def load_image(self):
        self.image = None
        self.error = ""
        path = self.args.images / self.cameras[self.camera][self.position]
        try:
            with self.Image.open(path) as source:
                self.image = source.convert("RGB")
        except (OSError, ValueError) as error:
            self.error = f"Cannot open image: {error}. Try Next image."
        self.redraw()

    def redraw(self):
        self.canvas.delete("all")
        self.info.set(f"Camera {self.camera} | Image {self.position + 1}/{len(self.cameras[self.camera])} | "
                      f"Saved {len(set(self.records) & set(self.cameras))}/{len(self.cameras)} | "
                      f"{'UNSAVED' if self.dirty else 'Saved ROI' if self.camera in self.records else 'No ROI'}\n"
                      f"{self.cameras[self.camera][self.position]}")
        if self.image is None:
            self.canvas.create_text(25, 30, anchor="nw", fill="white", text=self.error, width=900)
            return
        width, height = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        scale = min(width / self.image.width, height / self.image.height)
        self.w, self.h = max(1, round(self.image.width * scale)), max(1, round(self.image.height * scale))
        self.ox, self.oy = (width - self.w) / 2, (height - self.h) / 2
        self.photo = self.ImageTk.PhotoImage(self.image.resize((self.w, self.h), self.Image.Resampling.LANCZOS))
        self.canvas.create_image(self.ox, self.oy, anchor="nw", image=self.photo)
        xy = [(self.ox + x * self.w, self.oy + y * self.h) for x, y in self.points]
        if len(xy) >= 3:
            self.canvas.create_polygon(*[v for p in xy for v in p], fill="#00dd88", stipple="gray25",
                                       outline="#00ff99", width=3)
        elif len(xy) == 2:
            self.canvas.create_line(*xy[0], *xy[1], fill="#00ff99", width=3)
        for i, (x, y) in enumerate(xy):
            self.canvas.create_oval(x-5, y-5, x+5, y+5, fill="#ffee55", outline="black")
            self.canvas.create_text(x+12, y-12, text=str(i+1), fill="#ffee55", font=("Arial", 12, "bold"))

    def checkpoint(self):
        self.history.append(self.points.copy())
        self.dirty = True

    def click(self, event):
        if self.image is None:
            return
        x, y = (event.x-self.ox)/self.w, (event.y-self.oy)/self.h
        if not (0 <= x <= 1 and 0 <= y <= 1):
            return
        self.checkpoint()
        self.drag = next((i for i, (px, py) in enumerate(self.points)
                          if ((px-x)*self.w)**2 + ((py-y)*self.h)**2 <= 100), None)
        if self.drag is None:
            self.points.append((x, y))
        self.redraw()

    def move(self, event):
        if self.drag is not None and self.image is not None:
            self.points[self.drag] = (min(1, max(0, (event.x-self.ox)/self.w)),
                                      min(1, max(0, (event.y-self.oy)/self.h)))
            self.redraw()

    def undo(self):
        if self.history:
            self.points = self.history.pop()
            self.drag = None
            self.dirty = True
            self.redraw()

    def clear(self):
        if self.points:
            self.checkpoint()
            self.points = []
            self.redraw()

    def save(self):
        try:
            if self.image is None:
                raise ValueError("Open a readable image before saving.")
            validate_polygon(self.points)
            records = dict(self.records)
            records[self.camera] = {"roi_id": "road_roi",
                                    "image_path": self.cameras[self.camera][self.position],
                                    "image_width": self.image.width, "image_height": self.image.height,
                                    "polygon": [list(p) for p in self.points]}
            save_rois(self.args.out, records)
            self.records, self.dirty = records, False
            self.redraw()
            return True
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot save ROI", str(error))
            return False

    def close(self):
        if self.confirm_leave():
            self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=ROOT.parent / "Datasets/CCTV/cctv_images")
    parser.add_argument("--index", type=Path, default=ROOT / "data/raw/image_index.csv.gz")
    parser.add_argument("--out", type=Path, default=ROOT / "data/annotations/camera_rois.json")
    args = parser.parse_args()
    if not args.images.is_dir():
        parser.error("Image folder does not exist. Supply --images PATH.")
    try:
        import PIL  # noqa: F401
    except ImportError:
        parser.error("Install the image dependency: python -m pip install -r requirements-cv.txt")
    root = tk.Tk()
    try:
        Editor(root, args)
    except (OSError, ValueError, KeyError, TypeError) as error:
        root.destroy()
        parser.error(str(error))
    root.mainloop()


if __name__ == "__main__":
    main()
