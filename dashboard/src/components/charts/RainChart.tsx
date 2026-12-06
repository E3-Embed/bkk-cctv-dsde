"use client";

import {
  Bar,
  BarChart,
  Cell,
  LabelList,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useI18n } from "@/lib/i18n";
import { C } from "@/lib/theme";
import type { RainRow } from "@/lib/types";
import { TipShell, axisProps, axisTick, fmtTip, useChartAnimation, type TipProps } from "./ui";

function RainTip({ active, payload }: TipProps) {
  const { t, lang } = useI18n();
  if (!active || !payload?.length) return null;
  const r = payload[0]?.payload as RainRow | undefined;
  if (!r) return null;
  return (
    <TipShell
      title={`#${r.id} ${lang === "th" ? r.name : r.nameEn}`}
      rows={[
        { label: t("rain.wet"), value: fmtTip(r.wet, 2), color: "#4a6d8c" },
        { label: t("rain.dry"), value: fmtTip(r.dry, 2), color: C.amber },
        { label: `${t("rain.effect")}`, value: `${r.effect > 0 ? "+" : ""}${fmtTip(r.effect, 2)}` },
      ]}
      footer={`${r.significant ? t("rain.significant") : t("rain.notSignificant")} · p=${r.pFam}`}
    />
  );
}

export function RainChart({ rows }: { rows: RainRow[] }) {
  const { t } = useI18n();
  const anim = useChartAnimation();
  const data = rows.slice(0, 10).map((r) => ({ ...r, label: `#${r.id}` }));

  return (
    <div role="img" aria-label={t("rain.chartTitle")}>
      <div className="h-[352px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 4, right: 40, left: 2, bottom: 0 }}
            barCategoryGap="28%"
          >
            <XAxis
              type="number"
              domain={[-6, 4]}
              ticks={[-6, -4, -2, 0, 2, 4]}
              tick={{ ...axisTick, fontSize: 11 }}
              {...axisProps}
              axisLine={false}
            />
            <YAxis
              type="category"
              dataKey="label"
              width={54}
              tick={{ fill: C.muted, fontSize: 11, fontFamily: "var(--font-mono)" }}
              axisLine={false}
              tickLine={false}
            />
            <ReferenceLine x={0} stroke={C.lineStrong} />
            <Tooltip content={(props) => <RainTip {...props} />} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
            <Bar dataKey="effect" {...anim}>
              {data.map((r) => (
                <Cell
                  key={r.id}
                  fill={r.significant ? C.amber : r.effect < 0 ? "var(--color-barsoft)" : "var(--color-bargreen)"}
                />
              ))}
              <LabelList
                dataKey="effect"
                position="right"
                formatter={(v: unknown) =>
                  typeof v === "number" ? `${v > 0 ? "+" : ""}${v.toFixed(2)}` : ""
                }
                style={{ fill: C.muted, fontSize: 11, fontFamily: "var(--font-mono)" }}
              />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-muted">
        <span className="flex items-center gap-1.5">
          <span className="h-[7px] w-[7px]" style={{ background: C.amber }} />
          {t("rain.significant")}
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-[7px] w-[7px]" style={{ background: "var(--color-bargreen)" }} />
          {t("rain.notSignificant")}
        </span>
        <span className="text-faint">{t("rain.hoverHint")}</span>
      </div>
    </div>
  );
}
