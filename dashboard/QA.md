# QA Record — Dual-Theme Editorial Redesign

Date: 6 Dec 2026 · Build: `next build` production (`npm start`) · Browser: Chrome via agent-browser (CDP)
Scope: all 5 pages × both themes (Obsidian default + Daylight Glass) × 1440 / 1024 / 768 / 390 / 320

Fixes applied this round before QA: Esri tile layer now swaps with theme
(World Light Gray ⇄ World Dark Gray, live without reload), map overlays made glass
floating layers, `map.tiles` caption de-hardcoded, README rewritten for the dual-theme
system. Charts remain animation-free on first paint; number counters animate 1 s
(reduced-motion aware) — screenshots taken mid-count may show digits in transition.

## Cases

| # | Case | Result |
|---|---|---|
| 1 | `npm run build` passes (107 routes, 99 camera pages prerendered) | PASS |
| 2 | `npm run lint` passes | PASS |
| 3 | First visit renders Obsidian (default, no flash, inline pre-paint script) | PASS |
| 4 | Overview · Obsidian · 1440 — visual: hero, meta chips, 7×15 filmstrip, KPI rail, hourly area + vehicle mix, daily bars 5/7 + top cameras 7/12, clusters 8/4 + quality, status footer | PASS |
| 5 | Overview · Obsidian · 1440 — 0 horizontal overflow | PASS |
| 6 | Theme toggle → Daylight: `data-theme`, `<meta theme-color>` update | PASS |
| 7 | Theme persists across reload (`bkk-theme`), correct theme on repaint | PASS |
| 8 | Overview · Daylight · 1440 — visual: glass cards, petrol-blue interaction, no halos | PASS |
| 9 | Map · Daylight · 1440 — visual: World Light Gray tiles, 99 markers, legend, search | PASS |
| 10 | Map URL state: `/map?cluster=2` filters to 21 cameras, chips reflect state | PASS |
| 11 | Theme switch on /map swaps tiles to World Dark Gray live (no reload) | PASS |
| 12 | Map · Obsidian · 1440 — visual: dark tiles, champagne markers, glass overlays | PASS |
| 13 | Camera detail · Obsidian · 1440 — 0 overflow, long camera name wraps (no ellipsis) | PASS |
| 14 | Camera detail — counters settle correctly (17.9 / 611 / 103 / 99.3 %) | PASS |
| 15 | Insights · Obsidian · 1440 — 4 numbered findings, alternating text/chart columns, 0 overflow | PASS |
| 16 | About · Obsidian · 1440 — pipeline, key numbers, source links, 0 overflow | PASS |
| 17 | Overview · Obsidian · 390 — 0 overflow | PASS |
| 18 | Map · Obsidian · 390 — 0 overflow, mobile legend under map, list below | PASS |
| 19 | Insights · Obsidian · 390 — 0 overflow | PASS |
| 20 | About · Obsidian · 390 — 0 overflow | PASS |
| 21 | Camera detail · Obsidian · 390 — 0 overflow | PASS |
| 22 | All 5 pages · Daylight · 390 — 0 overflow | PASS |
| 23 | All 5 pages · Obsidian · 320 — 0 overflow | PASS |
| 24 | All 5 pages · Obsidian · 1024 — 0 overflow | PASS |
| 25 | All 5 pages · Obsidian · 768 — 0 overflow | PASS |
| 26 | All 5 pages · Daylight · 1024 — 0 overflow | PASS |
| 27 | All 5 pages · Daylight · 768 — 0 overflow | PASS |
| 28 | Console: 0 page/console errors across all sweeps above | PASS |
| 29 | Skip link: first Tab focuses it, Enter moves focus to `#main-content` | PASS |
| 30 | Language toggle (ไทย/EN) persists across reload (`bkk-cctv-lang`) | PASS |
| 31 | Map search: `rama`→10, `bridge`→35, `แยก`→44, `169`→1; matches id/nameTh/nameEn/directionEn | PASS |
| 32 | Map canvas renders complete: 32 tiles + 38 marker paths (wait-for-tiles capture) | PASS |

## Notes / data truth observed

- Searching `Rama 7` (with space) finds 0 — camera 169's upstream `directionEn` is
  `From Rama7 Bridge…` without the space. UI reports honestly ("Showing 0 cameras");
  data is not edited to fake a hit.
- Camera names are truncated upstream (e.g. `แยกเทียมร่วมมิตร(ถนนเทียมร่`); the UI wraps
  them without ellipsis, per the brief.
