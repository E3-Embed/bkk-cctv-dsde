"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useI18n } from "@/lib/i18n";
import { C, VEHICLE_COLORS } from "@/lib/theme";
import type { CameraSeries } from "@/lib/types";
import { TipShell, axisProps, axisTick, fmtTip, useChartAnimation, type TipProps } from "./ui";

interface HourBar {
  hour: number;
  car: number;
  motorcycle: number;
  bus: number;
  truck: number;
  vehicles: number;
  days: number;
}

function HourBarTip({ active, payload }: TipProps) {
  const { t } = useI18n();
  if (!active || !payload?.length) return null;
  const p = payload[0]?.payload as HourBar | undefined;
  if (!p) return null;
  return (
    <TipShell
      title={`${String(p.hour).padStart(2, "0")}:00`}
      rows={[
        { label: t("chart.car"), value: fmtTip(p.car, 2), color: VEHICLE_COLORS.car },
        { label: t("chart.motorcycle"), value: fmtTip(p.motorcycle, 2), color: VEHICLE_COLORS.motorcycle },
        { label: t("chart.bus"), value: fmtTip(p.bus, 2), color: VEHICLE_COLORS.bus },
        { label: t("chart.truck"), value: fmtTip(p.truck, 2), color: VEHICLE_COLORS.truck },
        { label: t("chart.total"), value: fmtTip(p.vehicles, 2) },
      ]}
      footer={`${p.days} ${t("common.day")}`}
    />
  );
}

export function CameraHourProfile({ series }: { series: CameraSeries[] }) {
  const { t } = useI18n();
  const anim = useChartAnimation();
  const rows: HourBar[] = [];
  for (let hour = 6; hour <= 20; hour++) {
    const hr = series.filter((r) => r[1] === hour);
    const avg = (idx: 2 | 3 | 4 | 5 | 6) =>
      hr.length ? hr.reduce((a, r) => a + (r[idx] ?? 0), 0) / hr.length : 0;
    rows.push({
      hour,
      car: avg(2),
      motorcycle: avg(3),
      bus: avg(4),
      truck: avg(5),
      vehicles: avg(6),
      days: hr.length,
    });
  }

  return (
    <div role="img" aria-label={t("camera.hourTitle")} className="h-[240px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 8, right: 4, left: -22, bottom: 0 }} barCategoryGap="22%">
          <CartesianGrid stroke={C.line} strokeDasharray="2 4" vertical={false} />
          <XAxis
            dataKey="hour"
            ticks={[6, 8, 10, 12, 14, 16, 18, 20]}
            tickFormatter={(h) => String(h).padStart(2, "0")}
            tick={{ ...axisTick, fontSize: 11 }}
            tickMargin={8}
            {...axisProps}
          />
          <YAxis tick={{ ...axisTick, fontSize: 11 }} width={44} {...axisProps} />
          <Tooltip content={(props) => <HourBarTip {...props} />} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
          <Bar dataKey="car" stackId="v" fill={VEHICLE_COLORS.car} {...anim} />
          <Bar dataKey="motorcycle" stackId="v" fill={VEHICLE_COLORS.motorcycle} {...anim} />
          <Bar dataKey="bus" stackId="v" fill={VEHICLE_COLORS.bus} {...anim} />
          <Bar dataKey="truck" stackId="v" fill={VEHICLE_COLORS.truck} {...anim} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
