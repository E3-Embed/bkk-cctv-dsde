"use client";

import {
  Bar,
  BarChart,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useI18n } from "@/lib/i18n";
import { C } from "@/lib/theme";
import type { LagRow } from "@/lib/types";
import { TipShell, axisProps, axisTick, fmtTip, useChartAnimation, type TipProps } from "./ui";

function LagTip({ active, payload }: TipProps) {
  const { t, lang } = useI18n();
  if (!active || !payload?.length) return null;
  const r = payload[0]?.payload as LagRow | undefined;
  if (!r) return null;
  const name = (n: { nameUp: string; nameDown: string }) =>
    lang === "th" ? `${n.nameUp} → ${n.nameDown}` : `#${r.upstream} → #${r.downstream}`;
  return (
    <TipShell
      title={name(r)}
      rows={[
        { label: t("lag.max"), value: fmtTip(r.r, 3), color: C.amber },
        { label: t("lag.zero"), value: fmtTip(r.r0, 3), color: C.lineStrong },
      ]}
      footer={`${t("lag.at", { n: r.lag })} · ${r.bins} ${t("lag.bins")}`}
    />
  );
}

export function LagChart({ rows }: { rows: LagRow[] }) {
  const { t } = useI18n();
  const anim = useChartAnimation();
  const data = rows.map((r) => ({
    ...r,
    label: `#${r.upstream} → #${r.downstream}`,
  }));

  return (
    <div role="img" aria-label={t("lag.chartTitle")}>
      <div className="h-[240px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          layout="vertical"
          margin={{ top: 4, right: 36, left: 2, bottom: 0 }}
          barCategoryGap="32%"
        >
          <XAxis
            type="number"
            domain={[0, 0.4]}
            ticks={[0, 0.1, 0.2, 0.3, 0.4]}
            tick={{ ...axisTick, fontSize: 11 }}
            {...axisProps}
            axisLine={false}
          />
          <YAxis
            type="category"
            dataKey="label"
            width={84}
            tick={{ ...axisTick, fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip content={(props) => <LagTip {...props} />} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
          <Bar dataKey="r" fill={C.amber} barSize={10} radius={[0, 2, 2, 0]} {...anim}>
            <LabelList
              dataKey="r"
              position="right"
              formatter={(v: unknown) => (typeof v === "number" ? v.toFixed(2) : "")}
              style={{ fill: C.muted, fontSize: 11, fontFamily: "var(--font-mono)" }}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
    </div>
  );
}