- Screenshots captured during the 1 s counter entrance show digits mid-transition; the
  settled state is correct (case 14). Charts render fully on first paint with no draw-in.

## Verdict

32/32 PASS · `npm run build` + `npm run lint` clean · no open findings.

## Round 2 — 6 Dec 2026 (after feedback)

Environment: dev server (`next dev`), Chrome via agent-browser.

| # | Case | Result |
|---|---|---|
| 33 | Map theme toggle no longer crashes (`Map container is being reused` fixed — Esri tiles managed imperatively via map instance, not remounted `<TileLayer>`) | PASS |
| 34 | Tile swap live both directions: Obsidian→World Dark Gray, Daylight→World Light Gray, 99 markers intact, 0 console errors | PASS |
| 35 | Obsidian surfaces now neutral true-black charcoal (`#08080A` base / `#15161A` card / `#1F2126` raised) — no warm brown undertone | PASS |
| 36 | Dark data palette brightened (champagne `#E3AE66`, sage `#9CCBAB`, brick `#E28975`, blue `#A3BCDD`); weekend bars & reference series visible via new `--color-weekend` token | PASS |
| 37 | All hardcoded light-theme hexes replaced with theme tokens (data-quality segments, cluster fallback dot, lag reference bars, rain bars, camera sparkline grid, filmstrip hatch/heat, brand mark, scrollbar) | PASS |
| 38 | Heatmap filmstrip + hourly area gradients theme-aware (stronger champagne ramp on dark, softer area fill) | PASS |
| 39 | Tidal pair switching: page height and content positions stable on 390 (was ±14–16px: wrapping pair-name row + conditional `p < 0.05` note); meta row single-line mono, note line always reserved | PASS |
| 40 | `npm run build` passes after changes (107 routes) | PASS |

## Round 3 — 6 Dec 2026 (full color-system rework anchored on #08080A)

User choice: keep the neutral-black `#08080A` as the anchor and rework the color
system end to end, layout unchanged.

| # | Case | Result |
|---|---|---|
| 41 | Obsidian surface ladder re-tuned around the anchor: `#08080A` → `#14161B` card → `#1D2026` raised → `#232630` modal; hairlines `#26292F/#3A3E47` | PASS |
| 42 | Daylight re-harmonized to the same neutral system: `#F1F2F3` canvas, `#FAFBFC` card, `#E7E9EC` recessed, `#17191D` ink, petrol `#2F5D7C` | PASS |
| 43 | Data palette per theme finalised (dark: champagne `#E0A85E`, sage `#A3D0B0`, brick `#E58A74`, blue `#A8C0E0`; light unchanged identities) | PASS |
| 44 | Overview · Obsidian · 1440 full-page visual — coherent system, no overlap, no overflow | PASS |
| 45 | Overview · Daylight · 1440 full-page visual — cool neutral surfaces, brass heatmap, visible hairlines | PASS |
| 46 | Insights · Daylight · 1440 visual — tidal brass line, chip states, chart width settles at full panel width (694px ×4) | PASS |
| 47 | `npm run build` passes (107 routes) | PASS |
| 48 | DESIGN.md updated: both token tables, hairline values, glass table reflect the reworked system | PASS |

## Round 4 — 6 Dec 2026 (full redesign: "Control-room editorial")

Scope: new composition designed from scratch by the agent, anchored on `#08080A`,
both themes, all 5 pages; layout language replaced (cards → hairline-ruled editorial
structure), functionality and data untouched.

| # | Case | Result |
|---|---|---|
| 49 | Status ticker (period · cameras · frames · coverage · source) renders above content on all 5 pages, hairline-framed mono | PASS |
| 50 | Sidebar: typographic nav with shared-layout champagne dot indicator (spring 420/34); bottom status block unboxed, hairline-separated | PASS |
| 51 | Mobile header: underline-style active nav (champagne border-bottom) | PASS |
| 52 | Overview: editorial hero on canvas (no card) + open hairline stat band (4 cells, AnimatedNumber) + filmstrip card | PASS |
| 53 | SectionHead redesigned: display h2 + hairline rule extending right + action slot — applied across pages | PASS |
| 54 | Panels quieted: obsidian cards lose drop shadow, keep 1px hairline + faint top catch; footer converted to mono ticker row | PASS |
| 55 | Full-page visuals at 1440: Overview (both themes), Insights, Camera detail, About, Map — coherent new language, no overlap | PASS |
| 56 | 0 horizontal overflow at 1440; 0 console errors | PASS |
| 57 | `npm run lint` + `npm run build` pass (107 routes) | PASS |

