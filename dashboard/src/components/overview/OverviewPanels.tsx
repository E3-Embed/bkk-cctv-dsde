"use client";

import Link from "next/link";
import { useI18n } from "@/lib/i18n";
import { cameraName, fmt } from "@/lib/format";
import { CLUSTER_COLORS } from "@/lib/theme";
import type { Camera, Cluster } from "@/lib/types";
import { ClusterDot } from "@/components/ui";

export function TopCameras({
  cameras,
  clusters,
}: {
  cameras: Camera[];
  clusters: Cluster[];
}) {
  const { t, lang } = useI18n();
  const byId = new Map(clusters.map((c) => [c.id, c]));
  const rows = [...cameras]
    .filter((c) => c.meanVehicles != null)
    .sort((a, b) => (b.meanVehicles ?? 0) - (a.meanVehicles ?? 0))
    .slice(0, 5);

  return (
    <div>
      <div className="grid grid-cols-[28px_1fr_64px] sm:grid-cols-[28px_1fr_110px_78px] gap-2 pb-2 text-[11px] text-faint">
        <span />
        <span>{t("common.camera")}</span>
        <span className="hidden sm:block">{t("common.cluster")}</span>
        <span className="text-right">{t("common.vehiclesPerImage")}</span>
      </div>
      <div className="border-t border-line">
        {rows.map((c, i) => {
          const cluster = c.cluster ? byId.get(c.cluster) : null;
          return (
            <Link
              key={c.id}
              href={`/camera/${c.id}`}
              className="group grid grid-cols-[28px_1fr_64px] sm:grid-cols-[28px_1fr_110px_78px] items-center gap-2 border-b border-line/70 py-2.5 transition-colors hover:bg-panel2/60"
            >
              <span className="num text-[11px] text-faint">{String(i + 1).padStart(2, "0")}</span>
              <span className="min-w-0">
                <span className="block text-[12.5px] leading-snug text-ink group-hover:text-blue">
                  {cameraName(c, lang)}
                </span>
                <span className="num text-[11px] text-faint">#{c.id}</span>
              </span>
              <span className="hidden items-center gap-1.5 sm:flex">
                {cluster ? (
                  <>
                    <ClusterDot cluster={cluster.id} size={7} />
                    <span className="text-[11px] leading-tight text-muted">
                      {lang === "th" ? cluster.labelTh : cluster.labelEn}
                    </span>
                  </>
                ) : null}
              </span>
              <span className="num text-right text-[13px] text-ink">
                {fmt(c.meanVehicles, 1)}
              </span>
            </Link>
          );
        })}
      </div>
    </div>
  );
}

function Sparkline({ values, color }: { values: number[]; color: string }) {
  const width = 104;
  const height = 26;
  const max = Math.max(...values);
  const min = Math.min(...values);
  const pts = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * width;
      const y = height - 2 - ((v - min) / (max - min || 1)) * (height - 4);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden>
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.5" />
      <circle
        cx={width}
        cy={height - 2 - ((values[values.length - 1] - min) / (max - min || 1)) * (height - 4)}
        r="1.8"
        fill={color}
      />
    </svg>
  );
}

export function ClusterSummary({ clusters }: { clusters: Cluster[] }) {
  const { t, lang } = useI18n();

  return (
    <div className="grid grid-cols-1 gap-0 sm:grid-cols-3">
      {clusters.map((c) => {
        const peak = c.profile.reduce((a, b) => (b.value > a.value ? b : a));
        return (
          <Link
            key={c.id}
            href={`/map?cluster=${c.id}`}
            className="group flex items-start gap-3 border-b border-line/70 py-3 transition-colors last:border-b-0 hover:bg-panel2/40 sm:border-b-0 sm:border-r sm:px-4 sm:py-2 sm:first:pl-0 sm:last:border-r-0 sm:last:pr-0"
          >
            <span
              className="mt-1 h-[3px] w-6 shrink-0"
              style={{ background: CLUSTER_COLORS[c.id] }}
            />
            <div className="min-w-0 flex-1">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-[13px] text-ink group-hover:text-blue">
                  {lang === "th" ? c.labelTh : c.labelEn}
                </span>
                <span className="num text-[11px] text-faint">
                  {c.count} {t("common.cameras")}
                </span>
              </div>
              <div className="mt-1.5 flex items-end justify-between gap-3">
                <div>
                  <div className="num text-[18px] leading-none text-ink">
                    {fmt(c.meanVehicles, 1)}
                  </div>
                  <div className="mt-1 text-[11px] text-faint">{t("cluster.mean")}</div>
                </div>
                <div className="text-right">
                  <Sparkline
                    values={c.profile.map((p) => p.value)}
                    color={CLUSTER_COLORS[c.id]}
                  />
                  <div className="num mt-0.5 text-[11px] text-faint">
                    {t("common.peak")} {String(peak.hour).padStart(2, "0")}:00
                  </div>
                </div>
              </div>
            </div>
          </Link>
        );
      })}
    </div>
  );
}
