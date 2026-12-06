"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import dashboard from "@/data/dashboard.json";
import type { DashboardData } from "@/lib/types";
import { useI18n } from "@/lib/i18n";
import { fmt, fmtDayShort, fmtInt } from "@/lib/format";
import { FilmStrip } from "@/components/overview/FilmStrip";
import { TopCameras } from "@/components/overview/OverviewPanels";
import { CityHourlyChart } from "@/components/charts/CityHourlyChart";
import { DailyBars } from "@/components/charts/DailyBars";
import { VehicleMix } from "@/components/charts/VehicleMix";
import { Panel, SectionHead } from "@/components/ui";

const data = dashboard as DashboardData;

const HOURS = Array.from({ length: 16 }, (_, i) => i + 6);
const VEHICLE_KEYS = ["car", "motorcycle", "bus", "truck"] as const;
type Cell = DashboardData["dayHour"][number];

/** ค่าเฉลี่ยถ่วงด้วยจำนวนกล้อง-ชั่วโมง = ค่าเฉลี่ยของทุกกล้อง-ชั่วโมงในช่วงนั้น */
function wmean(cells: Cell[], key: "v" | (typeof VEHICLE_KEYS)[number]) {
  const n = cells.reduce((a, c) => a + c.n, 0);
  return n ? cells.reduce((a, c) => a + c[key] * c.n, 0) / n : null;
}