## Round 5 — 6 Dec 2026 (chart palette + display font, user-directed with Dribbble reference)

User feedback: layout approved; chart colors and the English display face read as AI.
Direction chosen: monochrome + 1 accent, IBM Plex Sans. Reference studied live on
Dribbble: "Analytics Dashboard - Dark" (beastinsights, Radhika Gadhiya — white/gray
monochrome charts on black) and the "Monospace Product Analytics" KPI shot; style
direction extracted, no assets or copy copied.

| # | Case | Result |
|---|---|---|
| 58 | Chart language re-based on steel monochrome steps (`--steel-1/2/3` per theme) + champagne accent only on dominant/significant series; daily bars, vehicle mix, cluster colors all follow | PASS |
| 59 | Stacked area fill opacity lowered on dark (0.36→0.04) to remove the muddy wash | PASS |
| 60 | Display font replaced with IBM Plex Sans (`--font-display`), Thai stays Anuphan, data stays JetBrains Mono; verified computed font on headings | PASS |
| 61 | Fixed stale `var(--font-plex-mono)` font refs (7 occurrences → `var(--font-mono)`) | PASS |
| 62 | Fresh-browser console check on /insights: 0 errors, no overflow | PASS |
| 63 | `npm run build` passes (107 routes) | PASS |

## Round 6 — 6 Dec 2026 (magic layer: motion & spotlight, Dribbble refs studied live)

Reference study on Dribbble: Energy Management Dashboard (GridTrade) — segmented
control rails, inline chart tooltip; AI Agent Usage Modal (Monty Hayton) — dark
event-tick strips. Motion layer implemented locally, token-driven, no dependencies.

| # | Case | Result |
|---|---|---|
| 64 | Panel spotlight follows the cursor (`--mx/--my`, champagne 7% wash, border lift 250ms), all Panel surfaces | PASS |
| 65 | Hero champagne rule draws once under the lede (96px, 0.8s) | PASS |
| 66 | Filmstrip crosshair: hovered cell full strength, strip dims to 62% | PASS |
| 67 | Selected map camera shows champagne pulse ring (1.9s loop, `.map-pulse`) | PASS |
| 68 | Route-enter transition (0.28s/6px, keyed by pathname), no layout shift | PASS |
| 69 | Press states on controls (translateY 1px), hover states one surface step | PASS |
| 70 | Reduced motion: all new motion disabled via `prefers-reduced-motion` | PASS |
| 71 | Fresh-browser sweep: 5 pages × 1440 obsidian + 390/320 daylight — 0 overflow, 0 console errors | PASS |
| 72 | `npm run build` passes (107 routes) | PASS |

## Round 7 — 6 Dec 2026 (copy the real thing: Resend + Linear + Mercury)

Live references measured with computed styles (agent-browser):
Resend — pure black, serif display (Domaine), Inter body, blue `#00A3FF`, 4px radii;
Linear — `#08090A` canvas, `#F7F8F8` ink, `#8A8F98` muted, pill primary button;
Mercury — large statement headings.

| # | Case | Result |
|---|---|---|
| 73 | Typography copied: serif display — Newsreader (Latin) + Trirong (Thai) both loaded, headings render at weight 500; Inter body, Anuphan Thai UI, JetBrains Mono data | PASS |
| 74 | Palette copied from measured values: obsidian `#08090A`/`#F7F8F8`/`#8A8F98`/`#22242A`, single blue accent `#4EA1FF`; daylight paper `#FAFAFA`/`#FFFFFF`, accent `#0077D4`; all series follow steel grays | PASS |
| 75 | Card radius 8px; ambient gradients reduced to 2–4% so surfaces read flat like the references | PASS |
| 76 | Full visual sweep at 1440: overview/map/camera/insights/about — serif headings, blue heatmap and series, monochrome grays, coherent both themes | PASS |
| 77 | QA sweep: obsidian 1440 all pages + daylight 390/320 all pages — 0 overflow, 0 console errors | PASS |
| 78 | `npm run build` passes (107 routes) | PASS |

## Round 8 — 6 Dec 2026 (anti-slop skill check: design-taste-frontend gate + impeccable detector)

Ran the widely used anti-slop skill (`design-taste-frontend` gate) plus impeccable's
purpose-built detector against the live site.

