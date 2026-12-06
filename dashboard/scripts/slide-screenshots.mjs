/**
 * แคปหน้าจอ dashboard ขนาด 1920×1080 สำหรับสไลด์ ไว้ที่ docs/figures/slides/
 *
 * ต้องรัน production server ก่อน (npm run build && npm start) แล้วติดตั้ง Playwright แบบไม่บันทึกลง package.json:
 *   npm i --no-save playwright && npx playwright install chromium
 *   node scripts/slide-screenshots.mjs [http://localhost:3000] [daylight|obsidian] [th|en]
 */
import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const [base = "http://localhost:3000", theme = "daylight", lang = "th"] = process.argv.slice(2);
const out = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..", "docs", "figures", "slides");
mkdirSync(out, { recursive: true });

// [ชื่อไฟล์, route, selector ที่ต้องเลื่อนไปให้อยู่บนสุด]
const shots = [
  ["dashboard_overview", "/"],
  ["dashboard_map", "/map"],
  ["dashboard_camera_395", "/camera/395"],
  ["dashboard_camera_150", "/camera/150"],
  ["dashboard_insights_tidal", "/insights", "section:has(> div span.num.text-amber)"],
  ["dashboard_insights_pm25", "/insights", "#external"],
];

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
await context.addInitScript(
  ([t, l]) => {
    localStorage.setItem("bkk-theme", t);
    localStorage.setItem("bkk-cctv-lang", l);
  },
  [theme, lang],
);
const page = await context.newPage();
for (const [name, route, anchor] of shots) {
  await page.goto(base + route, { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "::-webkit-scrollbar{display:none} html{scrollbar-width:none}" });
  if (anchor) {
    await page.evaluate((selector) => {
      const el = document.querySelector(selector);
      if (el) window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 24);
    }, anchor);
  }
  await page.mouse.move(1919, 1079); // ไม่ให้ tooltip หรือ hover ค้างในภาพ
  await page.waitForTimeout(1500);
  const suffix = theme === "daylight" && lang === "th" ? "" : `_${theme}_${lang}`;
  await page.screenshot({ path: resolve(out, `${name}${suffix}.png`) });
  console.log(`saved ${name}${suffix}.png`);
}
await browser.close();
