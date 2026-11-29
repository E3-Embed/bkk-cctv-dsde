"""สร้างหน้า HTML สำหรับตรวจ 45 รายการใน review_shortlist.csv ด้วยตา (click-through review page).

    python scripts/make_review_page.py                    # all 45
    python scripts/make_review_page.py --only label_check  # just the 10 broken frames
    start data/interim/review/review.html                 # or double-click the file

Why a static page instead of another Tkinter app: no install, no window focus problems, the
images are embedded so Thai filenames never touch a URL, and the verdicts export as CSV.

Keyboard: 1 / 2 = verdict, 3 = unsure, ← → = navigate. Progress and verdicts are kept in
localStorage, so closing the tab loses nothing. "Download decisions" writes review_decisions.csv
with reason, camera_id, time, verdict, note, path.
Saved decisions belong to the exact ordered review list and persist across days.

The page and the decisions live in data/interim/ (gitignored) — this is a personal check, not
a deliverable.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SHORTLIST = ROOT / "reports" / "review_shortlist.csv"
ROIS_JSON = ROOT / "data" / "annotations" / "camera_rois.json"
OUT_DIR = ROOT / "data" / "interim" / "review"

VERDICTS = {
    "label_check": ["broken (label is right)", "actually fine (label is wrong)"],
    "exclusion_impact": ["refusal was right", "refusal was wrong"],
    "extreme_mean": ["real traffic", "model artefact"],
}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--shortlist", type=Path, default=SHORTLIST)
    p.add_argument("--only", default="", help="filter by reason (label_check / exclusion_impact / "
                                              "extreme_mean)")
    p.add_argument("--out", type=Path, default=OUT_DIR / "review.html")
    p.add_argument("--max-width", type=int, default=760)
    args = p.parse_args(argv)

    rows = pd.read_csv(args.shortlist, encoding="utf-8")
    if args.only:
        rows = rows[rows["reason"] == args.only]
    if rows.empty:
        print(f"no rows for --only {args.only!r}", flush=True)
        return 1

    rois = {}
    if ROIS_JSON.exists():
        rois = {str(k): v for k, v in
                json.loads(ROIS_JSON.read_text(encoding="utf-8"))["cameras"].items()}

    items, missing = [], 0
    for _, r in rows.iterrows():
        path = str(r.get("open") or "")
        data, note = None, ""
        if path and Path(path).exists():
            data = _encode(path, rois.get(str(int(r["camera_id"]))), args.max_width)
        else:
            missing += 1
            note = f"file not found: {path}"
        items.append({
            "reason": r["reason"], "camera_id": int(r["camera_id"]), "time": str(r["time"]),
            "n_counted": int(r["n_counted"]), "n_needs_review": int(r["n_needs_review"]),
            "mean": None if pd.isna(r["mean_n_vehicle"]) else round(float(r["mean_n_vehicle"]), 1),
            "mean_all": None if pd.isna(r["mean_n_vehicle_all"])
            else round(float(r["mean_n_vehicle_all"]), 1),
            "why": str(r["why"]), "path": path, "img": data, "note": note,
            "verdicts": VERDICTS[r["reason"]],
        })

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(_page(items), encoding="utf-8")
    size = args.out.stat().st_size / 1024
    print(f"{len(items)} items -> {args.out} ({size:.0f} KB, {missing} images missing)")
    print(f"open it: start {args.out}" if Path(args.out).is_absolute() else f"open: {args.out}")
    return 0


def _encode(path: str, roi: dict | None, max_width: int) -> str:
    with Image.open(path) as im:
        im = im.convert("RGB")
        if im.width > max_width:
            im = im.resize((max_width, round(im.height * max_width / im.width)))
        if roi and (poly := roi.get("polygon")):
            draw = ImageDraw.Draw(im)
            pts = [(x * im.width, y * im.height) for x, y in poly]
            draw.line(pts + [pts[0]], fill=(0, 230, 118), width=2)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


PAGE = """<!doctype html>
<meta charset="utf-8">
<title>review shortlist — {total} items</title>
<style>
 :root {{ color-scheme: dark; }}
 body {{ margin:0; font:15px/1.5 system-ui,Segoe UI,sans-serif; background:#12161c; color:#e6edf3; }}
 header {{ position:sticky; top:0; padding:10px 18px; background:#1a212b; border-bottom:1px solid #2b3542;
           display:flex; gap:16px; align-items:center; flex-wrap:wrap; }}
 .pill {{ padding:2px 8px; border-radius:999px; background:#22303f; font-size:12px; }}
 .bar {{ flex:1; height:6px; background:#22303f; border-radius:3px; overflow:hidden; }}
 .bar > i {{ display:block; height:100%; width:0; background:#2ea043; transition:width .2s; }}
 main {{ max-width:1100px; padding:18px; }}
 .card {{ background:#1a212b; border:1px solid #2b3542; border-radius:10px; overflow:hidden; }}
 .img {{ display:block; width:100%; background:#0b0e12; }}
 .meta {{ padding:12px 16px; }}
 .why {{ color:#ffd479; margin-bottom:8px; }}
 .kv {{ color:#8b98a5; font-size:13px; }}
 button {{ font:inherit; padding:8px 14px; border-radius:8px; border:1px solid #2b3542;
           background:#22303f; color:#e6edf3; cursor:pointer; }}
 button.ok {{ border-color:#2ea043; }} button.no {{ border-color:#d1495b; }}
 button.sel {{ background:#2ea043; color:#08120a; font-weight:600; }}
 button.sel.no {{ background:#d1495b; color:#fff; }}
 .row {{ display:flex; gap:10px; margin-top:10px; flex-wrap:wrap; }}
 input {{ flex:1; min-width:180px; padding:8px 10px; border-radius:8px; border:1px solid #2b3542;
          background:#0f141a; color:#e6edf3; }}
 .nav {{ display:flex; justify-content:space-between; margin-top:12px; }}
 kbd {{ background:#22303f; padding:1px 6px; border-radius:4px; font-size:12px; }}
</style>
<header>
 <strong>review shortlist</strong>
 <span class="pill" id="pos"></span>
 <span class="pill" id="tally"></span>
 <div class="bar"><i id="fill"></i></div>
 <button id="dl">Download decisions CSV</button>
</header>
<main>
 <div class="card">
  <img class="img" id="img" alt="">
  <div class="meta">
   <div class="why" id="why"></div>
   <div class="kv" id="kv"></div>
   <div class="row">
    <button class="ok" id="b0"></button>
    <button class="no" id="b1"></button>
    <button id="b2">can't tell</button>
   </div>
   <div class="row"><input id="note" placeholder="note (optional)"></div>
   <div class="nav">
    <button id="prev">&larr; prev <kbd>←</kbd></button>
    <button id="next">next <kbd>→</kbd></button>
   </div>
  </div>
 </div>
 <p class="kv">keys: <kbd>1</kbd> first verdict · <kbd>2</kbd> second · <kbd>3</kbd> can't tell ·
    <kbd>←</kbd>/<kbd>→</kbd> navigate · verdicts autosave in this browser.</p>
</main>
<script>
const ITEMS = {items};
const KEY = "cctv-review-{fingerprint}";
let state = JSON.parse(localStorage.getItem(KEY) || "{{}}");
let i = 0;

function save() {{ localStorage.setItem(KEY, JSON.stringify(state)); }}
function tally() {{
  const v = Object.values(state).filter(x => x.verdict !== undefined && x.verdict !== null);
  const c = {{}}; v.forEach(x => c[x.verdict] = (c[x.verdict] || 0) + 1);
  return v.length + " / " + ITEMS.length + " · " +
         Object.entries(c).map(([k, n]) => k + ":" + n).join("  ");
}}
function render() {{
  const it = ITEMS[i], cur = state[i] || {{}};
  document.getElementById("pos").textContent = (i + 1) + " / " + ITEMS.length + " · " + it.reason;
  document.getElementById("tally").textContent = tally();
  document.getElementById("fill").style.width = (Object.keys(state).length / ITEMS.length * 100) + "%";
  const img = document.getElementById("img");
  if (it.img) {{ img.src = it.img; img.style.display = "block"; }}
  else {{ img.removeAttribute("src"); img.style.display = "none"; }}
  document.getElementById("why").textContent = it.why;
  document.getElementById("kv").textContent =
    "camera " + it.camera_id + " · " + it.time + " · frames counted " + it.n_counted +
    " (" + it.n_needs_review + " flagged) · mean " + it.mean +
    (it.mean_all !== it.mean ? " · with corrupt kept " + it.mean_all : "") +
    (it.note ? " · " + it.note : "");
  document.getElementById("b0").textContent = "1 · " + it.verdicts[0];
  document.getElementById("b1").textContent = "2 · " + it.verdicts[1];
  ["b0", "b1", "b2"].forEach((id, k) => {{
    const b = document.getElementById(id);
    b.classList.toggle("sel", cur.verdict === it.verdicts[k]);
  }});
  document.getElementById("note").value = cur.note || "";
}}
function vote(k) {{
  const it = ITEMS[i];
  state[i] = {{ reason: it.reason, camera_id: it.camera_id, time: it.time,
               path: it.path, verdict: k === 2 ? "unsure" : it.verdicts[k],
               note: document.getElementById("note").value }};
  save(); render();
  if (k !== 2) setTimeout(() => {{ i = Math.min(i + 1, ITEMS.length - 1); render(); }}, 120);
}}
document.getElementById("b0").onclick = () => vote(0);
document.getElementById("b1").onclick = () => vote(1);
document.getElementById("b2").onclick = () => vote(2);
document.getElementById("prev").onclick = () => {{ i = Math.max(0, i - 1); render(); }};
document.getElementById("next").onclick = () => {{ i = Math.min(ITEMS.length - 1, i + 1); render(); }};
document.getElementById("note").oninput = e => {{
  state[i] = Object.assign({{}}, state[i], {{ note: e.target.value, reason: ITEMS[i].reason,
    camera_id: ITEMS[i].camera_id, time: ITEMS[i].time, path: ITEMS[i].path }});
  save();
}};
document.addEventListener("keydown", e => {{
  if (e.target.tagName === "INPUT") return;
  if (e.key === "1") vote(0);
  if (e.key === "2") vote(1);
  if (e.key === "3") vote(2);
  if (e.key === "ArrowLeft") {{ i = Math.max(0, i - 1); render(); }}
  if (e.key === "ArrowRight") {{ i = Math.min(ITEMS.length - 1, i + 1); render(); }}
}});
document.getElementById("dl").onclick = () => {{
  const rows = [["reason", "camera_id", "time", "verdict", "note", "path"]];
  Object.keys(state).sort((a, b) => a - b).forEach(k => {{
    const s = state[k];
    rows.push([s.reason, s.camera_id, s.time, s.verdict, (s.note || "").replace(/"/g, "'"), s.path]);
  }});
  const csv = rows.map(r => r.map(x => '"' + String(x) + '"').join(",")).join("\\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], {{type: "text/csv"}}));
  a.download = "review_decisions.csv";
  a.click();
}};
render();
</script>
"""


def _page(items: list[dict]) -> str:
    # Include row order because the page stores decisions by row index. Keep the key stable
    # across days and image re-encoding, but isolate different images, reasons and filters.
    identities = [(it["reason"], it["camera_id"], it["time"], it["path"]) for it in items]
    fingerprint = hashlib.sha256(json.dumps(identities, ensure_ascii=False).encode("utf-8")).hexdigest()
    return PAGE.format(total=len(items), items=json.dumps(items, ensure_ascii=False),
                       fingerprint=fingerprint)


if __name__ == "__main__":
    raise SystemExit(main())
