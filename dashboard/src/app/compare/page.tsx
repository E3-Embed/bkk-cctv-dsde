"use client";

import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import { Suspense, useMemo } from "react";
import dashboard from "@/data/dashboard.json";
import hoursJson from "@/data/hours.json";
import type { Camera, CameraSeries, DashboardData } from "@/lib/types";
import { useI18n } from "@/lib/i18n";
import { cameraName, fmt } from "@/lib/format";
import { Panel, SectionHead, ClusterDot } from "@/components/ui";
import { CompareChart } from "@/components/charts/CompareChart";
import { C } from "@/lib/theme";

const data = dashboard as DashboardData;
const hours = hoursJson as unknown as {
  dates: string[];
  hoursByCamera: Record<string, CameraSeries[]>;
};

const byId = new Map(data.cameras.map((c) => [c.id, c]));
const NO_SERIES: CameraSeries[] = [];
const clusters = new Map(data.clusters.map((c) => [c.id, c]));

function peakOf(series: CameraSeries[]) {
  const rows = series.filter((r) => r[1] <= 20 && r[6] != null);
  if (!rows.length) return { hour: 0, value: 0 };
  const peak = rows.reduce((a, b) => ((b[6] ?? 0) > (a[6] ?? 0) ? b : a));
  return { hour: peak[1], value: peak[6] ?? 0 };
}

export default function ComparePage() {
  return (
    <Suspense fallback={null}>
      <CompareInner />
    </Suspense>
  );
}

function CompareInner() {
  const { t, lang } = useI18n();
  const params = useSearchParams();
  const router = useRouter();

  const fallbackA = data.cameras[0]?.id ?? 11;
  const a = Number(params.get("a")) || fallbackA;
  const b = Number(params.get("b")) || (data.cameras[1]?.id ?? 18);
  const camA = byId.get(a) ?? byId.get(fallbackA)!;
  const camB = byId.get(b) ?? byId.get(fallbackA)!;

  const seriesA = hours.hoursByCamera[String(camA.id)] ?? NO_SERIES;
  const seriesB = hours.hoursByCamera[String(camB.id)] ?? NO_SERIES;
  const peakA = useMemo(() => peakOf(seriesA), [seriesA]);
  const peakB = useMemo(() => peakOf(seriesB), [seriesB]);

  const setPair = (nextA: number, nextB: number) => {
    router.replace(`/compare?a=${nextA}&b=${nextB}`, { scroll: false });
  };

  const options = useMemo(
    () =>
      [...data.cameras]
        .sort((x, y) => (y.meanVehicles ?? 0) - (x.meanVehicles ?? 0))
        .map((c) => ({ id: c.id, label: `${cameraName(c, lang)} · #${c.id}` })),
    [lang],
  );

  const card = (camera: Camera, label: string, color: string, peak: { hour: number; value: number }) => {
    const cluster = camera.cluster ? clusters.get(camera.cluster) : null;
    return (
      <div className="border-t border-line pt-3">
        <div className="flex items-baseline justify-between gap-2">
          <span className="flex items-center gap-2 text-[11px] text-faint">
            <span className="h-[2px] w-4" style={{ background: color }} />
            <span className="num text-ink">{label}</span>
          </span>
          <span className="num text-[11px] text-faint">#{camera.id}</span>
        </div>
        <Link
          href={`/camera/${camera.id}`}
          className="mt-1 block text-[13px] leading-snug text-ink hover:text-blue"
        >
          {cameraName(camera, lang)}
        </Link>
        <div className="mt-2 grid grid-cols-3 gap-2 text-[11px]">
          <span>
            <span className="block text-faint">{t("common.average")}</span>
            <span className="num text-ink">{fmt(camera.meanVehicles, 1)}</span>
          </span>
          <span>
            <span className="block text-faint">{t("common.peak")}</span>
            <span className="num text-ink">
              {String(peak.hour).padStart(2, "0")}:00 · {fmt(peak.value, 1)}
            </span>
          </span>
          <span>
            <span className="block text-faint">{t("camera.usableShare")}</span>
            <span className="num text-ink">{fmt(camera.usablePct, 1)}%</span>
          </span>
        </div>
        {cluster ? (
          <div className="mt-2 flex items-center gap-1.5 text-[11px] text-muted">
            <ClusterDot cluster={cluster.id} size={7} />
            {lang === "th" ? cluster.labelTh : cluster.labelEn}
          </div>
        ) : null}
      </div>
    );
  };

  return (
    <div className="flex flex-col gap-8">
      <header data-tour="hero">
        <h1 className="max-w-[24ch] text-[clamp(26px,3.8vw,42px)] font-medium leading-[1.15] tracking-[-0.015em]">
          {t("compare.title")}
        </h1>
        <p className="mt-3 max-w-[62ch] text-balance text-[13px] leading-relaxed text-muted">
          {t("compare.lede")}
        </p>
      </header>

      <section className="grid gap-4 sm:grid-cols-2" data-tour="pickers">
        <label className="block">
          <span className="mb-1.5 flex items-center gap-2 text-[11px] text-faint">
            <span className="h-[2px] w-4" style={{ background: C.amber }} />
            {t("compare.cameraA")}
          </span>
          <select
            value={camA.id}
            onChange={(e) => setPair(Number(e.target.value), camB.id)}
            className="min-h-[40px] w-full rounded-[8px] border border-line bg-panel px-2.5 text-[12px] text-ink"
          >
            {options.map((o) => (
              <option key={o.id} value={o.id}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <label className="block">
          <span className="mb-1.5 flex items-center gap-2 text-[11px] text-faint">
            <span className="h-[2px] w-4" style={{ background: C.steel1 }} />
            {t("compare.cameraB")}
          </span>
          <select
            value={camB.id}
            onChange={(e) => setPair(camA.id, Number(e.target.value))}
            className="min-h-[40px] w-full rounded-[8px] border border-line bg-panel px-2.5 text-[12px] text-ink"
          >
            {options.map((o) => (
              <option key={o.id} value={o.id}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
      </section>

      <Panel className="p-5 sm:p-6" data-tour="chart">
        <SectionHead title={t("compare.hourly")} desc={t("compare.hint")} />
        <div className="mt-4">
          <CompareChart seriesA={seriesA} seriesB={seriesB} />
        </div>
      </Panel>

      <Panel className="p-5 sm:p-6" data-tour="summary">
        <SectionHead title={t("compare.summary")} />
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {card(camA, "A", C.amber, peakA)}
          {card(camB, "B", C.steel1, peakB)}
        </div>
      </Panel>
    </div>
  );
}
