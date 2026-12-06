"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useI18n } from "@/lib/i18n";
import { fmtHour, fmtRho } from "@/lib/format";
import { C } from "@/lib/theme";
import type { ExternalData, ExternalHourPoint } from "@/lib/types";
import { TipShell, axisProps, axisTick, fmtTip, useChartAnimation, type TipProps } from "./ui";

function LegendLine({ color, dashed, label }: { color: string; dashed?: boolean; label: string }) {
  return (
    <span className="flex items-center gap-1.5">
      <span
        className={dashed ? "h-0 w-3 border-t border-dashed" : "h-[2px] w-3"}
        style={dashed ? { borderColor: color } : { background: color }}
      />
      {label}
    </span>
  );
}

/** City-level hour-of-day profile: vehicles per frame (left axis) and PM2.5 (right axis). */
export function CityPmChart({ data }: { data: ExternalHourPoint[] }) {
  const { t } = useI18n();
  const anim = useChartAnimation();
  const rows = data.filter((d) => d.hour <= 20);

  function Tip({ active, payload }: TipProps) {
    if (!active || !payload?.length) return null;
    const p = payload[0]?.payload as ExternalHourPoint | undefined;
    if (!p) return null;
    return (
      <TipShell
        title={fmtHour(p.hour)}
        rows={[
          { label: t("common.vehiclesPerImage"), value: fmtTip(p.vehicles, 2), color: C.amber },
          { label: t("ext.pmUnit"), value: fmtTip(p.pm25, 1), color: C.steel2 },
        ]}
        footer={`${p.cameras} ${t("common.cameras")}`}
      />
    );
  }

  return (
    <div role="img" aria-label={t("ext.cityTitle")}>
      <div className="h-[260px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 12, right: -6, left: -14, bottom: 0 }}>
            <CartesianGrid stroke={C.line} strokeDasharray="2 4" vertical={false} />
            <XAxis
              dataKey="hour"
              ticks={[6, 9, 12, 15, 18, 20]}
              tickFormatter={(h) => String(h).padStart(2, "0")}
              tick={{ ...axisTick, fontSize: 11 }}
              tickMargin={8}
              {...axisProps}
            />
            <YAxis yAxisId="v" tick={{ ...axisTick, fontSize: 11 }} width={44} {...axisProps} />
            <YAxis
              yAxisId="pm"
              orientation="right"
              tick={{ ...axisTick, fontSize: 11 }}
              width={40}
              {...axisProps}
            />
            <Tooltip content={(props) => <Tip {...props} />} cursor={{ stroke: C.lineStrong, strokeDasharray: "3 3" }} />
            <Line
              yAxisId="pm"
              type="monotone"
              dataKey="pm25"
              stroke={C.steel2}
              strokeWidth={1.75}
              strokeDasharray="4 3"
              dot={false}
              {...anim}
            />
            <Line
              yAxisId="v"
              type="monotone"
              dataKey="vehicles"
              stroke={C.amber}
              strokeWidth={2}
              dot={false}
              {...anim}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-muted">
        <LegendLine color={C.amber} label={`${t("common.vehiclesPerImage")} (${t("ext.axisLeft")})`} />
        <LegendLine color={C.steel2} dashed label={`${t("ext.pmUnit")} (${t("ext.axisRight")})`} />
      </div>
    </div>
  );
}

/** Distribution of per-camera Spearman ρ (vehicles vs PM2.5), median marked. */
export function RhoHistogram({ rho }: { rho: ExternalData["rho"] }) {
  const { t } = useI18n();
  const anim = useChartAnimation();
  const data = rho.bins.map((b) => ({ ...b, mid: (b.from + b.to) / 2 }));

  function Tip({ active, payload }: TipProps) {
    if (!active || !payload?.length) return null;
    const b = payload[0]?.payload as (typeof data)[number] | undefined;
    if (!b) return null;
    return (
      <TipShell
        title={`ρ ${b.from.toFixed(1)} – ${b.to.toFixed(1)}`}
        rows={[{ label: t("common.cameras"), value: String(b.count) }]}
      />
    );
  }

  return (
    <div role="img" aria-label={t("ext.rhoTitle")}>
      <div className="h-[260px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 22, right: 8, left: -22, bottom: 0 }} barCategoryGap={2}>
            <CartesianGrid stroke={C.line} strokeDasharray="2 4" vertical={false} />
            <XAxis
              dataKey="mid"
              type="number"
              domain={[data[0]?.from ?? -1, data[data.length - 1]?.to ?? 1]}
              ticks={data.map((b) => b.from).concat(data.length ? [data[data.length - 1].to] : [])}
              tickFormatter={(v: number) => v.toFixed(1)}
              tick={{ ...axisTick, fontSize: 11 }}
              tickMargin={8}
              {...axisProps}
            />
            <YAxis allowDecimals={false} tick={{ ...axisTick, fontSize: 11 }} width={44} {...axisProps} />
            <Tooltip content={(props) => <Tip {...props} />} cursor={{ fill: "rgba(127,127,127,0.06)" }} />
            <Bar dataKey="count" {...anim}>
              {data.map((b) => (
                <Cell key={b.from} fill={b.from >= 0 ? C.steel1 : C.steel3} />
              ))}
            </Bar>
            <ReferenceLine x={0} stroke={C.lineStrong} />
            <ReferenceLine
              x={rho.median}
              stroke={C.amber}
              strokeWidth={1.5}
              strokeDasharray="3 3"
              label={{
                value: `${t("common.median")} ${fmtRho(rho.median)}`,
                position: "top",
                fill: C.ink,
                fontSize: 11,
                fontFamily: "var(--font-mono)",
              }}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-muted">
        <span className="flex items-center gap-1.5">
          <span className="h-[7px] w-[7px]" style={{ background: C.steel3 }} />
          ρ &lt; 0
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-[7px] w-[7px]" style={{ background: C.steel1 }} />
          ρ ≥ 0
        </span>
        <span className="text-faint">
          {t("ext.rhoAxis", { n: rho.minHours })}
        </span>
      </div>
    </div>
  );
}
