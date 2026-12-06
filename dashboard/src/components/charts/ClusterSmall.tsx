"use client";

import Link from "next/link";
import { useI18n } from "@/lib/i18n";
import { fmt, fmtHour } from "@/lib/format";
import { CLUSTER_COLORS } from "@/lib/theme";
import type { Cluster } from "@/lib/types";

function Mini({
  values,
  color,
  base,
}: {
  values: number[];
  color: string;
  base: number;
}) {
  const w = 100;
  const h = 34;
  const max = Math.max(...values, base);
  const min = Math.min(...values, base);
  const y = (v: number) => h - 3 - ((v - min) / (max - min || 1)) * (h - 6);
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * w},${y(v)}`).join(" ");
  const area = `0,${h} ${pts} ${w},${h}`;
  return (
    <svg
      viewBox={`0 0 ${w} ${h}`}
      className="mt-2 h-[64px] w-full"
      preserveAspectRatio="none"
      aria-hidden
    >
      <line
        x1="0"
        x2={w}
        y1={y(base)}
        y2={y(base)}
        stroke="var(--color-line)"
        strokeDasharray="2 3"
        vectorEffect="non-scaling-stroke"
      />
      <polyline points={area} fill={color} opacity={0.12} stroke="none" />
      <polyline
        points={pts}
        fill="none"
        stroke={color}
        strokeWidth={1.5}
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}

/**
 * Three clusters, three shapes. Each card carries its own curve and peak,
 * so the story reads without a legend or a shared axis.
 */
export function ClusterSmall({ clusters }: { clusters: Cluster[] }) {
  const { t, lang } = useI18n();
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      {clusters.map((c) => {
        const peak = c.profile.reduce((a, b) => (b.value > a.value ? b : a));
        return (
          <Link
            key={c.id}
            href={`/map?cluster=${c.id}`}
            className="group rounded-[8px] border border-line p-3 transition-colors hover:border-line-strong"
          >
            <div className="flex items-center gap-2 text-[12px] text-ink group-hover:text-blue">
              <span
                className="h-[2px] w-4 shrink-0"
                style={{ background: CLUSTER_COLORS[c.id] }}
              />
              {lang === "th" ? c.labelTh : c.labelEn}
            </div>
            <Mini values={c.profile.map((p) => p.value)} color={CLUSTER_COLORS[c.id]} base={1} />
            <div className="flex items-baseline justify-between gap-2 text-[11px] text-faint">
              <span className="num">
                {c.count} {t("cluster.members")}
              </span>
              <span className="num">
                {t("common.peak")} {fmtHour(peak.hour)}
              </span>
            </div>
            <div className="num mt-1 text-[11px] text-muted">
              {fmt(c.meanVehicles, 1)} {t("common.vehiclesPerImage")}
            </div>
          </Link>
        );
      })}
    </div>
  );
}
