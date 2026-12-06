"use client";

import Link from "next/link";
import dashboard from "@/data/dashboard.json";
import type { DashboardData } from "@/lib/types";
import { useI18n } from "@/lib/i18n";
import { cameraName, fmt, fmtDateRange, fmtHour, fmtRho } from "@/lib/format";
import { Panel, SectionHead } from "@/components/ui";
import { TidalChart } from "@/components/charts/TidalChart";
import { RainChart } from "@/components/charts/RainChart";
import { LagChart } from "@/components/charts/LagChart";
import { ClusterSmall } from "@/components/charts/ClusterSmall";
import { CityPmChart, RhoHistogram } from "@/components/charts/ExternalCharts";

const data = dashboard as DashboardData;

function Finding({
  n,
  title,
  desc,
  flip = false,
  children,
}: {
  n: string;
  title: string;
  desc: string;
  flip?: boolean;
  children: React.ReactNode;
}) {
  return (
    <section className="grid gap-6 border-t border-line pt-8 lg:grid-cols-12 lg:items-center lg:gap-8">
      <div className={`min-w-0 lg:col-span-4 ${flip ? "lg:order-2" : ""}`}>
        <div className="flex items-center gap-3">
          <span className="num text-[11px] text-amber">{n}</span>
          <span className="h-px w-8 bg-line-strong" />
        </div>
        <h2 className="mt-3 text-[clamp(20px,2.6vw,27px)] font-medium leading-[1.2] tracking-[-0.01em]">
          {title}
        </h2>
        <p className="mt-3 max-w-[46ch] text-balance text-[13px] leading-relaxed text-muted">{desc}</p>
      </div>
      <div className={`min-w-0 lg:col-span-8 ${flip ? "lg:order-1" : ""}`}>{children}</div>
    </section>
  );
}

