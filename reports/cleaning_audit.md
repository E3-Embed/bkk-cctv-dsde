# Cleaning audit — `clean_metadata.csv`

Reviewed 2026-11-24 against `data/external/image_external.csv.gz` (the pipeline output) and
`data/raw/image_index.csv.gz`. Scope: is the manual cleaning pass correct, complete and reusable?

**Verdict: the cleaning is sound. Nothing was silently destroyed.** 61,319 rows in, 61,319 rows out,
keys unique, no value changed except the documented `light_phase` correction. The problems are
*packaging* problems (reproducibility, redundant columns, an unflagged 56 MB file), not accuracy ones.

---

## 1. What the cleaning did

| Change | Volume | Assessment |
|---|---|---|
| Rows dropped | 0 (61,319 → 61,319) | ✅ correct — flag, never drop |
| Duplicate keys / paths introduced | 0 / 0 | ✅ |
| `image_path` set vs source | identical | ✅ |
| Existing values changed | **only `light_phase`, 155 rows** | ✅ auditable (`light_phase_orig` kept) |
| `is_corrupted` (in `drop_reason`) | **661 rows (1.08 %)** | ✅ real new information — see §2 |
| `is_usable` | 60,658 True / 661 False | ⚠️ 100 % redundant with `is_corrupted` |
| `light_phase_orig` / `_corrected` | 155 corrections | ✅ but semantics inconsistent — see §4 |
| FiftyOne quality columns | 20 new columns (score + flag pairs) | ⚠️ 3 of 9 flags are duplicates of each other — see §3 |

`577` of the 661 are the known upstream defects; the model-quality flags add no other removal.

## 2. `is_corrupted` = visual corruption (confirmed, and it is not derivable)

| | n | note |
|---|---|---|
| `is_corrupted` | 661 | 1.08 % of images |
| … of which `is_blank` (valid JPEG, flat scene) | 504 | `is_blank` ⊂ `is_corrupted` |
| … of which **garbled but not blank** | 157 | the genuinely new finding |
| cameras affected | 100 / 100 | median 5 per camera, max 47 (7.7 %) |
| dates / hours | all 7 days, 06:00–21:00 | no time-of-day pattern |
| `is_blank` not flagged corrupted | 0 | consistent |

The 157 non-blank corrupt frames are **not recoverable by a size rule**:

| candidate rule | TP | FP | FN |
|---|---|---|---|
| `bytes < 0.3 × camera median` | 509 | 0 | 152 |
| `bytes < 0.6 × camera median` | 582 | 104 | 79 |
| `bytes < 0.7 × camera median` | 586 | 525 | 75 |

Those 157 span **0.20–1.48 × camera median bytes** (median 0.62) and reach 42.6 KB — up to the 94th
percentile of the whole table. They are visually corrupt (garbled pixels), not truncated, so they
look the same size as healthy frames.

→ **Consequence:** `is_corrupted` is an *annotation*, not a rule. It must be persisted as data
(`data/processed/image_quality.csv.gz`, keyed on `image_path`) exactly like a manual label, and the
doc must say "not recomputable from bytes; re-derivation requires re-inspection of the JPEGs".

Note the 504 blanks are *inside* the flag: for reporting, say `is_corrupted = blank OR garbled`,
i.e. "visually unusable", never "undecodable".

## 3. The FiftyOne flags — keep, but don't treat them as independent signals

| flag | n | % | what it actually is |
|---|---|---|---|
| `is_low_information_issue` | 504 | 0.8 % | **identical set** to the 504 blanks |
| `is_light_issue` | 504 | 0.8 % | **identical set** to the 504 blanks |
| `is_odd_size_issue` | 1,145 | 1.9 % | mostly the 1.4 KB template (608 non-corrupt) |
| `is_exact_duplicates_issue` | 1,144 | 1.9 % | **same finding** as odd_size (616 both, 528/529 exclusive) |
| `is_near_duplicates_issue` | 4,331 | 7.1 % | benign — see below |
| `is_blurry_issue` | 77 | 0.1 % | plausible but under-sensitive |
| `is_grayscale_issue` / `is_dark_issue` / `is_odd_aspect_ratio_issue` | 0 | 0 % | no signal (or not applicable) |

*Near-duplicates are expected, not a defect:* 4,331 rows over 80 cameras, median 20 min from the
previous flagged frame, 38 % within 11 min. On a fixed CCTV scene, two frames of an empty road an
hour apart legitimately near-match. **Do not drop these** — it would bias the dataset towards
"something is moving".
*Blurry* at 0.1 % almost certainly misses night frames; use `blurry_score` as a continuous covariate
in the DS model, not as a filter.

