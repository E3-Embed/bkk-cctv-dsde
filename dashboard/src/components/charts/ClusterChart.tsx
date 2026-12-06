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
import { CLUSTER_COLORS, C } from "@/lib/theme";
import type { Cluster } from "@/lib/types";
import { TipShell, axisProps, axisTick, fmtTip, useChartAnimation, type TipProps } from "./ui";

interface Point {
  hour: number;
  [key: `c${number}`]: number;
}

function ClusterTip({ active, payload, label }: TipProps) {
  const { t, lang } = useI18n();
  if (!active || !payload?.length) return null;
  const p = payload[0]?.payload as Point | undefined;
  if (!p) return null;
  return (
    <TipShell
      title={`${String(label).padStart(2, "0")}:00`}
      rows={payload.map((e) => {
        const id = Number(String(e.dataKey).replace("c", ""));
        return {
          label: lang === "th" ? `กลุ่ม ${id}` : `Cluster ${id}`,
          value: fmtTip(e.value as number, 2),
          color: CLUSTER_COLORS[id],
        };
      })}
      footer={t("cluster.profileUnit")}
    />
  );
}

export function ClusterChart({ clusters }: { clusters: Cluster[] }) {
  const { t } = useI18n();
  const anim = useChartAnimation();
  const hours = clusters[0]?.profile.map((p) => p.hour) ?? [];
  const data: Point[] = hours.map((h) => {
    const point: Point = { hour: h };
    for (const c of clusters) {
      point[`c${c.id}`] = c.profile.find((p) => p.hour === h)?.value ?? 0;
    }
    return point;
  });

  return (
    <div role="img" aria-label={t("cluster.chartTitle")}>
      <div className="h-[268px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 10, left: -20, bottom: 0 }}>
            <CartesianGrid stroke={C.line} strokeDasharray="2 4" vertical={false} />
            <XAxis
              dataKey="hour"
              ticks={[6, 8, 10, 12, 14, 16, 18, 20]}
              tickFormatter={(h) => String(h).padStart(2, "0")}
              tick={{ ...axisTick, fontSize: 11 }}
              tickMargin={8}
              {...axisProps}
            />
            <YAxis
              domain={[0.4, 1.7]}
              ticks={[0.5, 1, 1.5]}
              tick={{ ...axisTick, fontSize: 11 }}
              width={44}
              {...axisProps}
            />
            <Tooltip content={(props) => <ClusterTip {...props} />} cursor={{ stroke: C.lineStrong, strokeDasharray: "3 3" }} />
            <ReferenceLine y={1} stroke={C.lineStrong} strokeDasharray="3 3" />
            {clusters.map((c) => (
              <Line
                key={c.id}
                type="monotone"
                dataKey={`c${c.id}`}
                stroke={CLUSTER_COLORS[c.id]}
                strokeWidth={1.5}
                dot={false}
                activeDot={{ r: 3.5, fill: CLUSTER_COLORS[c.id], stroke: C.canvas }}
                {...anim}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