export default function InsightsPage() {
  const { t, lang } = useI18n();
  const tidal = data.tidalPairs;
  const rain = data.rain.rows;
  const significant = rain.find((r) => r.significant);
  const topLag = data.lag[0];
  const ext = data.external;
  const topTraffy = [...data.cameras]
    .filter((c) => c.traffyTraffic != null)
    .sort((a, b) => (b.traffyTraffic ?? 0) - (a.traffyTraffic ?? 0) || (b.traffyAll ?? 0) - (a.traffyAll ?? 0))
    .slice(0, 5);
  const traffyMax = topTraffy[0]?.traffyTraffic || 1;
  const extFinding = t(Math.abs(ext.rho.median) < 0.1 ? "ext.findingFlat" : "ext.findingTrend", {
    median: fmtRho(ext.rho.median),
    pos: ext.rho.positive,
    n: ext.rho.cameras,
  });

  return (
    <div className="flex flex-col gap-8">
      <header>
        <h1 className="max-w-[24ch] text-[clamp(26px,3.8vw,42px)] font-medium leading-[1.15] tracking-[-0.015em]">
          {t("insights.title")}
        </h1>
        <p className="mt-3 max-w-[68ch] text-balance text-[13px] leading-relaxed text-muted">
          {t("insights.lede")}
        </p>
      </header>

      <Finding n="01" title={t("tidal.title")} desc={t("tidal.desc")}>
        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("tidal.chartTitle")} desc={t("tidal.select")} />
          <div className="mt-4">
            <TidalChart pairs={tidal} cameras={data.cameras} />
          </div>
        </Panel>
      </Finding>

      <Finding n="02" title={t("rain.title")} desc={t("rain.desc")} flip>
        <Panel className="p-5 sm:p-6">
          <SectionHead
            title={t("rain.chartTitle")}
            right={
              <div className="text-right">
                <div className="num text-[20px] leading-none text-ink">
                  {fmt(data.rain.median, 2)}
                </div>
                <div className="mt-0.5 text-[11px] text-faint">{t("rain.median")}</div>
              </div>
            }
          />
          <div className="mt-4">
            <RainChart rows={rain} />
          </div>
          <p className="mt-3 border-t border-line pt-3 text-[11px] leading-relaxed text-muted">
            {significant
              ? `#${significant.id} · ${lang === "th" ? significant.name : significant.nameEn} · ${
                  significant.effect > 0 ? "+" : ""
                }${significant.effect} · p=${significant.pFam}`
              : t("rain.notSignificant")}
          </p>
        </Panel>
      </Finding>

      <Finding n="03" title={t("lag.title")} desc={t("lag.desc")}>
        <Panel className="p-5 sm:p-6">
          <SectionHead
            title={t("lag.chartTitle")}
            right={
              <span className="num text-[11px] text-faint">
                n = {topLag?.bins ?? 0} {t("lag.bins")}
              </span>
            }
          />
          <div className="mt-4">
            <LagChart rows={data.lag} />
          </div>
          {topLag ? (
            <p className="mt-3 border-t border-line pt-3 text-[11px] leading-relaxed text-muted">
              {lang === "th"
                ? `สูงสุด r=${fmt(topLag.r, 3)} ที่เวลาหน่วง ${topLag.lag} นาที · #${topLag.upstream} → #${topLag.downstream}`
                : `Peak r=${fmt(topLag.r, 3)} at lag ${topLag.lag} min · #${topLag.upstream} → #${topLag.downstream}`}
            </p>
          ) : null}
        </Panel>
      </Finding>

      <Finding n="04" title={t("cluster.title")} desc={t("cluster.desc")} flip>
        <Panel className="p-5 sm:p-6">
          <SectionHead
            title={t("cluster.chartTitle")}
            desc={t("cluster.profileUnit")}
            right={
              <Link href="/map" className="link-underline text-[11px] text-muted hover:text-blue">
                {t("nav.map")}
              </Link>
            }
          />
          <div className="mt-4">
            <ClusterSmall clusters={data.clusters} />
          </div>
        </Panel>
      </Finding>

      <section id="external" className="flex scroll-mt-24 flex-col gap-6 border-t border-line pt-8">
        <div className="grid gap-6 lg:grid-cols-12 lg:items-end lg:gap-8">
          <div className="min-w-0 lg:col-span-7">
            <div className="flex items-center gap-3">
              <span className="text-[11px] text-amber">{t("ext.sectionTag")}</span>
              <span className="h-px w-8 bg-line-strong" />
            </div>
            <h2 className="mt-3 text-[clamp(20px,2.6vw,27px)] font-medium leading-[1.2] tracking-[-0.01em]">
              {t("ext.sectionTitle")}
            </h2>
            <p className="mt-3 max-w-[60ch] text-balance text-[13px] leading-relaxed text-muted">
              {t("ext.sectionDesc")}
            </p>
            <p className="mt-2 max-w-[60ch] text-balance text-[13px] leading-relaxed text-ink">{extFinding}</p>
          </div>
          <div className="grid grid-cols-3 border-y border-line lg:col-span-5 sm:divide-x sm:divide-line">
            {[
              { label: t("ext.statRho"), value: fmtRho(ext.rho.median), note: `${fmtRho(ext.rho.min)} … ${fmtRho(ext.rho.max)}` },
              { label: t("ext.statPositive"), value: `${ext.rho.positive}`, note: `/ ${ext.rho.cameras} ${t("common.cameras")}` },
              {
                label: t("ext.statTraffy"),
                value: `${ext.traffy.medianAll}`,
                note: `${t("ext.traffic")} ${ext.traffy.medianTraffic}`,
              },
            ].map((s) => (
              <div key={s.label} className="min-w-0 py-4 pr-3 sm:px-4">
                <div className="text-[11px] text-muted">{s.label}</div>
                <div className="num mt-1 text-[26px] leading-none text-ink">{s.value}</div>
                <div className="num mt-1 text-[11px] text-faint">{s.note}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="grid gap-4 lg:grid-cols-12">
          <Panel className="p-5 sm:p-6 lg:col-span-5">
            <SectionHead title={t("ext.cityTitle")} desc={t("ext.cityDesc")} />
            <div className="mt-4">
              <CityPmChart data={ext.hourly} />
            </div>
          </Panel>
          <Panel className="p-5 sm:p-6 lg:col-span-4">
            <SectionHead title={t("ext.rhoTitle")} desc={t("ext.rhoDesc")} />
            <div className="mt-4">
              <RhoHistogram rho={ext.rho} />
            </div>
          </Panel>
          <Panel className="p-5 sm:p-6 lg:col-span-3">
            <SectionHead title={t("ext.traffyTitle")} desc={t("ext.traffyDesc")} />
            <ol className="mt-5 flex flex-col gap-3">
              {topTraffy.map((c) => (
                <li key={c.id}>
                  <Link href={`/camera/${c.id}`} className="group block">
                    <div className="flex items-baseline justify-between gap-3 text-[11.5px]">
                      <span className="min-w-0 truncate text-muted group-hover:text-blue">
                        <span className="num text-faint">#{c.id}</span> {cameraName(c, lang)}
                      </span>
                      <span className="num shrink-0 text-ink">{c.traffyTraffic}</span>
                    </div>
                    <div className="mt-1 h-[5px] w-full bg-line/60">
                      <div
                        className="h-full"
                        style={{ width: `${((c.traffyTraffic ?? 0) / traffyMax) * 100}%`, background: "var(--color-steel1)" }}
                      />
                    </div>
                  </Link>
                </li>
              ))}
            </ol>
            <p className="mt-4 text-[11px] text-faint">
              {t("ext.traffyMedian", { all: ext.traffy.medianAll, traffic: ext.traffy.medianTraffic })}
            </p>
          </Panel>
        </div>
        <p className="text-[11px] leading-relaxed text-muted">
          {t("ext.caveat")} {t("ext.pmRange", { lo: fmt(ext.pm25Range[0], 1), hi: fmt(ext.pm25Range[1], 1) })} ·{" "}
          {t("ext.traffyCaveat")}
        </p>
      </section>

      <p className="border-t border-line pt-4 text-[11px] leading-relaxed text-faint">
        {fmtHour(6)}–{fmtHour(21)} ICT ·{" "}
        {fmtDateRange(data.source.dates.from, data.source.dates.to, lang)} · 99{" "}
        {t("common.cameras")} · {t("footer.note")}
      </p>
    </div>
  );
}