## 4. Column-level issues to fix in the gold table

1. **Three `light_phase` columns, two incompatible types.** `light_phase` = `'day'/'night'` (final),
   `light_phase_orig` = `'day'/'night'` (before), `light_phase_corrected` = **boolean True/False** (a
   "was changed" marker). Ship the final label + the boolean override marker; rename to
   `light_phase` and `light_phase_overridden`.
2. **The 155 overrides are undocumented.** 130 `day→night` at 18–20 h, 25 `night→day` at 06 h and
   one at 21 h. Record the rule: was it eyeballed per image, or a brightness threshold? If eyeballed,
   it is a second annotation to freeze in the quality file.
3. **`is_usable`** duplicates `not is_corrupted`. Keep one name; document it as a *hint for
   aggregation*, not a licence to delete rows.
4. **`drop_reason`** contains only one value (`is_corrupted`, 661). A "drop" column on a table where
   nothing is dropped invites a silent `df.dropna()` downstream. Rename `flag_reason`, or keep and
   document "never filter on this column at row level".
5. **`full_path`** is a FiftyOne export artifact (`../datasets/11/<camera>_…_20260825_061508.jpg`,
   Windows separators, Thai names, duplicate basename). Drop it from the gold table or rename
   `source_relpath`; `image_path` stays the key.
6. **Nothing in the repo generates this file.** `clean_metadata.csv` is untracked at 56 MB in the
   repo root, and `clean_metadata.parquet` is silently gitignored by the existing `*.parquet` rule.
   → move the big file to `data/interim/`, commit only a small `image_quality.csv.gz`, and add the
   build step to the pipeline so `--offline` still reproduces everything.

---

## 5. Corpus facts re-verified (two earlier numbers were wrong)

**Camera-hour coverage — corrected.** The grid must be 06:00–21:00, not 24 h:

| grid | camera-hours | with ≥1 image | empty after flagging |
|---|---|---|---|
| 24 h (wrong) | 16,800 | 10,728 | 6,072 (36 %) — **8 non-operating hours/day, 5,600 rows are structurally empty** |
| **06:00–21:00 (correct)** | **11,200** | **10,728 (95.8 %)** | **546 (4.9 %)** |

Per camera: 104–110 of 112 in-window hours have images (min 104, median 107). The "35 % of
camera-hours are empty" alarm from the earlier audit was a gridding artifact; the real gap is 4.9 %,
and 74 of those 546 hours become empty *only* because every frame in them was flagged.

**Inter-frame gaps.** 685 gaps > 20 min — of which **600 cross the overnight blackout** (median
545 min), so they are the operating window, not outages. Genuine intra-day gaps > 20 min: **85**, of
which 69 are exactly 90 min (a repeating midday pause, worth one sentence in the doc). Median
cadence 10 min.

**Operating window.** First frame 06:00 (603 camera-days), 07:00 (69), 08:00 (28); last frame 20:00
(346) or 21:00 (354). Document 06:00–21:00 as the definition and exclude 22:00–05:59 from any
denominator.

**Rain columns — already resolved, no action needed.** `precipitation` is authoritative;
`is_rain = precipitation ≥ 0.5 mm`, `is_heavy_rain = ≥ 5 mm` (`src/bkkcctv/external/openmeteo.py`,
also in `docs/external_data.md`). `rain` is Open-Meteo's rain-only variable and excludes showers —
keep it out of the gold table or mark it "not for analysis".

---

## 6. Definition of done for this piece

- [x] `data/processed/image_quality.csv.gz` — 61,319 rows, `image_path` + `is_corrupted`,
      `is_garbled` (= corrupted & not blank), `is_blank`, 6 informative FiftyOne flags, their
      scores, and `light_phase_override_eyeballed` (reference only). 925 KB, committed.
      Built by `python scripts/build_quality.py`.
- [x] `clean_metadata.csv` moved out of the repo root → `data/interim/` (gitignored).
- [x] Gold tables regenerated from source + the quality file, row count still 61,319
      (`python scripts/build_dataset.py`).
- [ ] Rules table in `docs/data_engineering.md` with threshold, evidence and count for each rule.
- [x] `tests/test_etl.py`: row count preserved, keys unique, flag join is 1:1 and lossless,
      corrupted rows present-but-flagged, coverage grid = 16 h x days x cameras.