| Before | After |
|---|---|
| Detector home 75 findings · map 130 · insights 75 | home 13 · map 7 · insights 29 |
| Low-contrast 4–5 per page (3.8:1 faint text) | **0** (faint now ≈5.2:1) |
| Undersized UI text 59 (home) / 117 (map) | 3 / 5 (chart/internal leftovers only) |
| Wide letter-spacing | 0 |
| Gate FAIL 31 incl. tap-size 27px targets | FAIL 26, tap-size **0** (44px hit areas on mobile) |

| # | Case | Result |
|---|---|---|
| 79 | `--faint` raised to `#82878F` (obsidian) / `#6E7379` (daylight) — WCAG AA body contrast | PASS |
| 80 | All functional text 9.5–10.5px raised to 11px (nav meta, ticker, footer, table meta, chips, chart axes, data labels) | PASS |
| 81 | Letter-spacing 0.06em → 0.04em on micro labels; no axis-label collisions after the size bump (verified 1440 + 390) | PASS |
| 82 | Mobile tap targets: language + theme controls extended to 44px hit areas (`.tap-44`) | PASS |
| 83 | Gate structural FAILs remaining (hero-screen, section-height, one-section, container/.wrap, row-lines, cta) are marketing-page rules, waived/documented — not applicable to an Operate dashboard | WAIVED |
| 84 | Intended, not slop: Inter as single primary face (copied deliberately), 01–04 finding numbers (required sequence), mono only for data | N/A |

The gate output and its 5 waivers were tool files, not part of the app, and are no longer kept in the repo.

## Round 9 — 6 Dec 2026 (simplification pass: cut data, glanceable charts)

