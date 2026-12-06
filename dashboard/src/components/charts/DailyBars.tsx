"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useI18n } from "@/lib/i18n";
import { fmtDay, fmtDayShort } from "@/lib/format";
import { C } from "@/lib/theme";
import type { DashboardData } from "@/lib/types";
import { TipShell, axisProps, axisTick, fmtTip, useChartAnimation, type TipProps } from "./ui";

type Day = DashboardData["daily"][number];

function DayTip({ active, payload }: TipProps) {
  const { t, lang } = useI18n();
  if (!active || !payload?.length) return null;
  const d = payload[0]?.payload as Day | undefined;
  if (!d) return null;
  return (
    <TipShell
      title={fmtDayShort(d.date, lang)}
      rows={[
        { label: t("common.vehiclesPerImage"), value: fmtTip(d.vehicles, 2) },
        { label: t("common.images"), value: new Intl.NumberFormat("en-US").format(d.images) },
        { label: t("common.cameras"), value: String(d.cameras) },
      ]}
    />
  );
}

export function DailyBars({ data }: { data: Day[] }) {
  const { t, lang } = useI18n();
  const anim = useChartAnimation();
  const maxV = Math.max(...data.map((d) => d.vehicles));

  return (
    <div role="img" aria-label={t("overview.dailyTitle")} className="h-[228px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 22, right: 4, left: -22, bottom: 0 }} barCategoryGap="26%">
          <CartesianGrid stroke={C.line} strokeDasharray="2 4" vertical={false} />
          <XAxis
            dataKey="date"
            tickFormatter={(d) => fmtDay(d, lang)}
            tick={{ ...axisTick, fontSize: 11 }}
            tickMargin={8}
            {...axisProps}
          />
          <YAxis tick={{ ...axisTick, fontSize: 11 }} width={44} {...axisProps} />
          <Tooltip content={(props) => <DayTip {...props} />} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
          <Bar dataKey="vehicles" radius={[1, 1, 0, 0]} {...anim}>
            {data.map((d) => {
              const dow = new Date(`${d.date}T00:00:00Z`).getUTCDay();
              const weekend = dow === 0 || dow === 6;
              const isMax = d.vehicles === maxV;
              return (
                <Cell
                  key={d.date}
                  fill={isMax ? C.amber : weekend ? C.weekend : C.steel2}
                />
              );
            })}
            <LabelList
              dataKey="vehicles"
              position="top"
              formatter={(v: unknown) => (typeof v === "number" ? v.toFixed(1) : "")}
              style={{
                fill: C.muted,
                fontSize: 11,
                fontFamily: "var(--font-mono)",
              }}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
