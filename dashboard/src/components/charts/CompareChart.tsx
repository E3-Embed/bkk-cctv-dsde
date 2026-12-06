"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useI18n } from "@/lib/i18n";
import { C } from "@/lib/theme";
import type { CameraSeries } from "@/lib/types";
import { TipShell, axisProps, axisTick, fmtTip, useChartAnimation, type TipProps } from "./ui";

function byHour(series: CameraSeries[]) {
  const map = new Map<number, number[]>();
  for (const row of series) {
    const hour = row[1];
    const value = row[6];
    if (hour < 6 || hour > 20 || value == null) continue;
    const arr = map.get(hour) ?? [];
    arr.push(value);
    map.set(hour, arr);
  }
  return [...map.entries()]
    .map(([hour, values]) => ({
      hour,
      value: values.reduce((a, b) => a + b, 0) / values.length,
    }))
    .sort((a, b) => a.hour - b.hour);
}

function CompareTip({ active, payload, label }: TipProps) {
  const { t } = useI18n();
  if (!active || !payload?.length) return null;
  const point = payload[0]?.payload as { a?: number; b?: number } | undefined;
  return (
    <TipShell
      title={`${String(label).padStart(2, "0")}:00`}
      rows={[
        { label: "A", value: fmtTip(point?.a, 1), color: C.amber },
        { label: "B", value: fmtTip(point?.b, 1), color: C.steel1 },
      ]}
      footer={t("common.vehiclesPerImage")}
    />
  );
}

export function CompareChart({
  seriesA,
  seriesB,
}: {
  seriesA: CameraSeries[];
  seriesB: CameraSeries[];
}) {
  const { t } = useI18n();
  const anim = useChartAnimation();
  const a = byHour(seriesA);
  const b = byHour(seriesB);
  const rows = a.map((p, i) => ({ hour: p.hour, a: p.value, b: b[i]?.value ?? null }));

  if (!rows.length) {
    return <div className="py-16 text-center text-[12px] text-faint">{t("common.noData")}</div>;
  }

  const last = rows[rows.length - 1];
  const peakA = rows.reduce((m, r) => ((r.a ?? 0) > (m.a ?? 0) ? r : m), rows[0]);
  const peakB = rows.reduce((m, r) => ((r.b ?? 0) > (m.b ?? 0) ? r : m), rows[0]);

  return (
    <div role="img" aria-label={t("compare.hourly")}>
      <div className="mb-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-[11px] text-muted">
        <span className="flex items-center gap-2">
          <span className="h-[2px] w-4" style={{ background: C.amber }} />
          <span className="num text-ink">A</span>
        </span>
        <span className="flex items-center gap-2">
          <span className="h-[2px] w-4" style={{ background: C.steel1 }} />
          <span className="num text-ink">B</span>
        </span>
        <span className="num ml-auto text-faint">
          A {t("common.peak")} {String(peakA.hour).padStart(2, "0")}:00 ·{" "}
          {fmtTip(peakA.a, 1)} | B {t("common.peak")}{" "}
          {String(peakB.hour).padStart(2, "0")}:00 · {fmtTip(peakB.b, 1)}
        </span>
      </div>
      <div className="h-[300px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 14, right: 28, left: -14, bottom: 0 }}>
            <CartesianGrid stroke={C.line} strokeDasharray="2 4" vertical={false} />
            <XAxis
              dataKey="hour"
              ticks={[6, 9, 12, 15, 18, 20]}
              tickFormatter={(h) => String(h).padStart(2, "0")}
              tick={{ ...axisTick, fontSize: 11 }}
              tickMargin={8}
              {...axisProps}
            />
            <YAxis tick={{ ...axisTick, fontSize: 11 }} width={44} {...axisProps} />
            <Tooltip
              content={(props) => <CompareTip {...props} />}
              cursor={{ stroke: C.lineStrong, strokeDasharray: "3 3" }}
            />
            <Line
              type="monotone"
              dataKey="a"
              stroke={C.amber}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, fill: C.amber, stroke: C.panel, strokeWidth: 2 }}
              {...anim}
            />
            <Line
              type="monotone"
              dataKey="b"
              stroke={C.steel1}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, fill: C.steel1, stroke: C.panel, strokeWidth: 2 }}
              {...anim}
            />
            {last ? (
              <>
                <ReferenceDot
                  x={last.hour}
                  y={last.a}
                  r={3}
                  fill={C.amber}
                  stroke={C.panel}
                  strokeWidth={2}
                  label={{
                    value: "A",
                    position: "right",
                    fill: C.amber,
                    fontSize: 11,
                    fontFamily: "var(--font-mono)",
                  }}
                />
                <ReferenceDot
                  x={last.hour}
                  y={last.b ?? 0}
                  r={3}
                  fill={C.steel1}
                  stroke={C.panel}
                  strokeWidth={2}
                  label={{
                    value: "B",
                    position: "right",
                    fill: C.steel1,
                    fontSize: 11,
                    fontFamily: "var(--font-mono)",
                  }}
                />
              </>
            ) : null}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
