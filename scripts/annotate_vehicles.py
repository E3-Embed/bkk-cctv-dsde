"""Draw independent ground-truth vehicle boxes on every image in a saved pipeline run."""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bkkcctv.vision.evaluation import (check_source, file_sha256, inside_roi, open_labels,
                                       pixel_boxes, save_annotation, source_path)
from bkkcctv.vision.pipeline import VEHICLES, atomic_json

COLORS = {2: "#54d6ff", 3: "#ff80dc", 5: "#90ef90", 7: "#ffb65c"}


class Editor:
    def __init__(self, root, args):
        self.root, self.args = root, args
        self.manifest, self.labels = open_labels(args.run, args.labels)
        self.samples = self.labels["samples"]
        self.images_root = Path(self.manifest["images_root"])
        self.position = 0
        self.boxes, self.history = [], []
        self.selected, self.drag, self.image, self.photo = None, None, None, None
        self.dirty, self.zoom = False, 1.0
        self.class_var = tk.StringVar(value="car")
        self.mode = tk.StringVar(value="Draw")
        self.status = tk.StringVar(value="annotated")
        self.annotator = tk.StringVar(value="")
        self.notes = tk.StringVar(value="")
        self.info = tk.StringVar()
        self.counter = tk.StringVar()
        root.title("Bangkok CCTV - Vehicle ground truth")
        root.geometry("1320x900")
        bar = ttk.Frame(root, padding=6)
        bar.pack(fill="x")
        for label, action in [("Previous", lambda: self.navigate(-1)), ("Next", lambda: self.navigate(1)),
                              ("Next unlabeled", self.next_unlabeled), ("Save completed", self.save),
                              ("Undo", self.undo), ("Delete box", self.delete), ("Clear boxes", self.clear)]:
            ttk.Button(bar, text=label, command=action).pack(side="left", padx=2)
        ttk.Button(bar, text="Zoom +", command=lambda: self.change_zoom(1.25)).pack(side="left", padx=2)
        ttk.Button(bar, text="Zoom -", command=lambda: self.change_zoom(0.8)).pack(side="left", padx=2)
        ttk.Button(bar, text="Fit", command=self.fit).pack(side="left", padx=2)
        form = ttk.Frame(root, padding=6)
        form.pack(fill="x")
        ttk.Label(form, text="Class:").pack(side="left")
        self.class_combo = ttk.Combobox(form, textvariable=self.class_var, values=list(VEHICLES.values()),
                                        state="readonly", width=12)
        self.class_combo.pack(side="left", padx=4)
        ttk.Button(form, text="Apply class to selected", command=self.reclassify).pack(side="left")
        for name in ["Draw", "Edit"]:
            ttk.Radiobutton(form, text=name, variable=self.mode, value=name).pack(side="left", padx=6)
        ttk.Label(form, text="Status:").pack(side="left")
        ttk.Combobox(form, textvariable=self.status, values=["annotated", "unusable"],
                     state="readonly", width=12).pack(side="left", padx=4)
        ttk.Label(form, text="Annotator:").pack(side="left")
        ttk.Entry(form, textvariable=self.annotator, width=20).pack(side="left", padx=4)
        note_row = ttk.Frame(root, padding=6)
        note_row.pack(fill="x")
        ttk.Label(note_row, text="Notes:").pack(side="left")
        ttk.Entry(note_row, textvariable=self.notes).pack(side="left", fill="x", expand=True)
        ttk.Label(root, text="Draw: drag a rectangle | Edit: select box, drag corner to resize or inside to move | "
                  "On canvas: 1 car / 2 motorcycle / 3 bus / 4 truck; D draw, E edit, Delete | Ctrl+S save, Ctrl+Z undo",
                  padding=6).pack(fill="x")
        ttk.Label(root, textvariable=self.info, padding=6, wraplength=1250).pack(fill="x")
        ttk.Label(root, textvariable=self.counter, padding=6).pack(fill="x")
        body = ttk.Frame(root)
        body.pack(fill="both", expand=True)
        side = ttk.Frame(body, padding=4)
        side.pack(side="right", fill="y")
        ttk.Label(side, text="Human boxes (* = in ROI)").pack()
        self.box_list = tk.Listbox(side, width=26, exportselection=False)
        self.box_list.pack(fill="y", expand=True)
        self.box_list.bind("<<ListboxSelect>>", self.select_from_list)
        pane = ttk.Frame(body)
        pane.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(pane, background="#20252b", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scroll_y = ttk.Scrollbar(pane, orient="vertical", command=self.canvas.yview)
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x = ttk.Scrollbar(pane, orient="horizontal", command=self.canvas.xview)
        scroll_x.grid(row=1, column=0, sticky="ew")
        self.canvas.configure(xscrollcommand=scroll_x.set, yscrollcommand=scroll_y.set)
        pane.rowconfigure(0, weight=1)
        pane.columnconfigure(0, weight=1)
        self.canvas.bind("<Configure>", lambda event: self.redraw())
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.motion)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Delete>", lambda event: self.delete())
        self.canvas.bind("d", lambda event: self.mode.set("Draw"))
        self.canvas.bind("e", lambda event: self.mode.set("Edit"))
        for key, name in enumerate(VEHICLES.values(), 1):
            self.canvas.bind(str(key), lambda event, value=name: self.class_var.set(value))
        root.bind("<Control-s>", lambda event: self.save())
        root.bind("<Control-z>", lambda event: self.undo())
        for variable in [self.status, self.notes, self.annotator]:
            variable.trace_add("write", lambda *args: setattr(self, "dirty", True))
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.load_image()

    @property
    def row(self):
        return self.samples[self.position]

    def load_image(self):
        row = self.row
        saved = self.labels["images"].get(row["image_path"], {})
        self.boxes = deepcopy(saved.get("boxes", []))
        self.status.set(saved.get("status", "annotated"))
        self.notes.set(saved.get("notes", ""))
        if saved.get("annotator"):
            self.annotator.set(saved["annotator"])
        self.selected, self.drag, self.history = None, None, []
        self.image, self.photo, self.path = None, None, None
        self.error = ""
        try:
            self.path = source_path(self.images_root, row["image_path"])
            check_source(row, self.path)
            if saved and file_sha256(self.path) != saved["image_sha256"]:
                raise ValueError("Image changed since annotation")
            with Image.open(self.path) as source:
                self.image = source.convert("RGB")
        except (OSError, ValueError) as error:
            self.error = str(error)
        self.zoom, self.dirty = 1.0, False
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)
        self.redraw()

    def in_roi(self, box):
        roi = self.labels["rois"].get(str(self.row["camera_id"]))
        return bool(roi and self.image and inside_roi(pixel_boxes([box], self.image.width, self.image.height)[0],
                                                      roi["polygon"], self.image.width, self.image.height))

    def redraw(self, refresh_list=True):
        self.canvas.delete("all")
        if refresh_list:
            self.box_list.delete(0, "end")
        counts = {name: 0 for name in VEHICLES.values()}
        for i, box in enumerate(self.boxes):
            inside = self.in_roi(box)
            name = VEHICLES[box["class_id"]]
            if inside:
                counts[name] += 1
            if refresh_list:
                self.box_list.insert("end", f"{'*' if inside else ' '} {i+1}: {name}")
        if refresh_list and self.selected is not None and self.selected < len(self.boxes):
            self.box_list.selection_set(self.selected)
        self.counter.set("Human counts in ROI: " + " | ".join(f"{name}={n}" for name, n in counts.items()))
        self.info.set(f"Image {self.position+1}/{len(self.samples)} | Camera {self.row['camera_id']} | "
                      f"Completed {len(self.labels['images'])}/{len(self.samples)} | "
                      f"{'UNSAVED' if self.dirty else 'Saved' if self.row['image_path'] in self.labels['images'] else 'Not labeled'}\n"
                      f"{self.row['image_path']}")
        if self.image is None:
            self.canvas.create_text(20, 30, anchor="nw", text=self.error, fill="white", width=900)
            return
        width, height = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        scale = min(width/self.image.width, height/self.image.height) * self.zoom
        self.w, self.h = max(1, round(self.image.width*scale)), max(1, round(self.image.height*scale))
        self.ox, self.oy = max(0, (width-self.w)/2), max(0, (height-self.h)/2)
        self.canvas.configure(scrollregion=(0, 0, max(width, self.w), max(height, self.h)))
        if self.photo is None or self.photo.width() != self.w or self.photo.height() != self.h:
            self.photo = ImageTk.PhotoImage(self.image.resize((self.w, self.h), Image.Resampling.LANCZOS), master=self.root)
        self.canvas.create_image(self.ox, self.oy, anchor="nw", image=self.photo)
        roi = self.labels["rois"].get(str(self.row["camera_id"]))
        if roi:
            points = [(self.ox+x*(self.image.width-1)/self.image.width*self.w,
                       self.oy+y*(self.image.height-1)/self.image.height*self.h) for x, y in roi["polygon"]]
            self.canvas.create_line(*[v for p in points+points[:1] for v in p], fill="yellow", width=2)
        for i, box in enumerate(self.boxes):
            x1, y1, x2, y2 = self.display_box(box["xyxy"])
            color = COLORS[box["class_id"]]
            self.canvas.create_rectangle(x1, y1, x2, y2, outline=color,
                                         width=3 if i == self.selected else 2,
                                         dash=() if self.in_roi(box) else (4, 3))
            self.canvas.create_text(x1+3, y1+3, text=f"{i+1} {VEHICLES[box['class_id']]}",
                                    fill=color, anchor="nw", font=("Arial", 11, "bold"))
            if i == self.selected:
                for x, y in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]:
                    self.canvas.create_rectangle(x-4, y-4, x+4, y+4, fill="white", outline=color)

    def display_box(self, box):
        return [self.ox+box[0]*self.w, self.oy+box[1]*self.h,
                self.ox+box[2]*self.w, self.oy+box[3]*self.h]

    def coordinates(self, event):
        return ((self.canvas.canvasx(event.x)-self.ox)/self.w,
                (self.canvas.canvasy(event.y)-self.oy)/self.h)

    def checkpoint(self):
        self.history.append(deepcopy(self.boxes))
        self.dirty = True

    def press(self, event):
        if self.image is None:
            return
        self.canvas.focus_set()
        x, y = self.coordinates(event)
        if not (0 <= x <= 1 and 0 <= y <= 1):
            return
        if self.mode.get() == "Draw":
            self.drag = {"mode": "draw", "start": (x, y), "current": (x, y)}
            return
        if self.selected is not None:
            box = self.boxes[self.selected]["xyxy"]
            corners = [(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])]
            for corner, (px, py) in enumerate(corners):
                if ((x-px)*self.w)**2 + ((y-py)*self.h)**2 <= 100:
                    self.checkpoint()
                    self.drag = {"mode": "resize", "corner": corner, "original": box.copy()}
                    return
        self.selected = next((i for i in reversed(range(len(self.boxes)))
                              if self.boxes[i]["xyxy"][0] <= x <= self.boxes[i]["xyxy"][2]
                              and self.boxes[i]["xyxy"][1] <= y <= self.boxes[i]["xyxy"][3]), None)
        if self.selected is not None:
            self.checkpoint()
            self.drag = {"mode": "move", "start": (x, y), "original": self.boxes[self.selected]["xyxy"].copy()}
        self.redraw()

    def motion(self, event):
        if not self.drag:
            return
        x, y = [min(1, max(0, v)) for v in self.coordinates(event)]
        mode = self.drag["mode"]
        if mode == "draw":
            self.drag["current"] = (x, y)
            self.canvas.delete("draft")
            start = self.drag["start"]
            self.canvas.create_rectangle(*self.display_box([*start, x, y]), outline="white", width=2, tags="draft")
            return
        box = self.drag["original"].copy()
        if mode == "move":
            dx = min(1-box[2], max(-box[0], x-self.drag["start"][0]))
            dy = min(1-box[3], max(-box[1], y-self.drag["start"][1]))
            box = [box[0]+dx, box[1]+dy, box[2]+dx, box[3]+dy]
        else:
            horizontal, vertical = [(0, 1), (2, 1), (2, 3), (0, 3)][self.drag["corner"]]
            box[horizontal], box[vertical] = x, y
            box = [min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3])]
        if box[2] > box[0] and box[3] > box[1]:
            self.boxes[self.selected]["xyxy"] = box
        self.redraw()

    def release(self, event):
        if self.drag and self.drag["mode"] == "draw":
            x, y = [min(1, max(0, v)) for v in self.coordinates(event)]
            sx, sy = self.drag["start"]
            if abs(x-sx)*self.image.width >= 1 and abs(y-sy)*self.image.height >= 1:
                self.checkpoint()
                cls = next(key for key, name in VEHICLES.items() if name == self.class_var.get())
                self.boxes.append({"class_id": cls, "xyxy": [min(x, sx), min(y, sy), max(x, sx), max(y, sy)]})
                self.selected = len(self.boxes)-1
        self.drag = None
        self.redraw()

    def select_from_list(self, event=None):
        selected = self.box_list.curselection()
        if selected:
            self.selected = selected[0]
            self.mode.set("Edit")
            self.class_var.set(VEHICLES[self.boxes[self.selected]["class_id"]])
            # Avoid rebuilding the list from its own selection event.
            self.redraw(refresh_list=False)
            self.canvas.focus_set()

    def reclassify(self):
        if self.selected is not None:
            self.checkpoint()
            self.boxes[self.selected]["class_id"] = next(key for key, name in VEHICLES.items() if name == self.class_var.get())
            self.redraw()

    def delete(self):
        if self.selected is not None:
            self.checkpoint()
            self.boxes.pop(self.selected)
            self.selected = None
            self.redraw()

    def clear(self):
        if self.boxes and messagebox.askyesno("Clear boxes", "Remove all human boxes on this image?"):
            self.checkpoint()
            self.boxes = []
            self.selected = None
            self.redraw()

    def undo(self):
        if self.history:
            self.boxes = self.history.pop()
            self.selected, self.drag = None, None
            self.dirty = True
            self.redraw()

    def change_zoom(self, factor):
        self.zoom = min(8, max(0.5, self.zoom*factor))
        self.redraw()

    def fit(self):
        self.zoom = 1
        self.redraw()

    def save(self):
        try:
            if self.path is None or (self.image is None and self.status.get() != "unusable"):
                raise ValueError("Cannot label an unavailable/changed source image; fix the source first.")
            if self.status.get() == "annotated" and not self.boxes:
                if not messagebox.askyesno("Zero vehicles", "Confirm this image was reviewed and has zero visible vehicles?"):
                    return False
            if self.status.get() == "unusable" and self.boxes:
                if not messagebox.askyesno("Unusable image", "Save as unusable and discard the boxes?"):
                    return False
            width = self.image.width if self.image else int(self.row.get("width") or 0)
            height = self.image.height if self.image else int(self.row.get("height") or 0)
            self.labels = save_annotation(self.labels, self.args.labels, self.row, self.path,
                                          width, height, deepcopy(self.boxes),
                                          self.status.get(), self.annotator.get(), self.notes.get())
            self.boxes = deepcopy(self.labels["images"][self.row["image_path"]]["boxes"])
            self.selected, self.drag = None, None
            self.dirty = False
            self.redraw()
            return True
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot save annotation", str(error))
            return False

    def confirm_leave(self):
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel("Unsaved annotation", "Save this image before leaving?")
        return self.save() if answer is True else answer is False

    def navigate(self, offset):
        target = self.position + offset
        if 0 <= target < len(self.samples) and self.confirm_leave():
            self.position = target
            self.load_image()

    def next_unlabeled(self):
        if not self.confirm_leave():
            return
        for delta in range(1, len(self.samples)+1):
            target = (self.position+delta) % len(self.samples)
            if self.samples[target]["image_path"] not in self.labels["images"]:
                self.position = target
                self.load_image()
                return
        messagebox.showinfo("Complete", "Every image has a saved annotation or unusable decision.")

    def close(self):
        if self.confirm_leave():
            self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "data/interim/cv/yolo_motorcycle015")
    parser.add_argument("--labels", type=Path, help="Defaults to data/annotations/eval_<run-folder>.json")
    parser.add_argument("--prepare-only", action="store_true", help="Save the sample manifest without opening a window")
    args = parser.parse_args()
    args.labels = args.labels or ROOT / "data/annotations" / f"eval_{args.run.name}.json"
    try:
        if args.prepare_only:
            _, labels = open_labels(args.run, args.labels)
            args.labels.parent.mkdir(parents=True, exist_ok=True)
            atomic_json(args.labels, labels)
            print(f"Prepared {len(labels['samples'])} images; {len(labels['images'])} labeled: {args.labels}")
            return
        root = tk.Tk()
        try:
            Editor(root, args)
        except Exception:
            root.destroy()
            raise
        root.mainloop()
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
