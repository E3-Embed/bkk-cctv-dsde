"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useI18n } from "@/lib/i18n";
import { fmtDayShort, fmtHour } from "@/lib/format";
import { C } from "@/lib/theme";
import type { CameraSeries } from "@/lib/types";
import { TipShell, axisProps, axisTick, fmtTip, useChartAnimation, type TipProps } from "./ui";

interface Slot {
  i: number;
  day: number;
  hour: number;
  vehicles: number | null;
  counted: number;
}

export function CameraWeekChart({
  series,
  dates,
}: {
  series: CameraSeries[];
  dates: string[];
}) {
  const { t, lang } = useI18n();
  const anim = useChartAnimation();
  const byKey = new Map(series.map((r) => [`${r[0]}-${r[1]}`, r]));
  const slots: Slot[] = [];
  let i = 0;
  for (let day = 0; day < dates.length; day++) {
    for (let hour = 6; hour <= 20; hour++) {
      const row = byKey.get(`${day}-${hour}`);
      slots.push({
        i,
        day,
        hour,
        vehicles: row ? row[6] : null,
        counted: row ? row[7] : 0,
      });
      i++;
    }
  }

  const ticks = dates.map((_, di) => di * 15);

  function SlotTip({ active, payload }: TipProps) {
    if (!active || !payload?.length) return null;
    const s = payload[0]?.payload as Slot | undefined;
    if (!s) return null;
    return (
      <TipShell
        title={`${fmtDayShort(dates[s.day], lang)} · ${fmtHour(s.hour)}`}
        rows={[
          { label: t("common.vehiclesPerImage"), value: fmtTip(s.vehicles, 2) },
          { label: t("common.counted"), value: String(s.counted) },
        ]}
      />
    );
  }

  return (
    <div role="img" aria-label={t("camera.weekTitle")} className="h-[268px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={slots} margin={{ top: 10, right: 10, left: -18, bottom: 0 }}>
          <CartesianGrid stroke={C.line} strokeDasharray="2 4" vertical={false} />
          <XAxis
            dataKey="i"
            type="number"
            domain={[0, slots.length - 1]}
            ticks={ticks}
            tickFormatter={(v) => dates[Math.round(v / 15)].slice(8)}
            tick={{ ...axisTick, fontSize: 11 }}
            tickMargin={8}
            {...axisProps}
          />
          <YAxis tick={{ ...axisTick, fontSize: 11 }} width={44} {...axisProps} />
          <Tooltip content={(props) => <SlotTip {...props} />} cursor={{ stroke: C.lineStrong }} />
          {ticks.slice(1).map((tick) => (
            <ReferenceLine key={tick} x={tick} stroke={C.line} strokeDasharray="2 4" />
          ))}
          <Line
            type="monotone"
            dataKey="vehicles"
            stroke={C.amber}
            strokeWidth={1.5}
            dot={false}
            activeDot={{ r: 3, fill: C.amber, stroke: C.canvas }}
            connectNulls={false}
            {...anim}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
