"use client";

import { useState } from "react";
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
import type { Camera, TidalPair } from "@/lib/types";
import { TipShell, axisProps, axisTick, fmtTip, useChartAnimation, type TipProps } from "./ui";

const SITE_TH: Record<string, string> = {
  "Big C Lat Phrao": "บิ๊กซีลาดพร้าว",
  "Chatuchak Park": "สวนจตุจักร",
  "Phyathai 2 Hospital": "โรงพยาบาลพญาไท 2",
  "Ratchadaphisek Soi 30": "ซอยรัชดาภิเษก 30",
  "Criminal Court": "ศาลอาญา",
  "Chitralada Villa": "พระตำหนักจิตรลดา",
};

function TidalTip({ active, payload, label }: TipProps) {
  const { t } = useI18n();
  if (!active || !payload?.length) return null;
  const p = payload[0]?.payload as TidalPair["profiles"][number] | undefined;
  if (!p) return null;
  return (
    <TipShell
      title={`${String(label).padStart(2, "0")}:00`}
      rows={[
        { label: "A", value: fmtTip(p.meanA, 1), color: C.amber },
        { label: "B", value: fmtTip(p.meanB, 1), color: C.steel2 },
      ]}
      footer={`${t("common.vehiclesPerImage")} · ${p.matched} ${t("common.day")}`}
    />
  );
}

/**
 * Two directions, two lines. A beats B in the evening, B beats A in the
 * morning — readable without explanation.
 */
export function TidalChart({
  pairs,
  cameras,
}: {
  pairs: TidalPair[];
  cameras: Camera[];
}) {
  const { t, lang } = useI18n();
  const anim = useChartAnimation();
  const [idx, setIdx] = useState(0);
  const pair = pairs[idx];
  const byId = new Map(cameras.map((c) => [c.id, c]));
  const site = (p: TidalPair) => (lang === "th" ? SITE_TH[p.site] ?? p.site : p.site);
  const nameOf = (id: number, thName: string) =>
    lang === "th" ? thName : byId.get(id)?.nameEn || thName;

  if (!pair) return null;

  const last = pair.profiles[pair.profiles.length - 1];
  const sum = (rows: TidalPair["profiles"], key: "meanA" | "meanB") =>
    rows.reduce((s, p) => s + p[key], 0);
  const morning = pair.profiles.filter((p) => p.hour >= 6 && p.hour < 12);
  const evening = pair.profiles.filter((p) => p.hour >= 14 && p.hour <= 20);
  const mWinner = sum(morning, "meanA") > sum(morning, "meanB") ? "A" : "B";
  const eWinner = sum(evening, "meanA") > sum(evening, "meanB") ? "A" : "B";

  return (
    <div role="img" aria-label={t("tidal.chartTitle")}>
      <div className="flex flex-wrap gap-1.5">
        {pairs.map((p, i) => (
          <button
            key={`${p.a}-${p.b}`}
            type="button"
            onClick={() => setIdx(i)}
            className={`cursor-pointer rounded-[8px] border px-2.5 py-1.5 text-left text-[11px] transition-colors active:translate-y-[1px] ${
              i === idx
                ? "border-blue/40 bg-blue/10 text-blue"
                : "border-line text-muted hover:border-line-strong hover:text-ink"
            }`}
          >
            <span className="block">{site(p)}</span>
            <span className="num block text-[11px] text-faint">p={p.p}</span>
          </button>
        ))}
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[11px] text-muted">
        <span className="flex min-w-0 items-baseline gap-2">
          <span className="h-[2px] w-4 shrink-0 self-center" style={{ background: C.amber }} />
          <span className="num shrink-0 text-ink">A</span>
          <span className="min-w-0">{nameOf(pair.a, pair.nameA)}</span>
        </span>
        <span className="flex min-w-0 items-baseline gap-2">
          <span className="h-[2px] w-4 shrink-0 self-center" style={{ background: C.steel2 }} />
          <span className="num shrink-0 text-ink">B</span>
          <span className="min-w-0">{nameOf(pair.b, pair.nameB)}</span>
        </span>
        <span className="num ml-auto text-faint">
          {t("tidal.swing")} {pair.swing} · p={pair.p}
        </span>
      </div>

      <p className="mt-2 text-[11px] text-muted">
        {lang === "th"
          ? `ช่วงเช้า ${mWinner} สูงกว่า · ช่วงเย็น ${eWinner} สูงกว่า`
          : `Morning: ${mWinner} higher · Evening: ${eWinner} higher`}
      </p>

      <div className="mt-3 h-[280px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={pair.profiles} margin={{ top: 12, right: 26, left: -16, bottom: 0 }}>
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
            <Tooltip
              content={(props) => <TidalTip {...props} />}
              cursor={{ stroke: C.lineStrong, strokeDasharray: "3 3" }}
            />
            <Line
              type="monotone"
              dataKey="meanA"
              stroke={C.amber}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, fill: C.amber, stroke: C.panel, strokeWidth: 2 }}
              {...anim}
            />
            <Line
              type="monotone"
              dataKey="meanB"
              stroke={C.steel2}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, fill: C.steel2, stroke: C.panel, strokeWidth: 2 }}
              {...anim}
            />
            {last ? (
              <>
                <ReferenceDot
                  x={last.hour}
                  y={last.meanA}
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
                  y={last.meanB}
                  r={3}
                  fill={C.steel2}
                  stroke={C.panel}
                  strokeWidth={2}
                  label={{
                    value: "B",
                    position: "right",
                    fill: C.steel2,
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
