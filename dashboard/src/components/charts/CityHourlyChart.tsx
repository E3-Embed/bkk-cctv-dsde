"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme-mode";
import { C } from "@/lib/theme";
import type { HourPoint } from "@/lib/types";
import { TipShell, axisProps, axisTick, fmtTip, useChartAnimation, type TipProps } from "./ui";

function HourTip({ active, payload, label }: TipProps) {
  const { t } = useI18n();
  if (!active || !payload?.length) return null;
  const point = payload[0]?.payload as HourPoint | undefined;
  return (
    <TipShell
      title={`${String(label).padStart(2, "0")}:00`}
      rows={[
        {
          label: t("common.vehiclesPerImage"),
          value: fmtTip(point?.vehicles, 2),
          color: C.amber,
        },
      ]}
      footer={`${point?.cameras ?? 0} ${t("common.cameras")}`}
    />
  );
}

/**
 * One series, one message: vehicles per frame by hour, peak called out.
 * Glanceable by design — no legend, no stacking, no secondary series.
 */
export function CityHourlyChart({ data }: { data: HourPoint[] }) {
  const { t } = useI18n();
  const { theme } = useTheme();
  const areaTop = theme === "obsidian" ? 0.3 : 0.42;
  const areaBottom = theme === "obsidian" ? 0.03 : 0.05;
  const anim = useChartAnimation();
  const rows = data.filter((d) => d.hour <= 20 && d.vehicles != null);
  if (!rows.length) return <div className="h-[360px]" />;
  const peak = rows.reduce((a, b) => ((b.vehicles ?? 0) > (a.vehicles ?? 0) ? b : a));
  const ticks = rows.length > 8 ? rows.filter((r) => r.hour % 3 === 0 || r.hour === 20).map((r) => r.hour) : rows.map((r) => r.hour);

  return (
    <div role="img" aria-label={t("overview.hourlyTitle")}>
      <div className="h-[360px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={rows} margin={{ top: 28, right: 12, left: -14, bottom: 0 }}>
            <defs>
              <linearGradient id="grad-total" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={C.amber} stopOpacity={areaTop} />
                <stop offset="100%" stopColor={C.amber} stopOpacity={areaBottom} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke={C.line} strokeDasharray="2 4" vertical={false} />
            <XAxis
              dataKey="hour"
              ticks={ticks}
              tickFormatter={(h) => String(h).padStart(2, "0")}
              tick={{ ...axisTick, fontSize: 12 }}
              tickMargin={8}
              {...axisProps}
            />
            <YAxis
              tick={{ ...axisTick, fontSize: 12 }}
              tickMargin={6}
              width={44}
              {...axisProps}
            />
            <Tooltip
              content={(props) => <HourTip {...props} />}
              cursor={{ stroke: C.lineStrong, strokeDasharray: "3 3" }}
            />
            <Area
              type="monotone"
              dataKey="vehicles"
              stroke={C.amber}
              strokeWidth={3}
              fill="url(#grad-total)"
              {...anim}
            />
            <ReferenceDot
              x={peak.hour}
              y={peak.vehicles ?? 0}
              r={5}
              fill={C.amber}
              stroke={C.panel}
              strokeWidth={2}
              label={{
                value: `${String(peak.hour).padStart(2, "0")}:00 · ${fmtTip(peak.vehicles, 1)}`,
                position: "top",
                fill: C.ink,
                fontSize: 13,
                fontFamily: "var(--font-mono)",
              }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 text-[11px] text-faint">{t("overview.hourlyHint")}</p>
    </div>
  );
}
