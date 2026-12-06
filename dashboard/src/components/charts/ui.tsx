"use client";

import type { ReactNode } from "react";
import type { TooltipContentProps } from "recharts";
import { C } from "@/lib/theme";

export function TipShell({
  title,
  rows,
  footer,
}: {
  title?: ReactNode;
  rows: { label: string; value: string; color?: string }[];
  footer?: ReactNode;
}) {
  return (
    <div className="min-w-[150px] rounded-[8px] border border-line bg-panel px-3 py-2 text-[11.5px]">
      {title ? (
        <div className="num mb-1.5 border-b border-line pb-1.5 text-[11px] text-muted">
          {title}
        </div>
      ) : null}
      <div className="flex flex-col gap-1">
        {rows.map((r) => (
          <div key={r.label} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-muted">
              {r.color ? (
                <span
                  className="inline-block h-[7px] w-[7px] rounded-full"
                  style={{ background: r.color }}
                />
              ) : null}
              {r.label}
            </span>
            <span className="num text-ink">{r.value}</span>
          </div>
        ))}
      </div>
      {footer ? <div className="mt-1.5 border-t border-line pt-1.5 text-[11px] text-faint">{footer}</div> : null}
    </div>
  );
}

export const fmtTip = (v: number | string | null | undefined, digits = 1) =>
  typeof v === "number" ? v.toFixed(digits) : String(v ?? "–");

export const axisTick = {
  fill: C.faint,
  fontSize: 11,
  fontFamily: "var(--font-mono)",
};

export const axisProps = {
  stroke: C.line,
  tickLine: false,
  axisLine: { stroke: C.line },
};

export type TipProps = TooltipContentProps;

export function useChartAnimation() {
  return { isAnimationActive: false };
}
