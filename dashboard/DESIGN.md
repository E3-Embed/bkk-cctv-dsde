# Dark Luxury Dashboard — Design System

**Mode:** Operate (a dense analytical surface, not a marketing page)  
**Composition:** **Control-room editorial** — the page reads as a report laid out on the canvas: a mono status ticker frames the content, an open hairline stat band carries the headline numbers, and hairline-ruled section headers structure every band. Cards are quiet raised surfaces; floating layers alone get glass and shadows.  
**Implemented surfaces:** **Obsidian** (default) and **Daylight Glass**, both derived from one token system anchored on `#08080A`.

> System only. No reference logos, copy, photography, or signature assets are reused.
> Primary references: SmartDeskLight `nordic + glass`, plus the layout discipline in the supplied Dribbble dashboard shots.

---

## 1. The Aesthetic Center of Gravity

- **Control-room editorial.** Every page opens with a hairline-framed mono ticker (period · cameras · frames · coverage · source) and closes with its mirror. Content sits on the canvas; structure is 1px hairlines, not boxes.
- **Anchored on true black.** Surfaces are neutral charcoal steps above `#08080A` — no warm undertone. Depth comes from surface steps and hairlines, never from a glow.
- **One deliberate accent.** A single blue (Resend's accent family) carries interaction and marks the dominant or significant data series; sage and brick survive only as data-status colors.
- **Editorial density.** Tabular numerals, tight metadata rows, asymmetric column spans (8/4, 7/5, 2/1), open stat bands. Every block is evidence — no filler cards, no decorative pills.

### Chart language: monochrome steel + one accent

Reference: dark monochrome analytics dashboards (Dribbble, e.g. beastinsights) —
series are drawn in cool steel steps; a single warm accent marks the dominant or
significant series. Per-theme steps:

| Token | Light | Dark | Use |
|---|---|---|---|
| `--steel-1` | `#3B4048` | `#CFD3D9` | Second series / cluster 2 |
| `--steel-2` | `#6A7078` | `#9AA0A8` | Third series / weekday bars / cluster 3 |
| `--steel-3` | `#A6ACB4` | `#6B7078` | Fourth series |
| `--amber` (accent) | `#0077D4` | `#4EA1FF` | Dominant series (car), significant findings, peak markers, density heatmap |

Neutral bars for non-significant data use `--bar-soft` / `--bar-green` (two gray
steps) and `--weekend`. No series uses a hue outside steel/champagne.

---

## 2. Color Architecture

**Copied sources (measured live):** Resend (typography & blue accent) and Linear
(measured neutrals: `#08090A` canvas, `#F7F8F8` ink, `#8A8F98` secondary). The token
*names* (`--amber`, `--sage`, `--steel-*`) are kept for code compatibility; the table
below is the semantic truth.

### 2.1 Daylight — paper white

| Tier | Token | Hex | Use |
|---|---|---|---|
| Base canvas | `--surface-0` | `#FAFAFA` | Page background |
| Recessed well | `--surface-1` | `#F1F2F4` | Track, inset, table head |
| Elevated card | `--surface-2` | `#FFFFFF` | Panels, chart cards |
| Floating modal | `--surface-3` | `#FFFFFF` | Popovers, command palette, map popup |

| Role | Token | Hex | Rule |
|---|---|---|---|
| Primary ink | `--ink` | `#0A0A0B` | Headings and hero metrics |
| Secondary ink | `--ink-2` | `#5F6368` | Body copy, labels |
| Tertiary ink | `--ink-3` | `#7B8087` | 10px+ nonessential metadata only |
| Accent (interaction + key series) | `--amber` | `#0077D4` | Links, active nav, focus, dominant series |
| Accent deep | `--amber-deep` | `#0063B2` | Pressed/tinted text |
| Sage (status ok) | `--sage` | `#2E7D52` | Positive / motorcycle / coverage ok |
| Brick (status alert) | `--brick` | `#C23B2B` | Negative / rain reduction |
| Steel 1–3 | `--steel-*` | `#3B4048` / `#6A7078` / `#A6ACB4` | Data series, weekday bars |
| Weekend | `--weekend` | `#C9CCD1` | Weekend bars |
| Gridline | `--grid` | `#E6E7E9` | Chart grid, dividers |

**Hairline strategy**

```css
--hairline: rgba(10, 10, 11, 0.08);     /* 1px, always */
--hairline-strong: rgba(10, 10, 11, 0.16);
--top-catch: rgba(255, 255, 255, 0.70);  /* inset 0 1px 0 */
```

Rules:
- Every boundary is a **1px hairline**, never a drop shadow.
- A panel gets **one** elevation cue: surface step + hairline + top light catch.
- Shadows are reserved for floating layers only: `0 18px 40px -24px rgba(24,32,31,.35)`.
- No colored halos, no zero-offset glows, no neon borders.

### 2.2 Obsidian (dark luxury companion)

| Tier | Token | Hex |
|---|---|---|
| Base canvas | `--surface-0` | `#0D0C0A` |
| Recessed well | `--surface-1` | `#141210` |
| Elevated card | `--surface-2` | `#1A1713` |
| Floating modal | `--surface-3` | `#221D18` |

### 2.2 Obsidian — Linear neutrals, one blue accent

| Role | Token | Hex |
|---|---|---|
| Primary ink | `--ink` | `#F7F8F8` |
| Secondary ink | `--ink-2` | `#8A8F98` |
| Tertiary ink | `--ink-3` | `#6B7078` |
| Accent (Resend blue) | `--amber` | `#4EA1FF` |
| Accent hover | `--amber-deep` | `#7AB8FF` |
| Sage (status ok) | `--sage` | `#63C98E` |
| Brick (status alert) | `--brick` | `#F0736A` |
| Steel 1–3 | `--steel-*` | `#CFD3D9` / `#9AA0A8` / `#6B7078` |
| Weekend | `--weekend` | `#3F4348` |
| Hairline | `--hairline` | `rgba(247,248,248,.09)` |
| Top catch | `--top-catch` | `rgba(255,255,255,.05)` |

Surfaces are near-black steps copied from Linear (`#08090A` canvas), neutral all the
way; the single blue accent marks interaction and the dominant data series:

| Tier | Token | Hex |
|---|---|---|
| Base canvas | `--surface-0` | `#08090A` |
| Recessed well | `--surface-1` | `#0C0D0F` |
| Elevated card | `--surface-2` | `#0F1012` |
| Raised control / hover | `--surface-2b` | `#17181B` |
| Floating modal | `--surface-3` | `#1C1E22` |

Steps are spaced for a clear card-vs-canvas read: the card lifts off a near-black
ground with a 1px hairline, never a glow.

### 2.3 Glass rule (both modes)

Glass is a **specific material**, not a default card treatment.

| Layer | Background | Blur | Border |
|---|---|---|---|
| Daylight panel | `rgba(248,249,247,.86)` | `blur(14px) saturate(118%)` | `rgba(24,32,31,.08)` |
| Daylight sidebar / header | `rgba(248,249,247,.88)` | `blur(16px) saturate(115%)` | `rgba(24,32,31,.08)` |
| Obsidian floating layer | `rgba(15,16,18,.85)` | `blur(10px) saturate(115%)` | `rgba(247,248,248,.09)` |

**Never** put `backdrop-filter` on data tables, dense legends, or text blocks. A blurred surface behind 10px data is a legibility failure, not luxury. Obsidian cards themselves are opaque; glass is reserved for the floating layers above.

---

## 3. Motion
One system, quiet by default, answers the pointer. Reduced motion is respected globally.

| Layer | Behaviour |
|---|---|
| Hero entrance | 0.75s cubic-bezier(.22,.61,.36,1), 12px rise + blur out, once per load |
| Hero rule | 96px champagne hairline draws left→right once (0.8s, 0.35s delay) |
| Route enter | content settles 0.28s / 6px on navigation (keyed by pathname) |
| Nav indicator | champagne dot, shared-layout spring 420/34 |
| Sidebar collapse | 232px ⇄ 66px rail, 220ms, state persisted (`bkk-sidebar`), no layout flash |
| Command palette | ⌘K / Ctrl+K, glass panel, page + camera search, ↑↓/Enter/Esc, body scroll locked |
| Theme reveal | View Transitions circular clip from the toggle (420ms), instant fallback, off under reduced motion |
| Panel spotlight | cursor-following champagne wash (7%), border lifts to hairline-strong, 250ms (`.spot`) |
| Heatmap crosshair | hovered cell stays full strength, strip dims to 62% (`.strip .cell`) |
| Map selection | champagne pulse ring on the selected camera (1.9s, reduced-motion off) |
| Controls | hover one surface step, press `translateY(1px)`, 150ms |
| Numbers | counter 1s on first paint, tabular throughout |

Banned: scroll-triggered fades on sections, parallax, tilt, auto-playing carousels,
chart draw-in animations, glows/halos.

Prose rules: body descriptions use `text-wrap: balance` (even lines, no orphan words);
Thai copy is Thai-first — English survives only as proper names (YOLO26s, Esri,
Next.js), units/symbols (p, r, ICT, kW) and the English locale.

---

## 4. Typography & Data Hierarchy

### Families

| Role | Family | Weights | Notes |
|---|---|---|---|
| Thai + UI | **Anuphan** (Thai) | 300–700 | Thai UI glyphs |
| Latin UI | **Inter** (copied from Resend / Linear) | 400–600 | Latin body, controls |
| Latin display | **Newsreader** (serif, Resend Domaine direction) | 500 | h1–h3, brand |
| Thai display | **Trirong** (serif) | 400–600 | Thai serif display paired with Newsreader |
| Data | **JetBrains Mono** | 400–600 | All metrics, axes, timestamps, IDs |

Headings are serif by default (`h1–h3 { font-family: var(--font-display); font-weight: 500 }`):
Latin falls to Newsreader, Thai to Trirong. Numbers stay outside the serif world —
always JetBrains Mono with `tabular-nums`.

### Scale

| Token | Size / line | Weight | Tracking | Use |
|---|---|---|---|---|
| `display` | `clamp(30px,4.6vw,54px)` / 1.08 | 600 | `-0.025em` | Page h1 only |
| `section` | `clamp(20px,2.6vw,23px)` / 1.2 | 600 | `-0.015em` | Panel h2 |
| `body` | 13px / 1.6 | 400 | 0 | Explanatory copy |
| `meta` | 11px / 1.5 | 400 | 0 | Captions, units |
| `micro` | 10px / 1.4 | 500 | `0.08em` uppercase | Status, units only |
| `metric` | 30px / 1 | 500 mono | `-0.02em` | KPI figures |
| `table` | 11px / 1.4 | 400 mono | `-0.01em` | Numeric cells |

Rules:
- `font-variant-numeric: tabular-nums` on **every** number in a metric, table, axis, tooltip, or delta. Numbers must not shift when they change.
- Uppercase micro labels are allowed **only** for units/status inside a control. Never stack a kicker above a heading.
- Body measure 60–70ch; metadata 40–56ch.
- Metric vs metadata contrast is **size + weight + color**, not a gradient.
- No gradient text. No outlined display type.

### Contrast (measured against `#F8F9F7`)

| Pair | Ratio | Use |
|---|---|---|
| `#18201F` on `#F8F9F7` | 15.8:1 | Headings / metrics |
| `#5D6B69` on `#F8F9F7` | 5.9:1 | Body |
| `#6F7D7B` on `#F8F9F7` | 4.6:1 | 10px+ metadata |
| `#2F5D7C` on `#F8F9F7` | 6.2:1 | Links / active |
| `#B07A3C` on `#F8F9F7` | 4.9:1 | Data accent |

---

## 5. Layout, Grid & Density

### Grid

- **12 columns**, 1440px max width, 24px gutter at ≥1024, 16px below.
- Outer padding: 16px (390), 28px (768), 36px (1440).
- Section rhythm: 32px between blocks, 40–48px between major bands.
- One screen = one clear idea; no second section heading peeking above the fold.

### Radius & padding

| Element | Radius | Padding |
|---|---|---|
| Card / panel | **10px** | 20px mobile, 24px desktop |
| Control / button | **8px** | 8–10px × 14px |
| Chip / status | **4px** | 3px × 8px |
| Circle | 9999px | dots, avatars only |

- No 16–24px “SaaS card” radius.
- No pill-shaped button spam. Pills are reserved for count dots and avatars.
- Nested cards are banned. A table inside a card is one level.

### Asymmetric bento

Use editorial spans, not an identical four-up grid:

```text
Hero                 12
KPI rail              4 × 1 (one segmented rail)
Primary chart          8 | Secondary chart 4
Daily 5 | Top cameras 7
Cluster 8 | Quality 4
```

- A card must earn its space with content; equal-height stretching is removed on rows where one side is shorter (`items-start`).
- Metrics that belong to one dataset share one rail; they do not become four separate cards.
- No empty filler card, no decorative illustration block.

### Elevation

1. Surface step (canvas → card).
2. 1px hairline.
3. Inset top catch.
4. Float shadow only for overlays.

One system. No border + heavy shadow “ghost cards”.

---

## 6. Data Visualization & Micro-Interactions

### Charts

| Property | Value |
|---|---|
| Line / area stroke | **1.5px** |
| Bar width | 8–14px, 4–6px gap |
| Grid | horizontal only, `#D2D9D7`, dash `2 4` |
| Area fill | vertical fade `0.55 → 0.06` |
| Axis text | 10px JetBrains Mono, `#6F7D7B` |
| Tooltip | solid `--surface-2`, 1px hairline, 8px radius, **no blur/shadow** |
| Annotation | 10px mono, same ink as axis; no arrows or badges |
| Empty state | axis remains, centered explanation, never a blank panel |

- No 3D, no radial gauges as decoration, no gradient fills that overpower the line.
- Sparklines: 1.5px, no fill, supporting text always present. Never a sparkline as the only content.
- Bars use a 2px top radius maximum. No pill bars.
- Chart animation is intentionally **off** in the implemented build: every chart renders complete at first paint, including full-page screenshots and reduced-motion sessions.
- Hover: crosshair hairline + 3px dot; tooltip appears at 150ms.
- Active: border brightens `8% → 16%`; surface shifts one step; 150ms `ease-out`.

### Motion

| Moment | Spec |
|---|---|
| Hero entrance | 0.75s, `cubic-bezier(.22,.61,.36,1)`, 8–12px rise + 5px blur out, once |
| Number counter | 1s count-up, respects `prefers-reduced-motion` |
| Scroll progress | 2px blue line, spring `stiffness 260 / damping 40` |
| Nav active | shared-layout chip, spring 420/34 |
| Hover / press | 150ms / 80ms, transform ≤2px |
| Focus | 2px blue ring, 2px offset |

- No scroll-triggered fades on every section, no parallax, no tilt, no infinite glow.
- `prefers-reduced-motion: reduce` → all durations 0.01ms, all content visible.

---

## 7. Copy-Paste Tokens

```css
/* Daylight Glass — implemented */
:root {
  --surface-0: #eef1f1;
  --surface-1: #e6ebe9;
  --surface-2: #f8f9f7;
  --surface-3: #ffffff;

  --ink: #18201f;
  --ink-2: #5d6b69;
  --ink-3: #6f7d7b;

  --blue: #2f5d7c;
  --blue-deep: #234a63;
  --brass: #b07a3c;
  --sage: #2f6b57;
  --brick: #a8442f;
  --map-blue: #4a6d8c;

  --hairline: rgba(24, 32, 31, 0.08);
  --hairline-strong: rgba(24, 32, 31, 0.14);
  --top-catch: rgba(255, 255, 255, 0.7);
  --grid: #d2d9d7;

  --radius-card: 10px;
  --radius-control: 8px;
  --radius-chip: 4px;

  --font-ui: "Anuphan", system-ui, sans-serif;
  --font-display: "Space Grotesk", "Anuphan", system-ui, sans-serif;
  --font-data: "JetBrains Mono", ui-monospace, monospace;

  --ease-out: cubic-bezier(0.22, 0.61, 0.36, 1);
}

/* Obsidian — dark companion */
:root[data-theme="obsidian"] {
  --surface-0: #0d0c0a;
  --surface-1: #141210;
  --surface-2: #1a1713;
  --surface-3: #221d18;

  --ink: #f2ebdd;
  --ink-2: #a79b89;
  --ink-3: #8c8274;

  --blue: #8fa8c4;
  --blue-deep: #b3c6da;
  --brass: #d8a15c;
  --sage: #8fb89a;
  --brick: #d97a63;
  --map-blue: #8fa8c4;

  --hairline: rgba(242, 235, 221, 0.08);
  --hairline-strong: rgba(242, 235, 221, 0.16);
  --top-catch: rgba(255, 255, 255, 0.06);
  --grid: #2a251f;
}

.panel {
  background: color-mix(in oklab, var(--surface-2) 86%, transparent);
  border: 1px solid var(--hairline);
  border-radius: var(--radius-card);
  backdrop-filter: blur(14px) saturate(118%);
  box-shadow:
    inset 0 1px 0 var(--top-catch),
    0 24px 60px -52px rgba(24, 32, 31, 0.45);
}

.control {
  background: color-mix(in oklab, #fff 55%, var(--surface-1));
  border: 1px solid var(--hairline);
  border-radius: var(--radius-control);
}

.num {
  font-family: var(--font-data);
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
}
```

---

## 8. Anti-AI-Slop Guardrails

**Forbidden**
- Neon borders, colored halos, heavy shadows, purple-to-cyan gradients.
- `backdrop-filter` on tables, legends, body copy, or every card.
- Rounded-full pills everywhere; bloated padding; identical card grids.
- Fake metrics, fake upward hockey sticks, `$999,999.99` placeholders.
- Kicker/eyebrow labels above headings; gradient text; emoji as icons.
- One-sided accent bars inside rounded cards.
- Truncating critical text when wrapping is possible; overlapping axis labels.
- Monospace used as a costume outside data, code, or measurement.
- Scroll-triggered fade-ins on every section.

**Required**
- Real data or an honest empty state.
- 1px hairline + surface step before any shadow.
- One accent for interaction; data colors only where they encode meaning.
- Tabular numerals everywhere.
- Full visible content at 1440, 1024, 768, 390, and 320.
- 0 horizontal page overflow; horizontal scroll is allowed only inside a deliberate data table.
- 0 axis-label collisions; 0 clipped buttons; 0 text under fixed bars.

---

## 9. Verification Record

| Width | Page overflow | Axis collisions | Clipped critical text | Console errors |
|---|---|---|---|---|
| 1440 | 0 | 0 | 0 | 0 |
| 1024 | 0 | 0 | 0 | 0 |
| 768 | 0 | 0 | 0 | 0 |
| 390 | 0 | 0 | 0 | 0 |
| 320 | 0 | 0 | 0 | 0 |

Checks run on `/`, `/map`, `/insights`, `/camera/136`, `/about`: viewport overflow, horizontal scroll, chart tick intersection, hidden-text detection, console/page errors. Chart animation is disabled so full-page captures never show an empty chart.

---

## 10. Implementation Notes

- Tokens live in `src/app/globals.css` under `@theme`; chart colors in `src/lib/theme.ts`.
- Glass is limited to `.panel` (86% surface + 14px blur) and `.glass-layer` (sidebar/header). Map overlays use opaque surfaces.
- The map uses Esri **World Light Gray** tiles to match Daylight Glass.
- Camera names from the source CSV are shortened upstream; the UI wraps them instead of adding ellipsis.
- The next theme switch should set `data-theme="obsidian"` and swap the tile layer + chart palette; no component rewrite required.