export default function OverviewPage() {
  const { t, lang } = useI18n();
  const { totals, coverageStatus } = data;

  const allDays = data.daily.map((d) => d.index);
  const [days, setDays] = useState<number[]>(allDays);
  const [hourFrom, setHourFrom] = useState(6);
  const [hourTo, setHourTo] = useState(21);
  const isFiltered = days.length !== allDays.length || hourFrom !== 6 || hourTo !== 21;

  const isWeekend = (date: string) => {
    const dow = new Date(`${date}T00:00:00Z`).getUTCDay();
    return dow === 0 || dow === 6;
  };
  const weekdayIdx = data.daily.filter((d) => !isWeekend(d.date)).map((d) => d.index);
  const weekendIdx = data.daily.filter((d) => isWeekend(d.date)).map((d) => d.index);
  const sameSet = (a: number[], b: number[]) => a.length === b.length && a.every((x) => b.includes(x));

  const toggleDay = (i: number) =>
    setDays((cur) => (cur.includes(i) ? (cur.length > 1 ? cur.filter((x) => x !== i) : cur) : [...cur, i].sort()));

  const { cells, hourly, daily, vehicleMix } = useMemo(() => {
    const cells = data.dayHour.filter((c) => days.includes(c.d) && c.h >= hourFrom && c.h <= hourTo);
    const hourly = HOURS.filter((h) => h >= hourFrom && h <= hourTo).map((hour) => {
      const hc = cells.filter((c) => c.h === hour);
      const base = data.hourly.find((h) => h.hour === hour)!;
      return {
        ...base,
        vehicles: wmean(hc, "v"),
        car: wmean(hc, "car"),
        motorcycle: wmean(hc, "motorcycle"),
        bus: wmean(hc, "bus"),
        truck: wmean(hc, "truck"),
        cameraHours: hc.reduce((a, c) => a + c.n, 0),
        images: hc.reduce((a, c) => a + c.images, 0),
      };
    });
    const daily = data.daily
      .filter((d) => days.includes(d.index))
      .map((d) => {
        const dc = cells.filter((c) => c.d === d.index);
        return { ...d, vehicles: wmean(dc, "v") ?? 0, images: dc.reduce((a, c) => a + c.images, 0) };
      });
    const sums = Object.fromEntries(VEHICLE_KEYS.map((k) => [k, wmean(cells, k) ?? 0]));
    const total = VEHICLE_KEYS.reduce((a, k) => a + sums[k], 0);
    const vehicleMix = VEHICLE_KEYS.map((key) => ({
      key,
      value: sums[key],
      share: total ? (sums[key] / total) * 100 : 0,
    }));
    return { cells, hourly, daily, vehicleMix };
  }, [days, hourFrom, hourTo]);

  const avgAll = wmean(cells, "v");
  const weekAvg = wmean(data.dayHour, "v");
  const imagesUsed = cells.reduce((a, c) => a + c.images, 0);
  const cameraHoursUsed = cells.reduce((a, c) => a + c.n, 0);

  const avgOf = (rows: typeof daily) =>
    rows.length ? rows.reduce((a, d) => a + d.vehicles, 0) / rows.length : null;
  const weekdayAvg = avgOf(daily.filter((d) => !isWeekend(d.date)));
  const weekendAvg = avgOf(daily.filter((d) => isWeekend(d.date)));
  const coverage = fmt((totals.coverageOk / totals.coverageRows) * 100, 1);
  // 21:00 มีภาพเพียง 1 เฟรมต่อกล้อง จึงไม่ใช้ตัดสินชั่วโมงสูงสุด/ต่ำสุด เว้นแต่เลือกไว้ชั่วโมงเดียว
  const judged = hourly.filter((h) => h.vehicles != null && (h.hour <= 20 || hourFrom === 21));
  const fullHours = judged.length ? judged : hourly;
  const peakHour = fullHours.reduce((a, b) => ((b.vehicles ?? 0) > (a.vehicles ?? 0) ? b : a), fullHours[0]);
  const quietHour = fullHours.reduce((a, b) => ((b.vehicles ?? 0) < (a.vehicles ?? 0) ? b : a), fullHours[0]);
  const hh = (h: number) => `${String(h).padStart(2, "0")}:00`;
  const chip = (on: boolean) =>
    `rounded-[8px] border px-3 py-1.5 text-[12px] transition-colors ${
      on ? "border-blue bg-blue/10 text-blue" : "border-line text-muted hover:border-line-strong hover:text-ink"
    }`;

  return (
    <div className="flex flex-col gap-8 sm:gap-10">
      {/* Hero — editorial, sits directly on the canvas */}
      <section className="reveal">
        <h1 className="max-w-[26ch] text-[clamp(30px,4.6vw,54px)] font-medium leading-[1.1] tracking-[-0.015em] text-ink">
          {t("overview.title")}
        </h1>
        <p className="mt-4 max-w-[64ch] text-balance text-[13.5px] leading-relaxed text-muted">
          {t("overview.lede")}
        </p>
        <div className="draw-line mt-6" aria-hidden />
      </section>

      {/* Filter bar + KPI — ตัวกรองแบบ BI ทุกตัวเลขด้านล่างคำนวณใหม่ */}
      <Panel className="p-5 sm:p-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="flex flex-col gap-2">
            <span className="text-[11px] uppercase tracking-[0.08em] text-faint">{t("filter.days")}</span>
            <div className="flex flex-wrap gap-2">
              <button type="button" className={chip(days.length === allDays.length)} onClick={() => setDays(allDays)}>
                {t("filter.all")}
              </button>
              <button type="button" className={chip(sameSet(days, weekdayIdx))} onClick={() => setDays(weekdayIdx)}>
                {t("overview.weekday")}
              </button>
              <button type="button" className={chip(sameSet(days, weekendIdx))} onClick={() => setDays(weekendIdx)}>
                {t("overview.weekend")}
              </button>
              <span className="mx-1 w-px self-stretch bg-line" aria-hidden />
              {data.daily.map((d) => (
                <button
                  key={d.index}
                  type="button"
                  aria-pressed={days.includes(d.index)}
                  className={chip(days.includes(d.index) && days.length !== allDays.length)}
                  onClick={() => (days.length === allDays.length ? setDays([d.index]) : toggleDay(d.index))}
                >
                  {fmtDayShort(d.date, lang)}
                </button>
              ))}
            </div>
          </div>
          <div className="flex flex-wrap items-end gap-3">
            <label className="flex flex-col gap-2">
              <span className="text-[11px] uppercase tracking-[0.08em] text-faint">{t("filter.hours")}</span>
              <span className="flex items-center gap-2 text-[12px] text-muted">
                <select
                  className="num rounded-[8px] border border-line bg-panel px-2 py-1.5 text-ink"
                  value={hourFrom}
                  onChange={(e) => {
                    const v = Number(e.target.value);
                    setHourFrom(v);
                    if (v > hourTo) setHourTo(v);
                  }}
                >
                  {HOURS.map((h) => (
                    <option key={h} value={h}>{hh(h)}</option>
                  ))}
                </select>
                {t("filter.to")}
                <select
                  className="num rounded-[8px] border border-line bg-panel px-2 py-1.5 text-ink"
                  value={hourTo}
                  onChange={(e) => {
                    const v = Number(e.target.value);
                    setHourTo(v);
                    if (v < hourFrom) setHourFrom(v);
                  }}
                >
                  {HOURS.map((h) => (
                    <option key={h} value={h}>{hh(h)}</option>
                  ))}
                </select>
              </span>
            </label>
            {isFiltered && (
              <button
                type="button"
                className="rounded-[8px] px-3 py-1.5 text-[12px] text-muted underline-offset-4 hover:text-blue hover:underline"
                onClick={() => {
                  setDays(allDays);
                  setHourFrom(6);
                  setHourTo(21);
                }}
              >
                {t("filter.reset")}
              </button>
            )}
          </div>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-px overflow-hidden rounded-[10px] border border-line bg-line lg:grid-cols-4">
          {[
            {
              label: t("kpi.avg"),
              value: fmt(avgAll, 1),
              unit: t("common.vehiclesPerImage"),
              note: isFiltered ? t("kpi.vsWeek", { n: fmt(weekAvg, 1) }) : "",
            },
            {
              label: t("kpi.peak"),
              value: peakHour ? hh(peakHour.hour) : "–",
              unit: "",
              note: peakHour ? `${fmt(peakHour.vehicles, 1)} ${t("common.vehiclesPerImage")}` : "",
            },
            { label: t("kpi.images"), value: fmtInt(imagesUsed), unit: "", note: "" },
            { label: t("kpi.cameraHours"), value: fmtInt(cameraHoursUsed), unit: "", note: "" },
          ].map((k) => (
            <div key={k.label} className="bg-panel px-5 py-4">
              <div className="text-[12px] text-faint">{k.label}</div>
              <div className="num mt-1 text-[32px] leading-none text-ink">
                {k.value}
                {k.unit && <span className="ml-2 text-[12px] text-faint">{k.unit}</span>}
              </div>
              <div className="mt-1.5 h-[14px] text-[11px] text-faint">{k.note}</div>
            </div>
          ))}
        </div>
        <p className="mt-3 text-[11px] text-faint">{t("filter.note")}</p>
      </Panel>

      {/* Coverage filmstrip — the signature visual */}
      <Panel className="overflow-hidden">
        <div className="px-5 py-5 sm:px-7 sm:py-6">
          <FilmStrip heatmap={data.heatmap} dates={daily} />
        </div>
      </Panel>

      {/* Hourly story + mix */}
      <section className="grid gap-4 lg:grid-cols-3">
        <Panel className="p-5 sm:p-6 lg:col-span-2">
          <SectionHead
            title={t("overview.hourlyTitle")}
            desc={t("overview.hourlyDesc")}
            right={<span className="num text-[11px] text-faint">{hh(hourFrom)}–{hh(Math.min(hourTo, 20))}</span>}
          />
          <div className="mt-4">
            <CityHourlyChart data={hourly} />
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-[11px] text-faint">
            <span>
              {t("common.peak")}{" "}
              <span className="num text-ink">{String(peakHour.hour).padStart(2, "0")}:00</span> ·{" "}
              {fmt(peakHour.vehicles, 1)} {t("common.vehiclesPerImage")}
            </span>
            <span>
              {t("common.low")}{" "}
              <span className="num text-ink">{String(quietHour.hour).padStart(2, "0")}:00</span> ·{" "}
              {fmt(quietHour.vehicles, 1)} {t("common.vehiclesPerImage")}
            </span>
          </div>
        </Panel>
        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("overview.mixTitle")} desc={t("overview.mixDesc")} />
          <div className="mt-4">
            <VehicleMix data={vehicleMix} />
          </div>
        </Panel>
      </section>

      {/* Daily rhythm + top cameras */}
      <section className="grid gap-4 lg:grid-cols-12">
        <Panel className="flex flex-col p-5 sm:p-6 lg:col-span-5">
          <SectionHead
            title={t("overview.dailyTitle")}
            desc={t("overview.dailyDesc")}
            right={
              <div className="flex items-center gap-3 text-[11px] text-faint">
                <span className="flex items-center gap-1.5">
                  <span className="h-[7px] w-[7px] bg-steel2" />
                  {t("overview.weekday")}
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="h-[7px] w-[7px] bg-weekend" />
                  {t("overview.weekend")}
                </span>
              </div>
            }
          />
          <div className="mt-4">
            <DailyBars data={daily} />
          </div>
          <div className="mt-auto grid grid-cols-2 gap-4 border-t border-line pt-3">
            <div>
              <div className="text-[11px] text-faint">{t("overview.weekdayAvg")}</div>
              <div className="num mt-0.5 text-[18px] leading-none text-ink">
                {fmt(weekdayAvg, 1)}
                <span className="ml-1.5 text-[11px] text-faint">{t("common.vehiclesPerImage")}</span>
              </div>
            </div>
            <div>
              <div className="text-[11px] text-faint">{t("overview.weekendAvg")}</div>
              <div className="num mt-0.5 text-[18px] leading-none text-ink">
                {fmt(weekendAvg, 1)}
                <span className="ml-1.5 text-[11px] text-faint">{t("common.vehiclesPerImage")}</span>
              </div>
            </div>
          </div>
        </Panel>
        <Panel className="flex flex-col p-5 sm:p-6 lg:col-span-7">
          <SectionHead
            title={t("overview.topTitle")}
            desc={t("overview.topDesc")}
            right={
              <Link href="/map" className="link-underline text-[11px] text-muted hover:text-blue">
                {t("nav.map")}
              </Link>
            }
          />
          <div className="mt-3 flex-1">
            <TopCameras cameras={data.cameras} clusters={data.clusters} />
          </div>
        </Panel>
      </section>

      {/* One-line quality footnote */}
      <p className="border-t border-line pt-4 text-[11px] leading-relaxed text-faint">
        {t("overview.qualityLine", { n: coverage, ok: coverageStatus.ok ?? 0 })}{" "}
        <Link href="/insights" className="link-underline text-muted hover:text-blue">
          {t("nav.insights")}
        </Link>
      </p>
    </div>
  );
}
