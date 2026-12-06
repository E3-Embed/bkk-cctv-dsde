"use client";

import Link from "next/link";
import dashboard from "@/data/dashboard.json";
import type { DashboardData } from "@/lib/types";
import { useI18n } from "@/lib/i18n";
import { fmt } from "@/lib/format";
import { FilmStrip } from "@/components/overview/FilmStrip";
import { TopCameras } from "@/components/overview/OverviewPanels";
import { CityHourlyChart } from "@/components/charts/CityHourlyChart";
import { DailyBars } from "@/components/charts/DailyBars";
import { VehicleMix } from "@/components/charts/VehicleMix";
import { Panel, SectionHead } from "@/components/ui";

const data = dashboard as DashboardData;

export default function OverviewPage() {
  const { t } = useI18n();
  const { totals, hourly, daily, vehicleMix, coverageStatus } = data;

  const isWeekend = (date: string) => {
    const dow = new Date(`${date}T00:00:00Z`).getUTCDay();
    return dow === 0 || dow === 6;
  };
  const avgOf = (rows: typeof daily) =>
    rows.length ? rows.reduce((a, d) => a + d.vehicles, 0) / rows.length : 0;
  const weekdayAvg = avgOf(daily.filter((d) => !isWeekend(d.date)));
  const weekendAvg = avgOf(daily.filter((d) => isWeekend(d.date)));
  const coverage = fmt((totals.coverageOk / totals.coverageRows) * 100, 1);
  const fullHours = hourly.filter((h) => h.hour <= 20 && h.vehicles != null);
  const peakHour = fullHours.reduce((a, b) => ((b.vehicles ?? 0) > (a.vehicles ?? 0) ? b : a));
  const quietHour = fullHours.reduce((a, b) => ((b.vehicles ?? 0) < (a.vehicles ?? 0) ? b : a));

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
            right={<span className="num text-[11px] text-faint">06:00–20:00</span>}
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
