"use client";

import Link from "next/link";
import dashboard from "@/data/dashboard.json";
import type { DashboardData } from "@/lib/types";
import { useI18n } from "@/lib/i18n";
import { fmt, fmtDateRange, fmtHour } from "@/lib/format";
import { Panel, SectionHead } from "@/components/ui";
import { TidalChart } from "@/components/charts/TidalChart";
import { RainChart } from "@/components/charts/RainChart";
import { LagChart } from "@/components/charts/LagChart";
import { ClusterSmall } from "@/components/charts/ClusterSmall";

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

      <p className="border-t border-line pt-4 text-[11px] leading-relaxed text-faint">
        {fmtHour(6)}–{fmtHour(21)} ICT ·{" "}
        {fmtDateRange(data.source.dates.from, data.source.dates.to, lang)} · 99{" "}
        {t("common.cameras")} · {t("footer.note")}
      </p>
    </div>
  );
}