Direction: remove redundant/secondary data, keep one message per block, make every
chart readable at a glance. Verified on the production build (`next start`), fresh
page loads — charts render complete at first paint (dev-server screenshots can catch
Recharts' initial measure; production is correct: widths 702/414 on first frame).

| # | Change | Result |
|---|---|---|
| 85 | Overview: removed the 4-stat KPI band (duplicated the status ticker) and the clusters + data-quality panels (insights owns findings) | PASS |
| 86 | Hourly chart rebuilt as one series — vehicles per frame by hour, bold peak callout `17:00 · 10.9`, no legend, no stacking | PASS |
| 87 | Top cameras 8 → 5 rows; daily bars keep 7 with weekday/weekend distinction | PASS |
| 88 | Vehicle mix: removed duplicate % labels under the bar; one bar + 4 rows | PASS |
| 89 | Insights: removed bullet-point stat lists and notes; one short lead per finding | PASS |
| 90 | Tidal finding reworked from abstract imbalance index to two clear lines (A vs B by hour) with a direct legend row | PASS |
| 91 | Lag table (5 rows × 6 cols) removed; single summary line (peak r, lag, pair) | PASS |
| 92 | Rain finding: evidence bars kept, footer collapsed to one line | PASS |
| 93 | Cluster chart: duplicated internal legend removed (cluster cards below are the legend) | PASS |
| 94 | About: pipeline 5 → 3 steps, key numbers 6 → 4 rows | PASS |
| 95 | Camera detail: 4 → 3 stats, cluster mini-panel removed (cluster label stays in the header), rain + POI remain | PASS |
| 96 | Production QA: 5 pages × 1440/390/320 — 0 overflow, 0 console errors | PASS |
| 97 | `npm run build` passes (107 routes) | PASS |

## Round 10 — 6 Dec 2026 (chart readability + text breaks)

| # | Change | Result |
|---|---|---|
| 98 | Daily bars: busiest day highlighted in the accent; weekdays steel, weekends light gray | PASS |
| 99 | Tidal finding: direct A/B labels at the line ends + computed insight line “ช่วงเช้า B สูงกว่า · ช่วงเย็น A สูงกว่า” | PASS |
| 100 | Tidal legend names wrap instead of truncating (no ellipsis on camera names) | PASS |
| 101 | Cluster finding converted from a shared 3-line chart to **three small multiples** — each card carries its own curve, peak hour, member count and mean, and links to the map filter | PASS |
| 102 | Description copy uses balanced wrapping (`text-pretty`) across section descriptions and the hero lede | PASS |
| 103 | Verified at 1440 + 390, both themes: charts render full-width, A/B end labels stay inside the plot, 0 overflow | PASS |
| 104 | `npm run build` passes (107 routes) | PASS |

Note: Chrome full-page captures can blank Recharts SVGs while the enlarged capture re-renders; viewport captures and the production build show the charts complete.

## Round 11 — 6 Dec 2026 (language switching: no broken charts, proper line breaks)

| # | Change | Result |
|---|---|---|
| 105 | Filmstrip label column sizes to its content (`auto`) with `whitespace-nowrap` — “Tue 25 Aug” stays on one line and the heatmap grid stays aligned in EN (was wrapping to two lines in a fixed 62px column) | PASS |
| 106 | Tidal legend uses English camera names in EN (looked up from the camera table by id); Thai names in TH; nothing truncates | PASS |
| 107 | Chart geometry is language-invariant: chart widths measured before/after EN→TH→EN are identical (702/414; filmstrip 1078) | PASS |
| 108 | EN label casing fixed (`Average`, `Counted images`, `Peak`) | PASS |
| 109 | EN sweep, 5 pages × 1440 + 390: 0 overflow, 0 console errors | PASS |
| 110 | `npm run build` passes (107 routes) | PASS |

## Round 12 — 6 Dec 2026 (copy: proper sentences, deliberate line breaks)

| # | Change | Result |
|---|---|---|
| 111 | Overview lede split into two sentences with a deliberate line break: statement line, then the model line (`\n` + `whitespace-pre-line`) | PASS |
| 112 | Insights lede rewritten into two short statement lines (coverage, then threshold) | PASS |
| 113 | Finding descriptions (tidal / rain / lag / cluster, TH + EN) rewritten as short sentences, one clause per line, description column 42ch → 46ch; no mid-phrase orphans like “ค่าสุด/โต่ง” | PASS |
| 114 | Mobile theme/language controls use real 44px targets (replaced pseudo-element hit areas, which intercepted clicks) | PASS |
| 115 | Verified 1440 + 390: sentence-level breaks render as intended, 0 overflow, toggle clickable | PASS |
| 116 | `npm run build` passes (107 routes) | PASS |
| 117 | Finding copy tightened to ≤35-char Thai lines (lag 04, cluster 04) so no widow lines remain; EN lines trimmed to one line where they overflowed | PASS |

## Round 13 — 6 Dec 2026 (sidebar collapse, map affordances, Thai-first copy, completeness)

| # | Item | Result |
|---|---|---|
| 118 | Collapsible desktop sidebar: 232px ⇄ 66px icon rail, 220ms, persisted (`bkk-sidebar`), pre-paint attribute so no flash; icon-only nav with title/aria labels | PASS |
| 119 | Collapsed rail controls stack (theme + single TH/EN toggle), no overflow at 66px | PASS |
| 120 | Map: hover tooltip per camera (name · value) with hairline styling; `/` shortcut focuses search | PASS |
| 121 | Overview: peak and quiet hour facts under the hourly chart (e.g. สูงสุด 17:00 · 10.9) | PASS |
| 122 | Thai-first terminology pass: CCTV→กล้องวงจรปิด, fine-tune→ปรับจูน, repository→คลังโค้ด, ROI→พื้นที่นับ, MAE→ค่าคลาดเคลื่อนเฉลี่ย, bias→ความเอนเอียง, human review→การตรวจทานโดยมนุษย์, family-wise→แบบคิดรวมทุกกล้อง, Pearson r→สหสัมพันธ์เพียร์สัน, silhouette→ซิลูเอต, lag→เวลาหน่วง | PASS |
| 123 | Prose: forced line breaks removed, `text-wrap: balance` on ledes and finding descriptions — even lines in TH and EN, no orphan fragments | PASS |
| 124 | Completeness: styled 404 (bilingual), app error boundary with retry, favicon on the new palette, map loading skeleton, Open Graph metadata | PASS |
| 125 | `npm run lint` + `npm run build` pass (107 routes) | PASS |
| 126 | Sweep: 5 pages × 1440/390/320 (obsidian) + daylight spot checks — 0 overflow, 0 console errors | PASS |

## Round 14 — 6 Dec 2026 (command palette, theme reveal, equal-height rows)

| # | Item | Result |
|---|---|---|
| 127 | Command palette: ⌘K/Ctrl+K (sidebar + mobile buttons), page and camera search by name/id, ↑↓/Enter/Esc, scroll lock, glass panel | PASS |
| 128 | Theme toggle animates a circular reveal from the click point (View Transitions API); instant fallback; disabled under reduced motion | PASS |
| 129 | Overview daily/top-camera panels stretch to one height (454px both at 1440); weekday/weekend averages pinned to the bottom | PASS |
| 130 | Top-camera cluster column no longer truncates — labels wrap, 110px column | PASS |
| 131 | Mobile header search button present, no overflow at 390 | PASS |
| 132 | `npm run lint` + `npm run build` pass (107 routes) | PASS |
