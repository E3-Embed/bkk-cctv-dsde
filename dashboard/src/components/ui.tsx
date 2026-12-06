"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useI18n } from "@/lib/i18n";
import { CLUSTER_COLORS } from "@/lib/theme";
import type { Lang } from "@/lib/types";

export function Panel({
  className = "",
  children,
  ...props
}: {
  className?: string;
  children: ReactNode;
} & React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      {...props}
      className={`panel spot ${className}`}
      onMouseMove={(event) => {
        const el = event.currentTarget;
        const rect = el.getBoundingClientRect();
        el.style.setProperty("--mx", `${event.clientX - rect.left}px`);
        el.style.setProperty("--my", `${event.clientY - rect.top}px`);
      }}
    >
      {children}
    </div>
  );
}

export function SectionHead({
  title,
  desc,
  right,
  className = "",
}: {
  title: string;
  desc?: string;
  right?: ReactNode;
  className?: string;
}) {
  return (
    <div className={className}>
      <div className="flex items-end gap-4">
        <h2 className="font-display text-[20px] font-medium leading-[1.15] tracking-[-0.01em] sm:text-[22px]">
          {title}
        </h2>
        <span
          aria-hidden
          className="mb-[1px] hidden h-px min-w-[24px] flex-1 bg-line sm:block"
        />
        {right ? <div className="shrink-0 pb-0.5">{right}</div> : null}
      </div>
      {desc ? (
        <p className="mt-2 max-w-[62ch] text-pretty text-[13px] leading-relaxed text-muted">
          {desc}
        </p>
      ) : null}
    </div>
  );
}

export function Stat({
  label,
  value,
  unit,
  note,
}: {
  label: string;
  value: ReactNode;
  unit?: string;
  note?: string;
}) {
  return (
    <div className="flex flex-col gap-1 px-0 py-1">
      <span className="text-[12px] text-muted">{label}</span>
      <span className="flex flex-wrap items-baseline gap-x-1.5 gap-y-0.5">
        <span className="num text-[30px] leading-none text-ink">{value}</span>
        {unit ? <span className="whitespace-nowrap text-[11px] text-faint">{unit}</span> : null}
      </span>
      {note ? <span className="text-[11px] text-faint">{note}</span> : null}
    </div>
  );
}

export function Chip({
  children,
  tone = "line",
  as: As = "span",
  href,
}: {
  children: ReactNode;
  tone?: "line" | "amber" | "teal" | "brick";
  as?: "span" | "div";
  href?: string;
}) {
  const tones = {
    line: "border-line text-muted bg-panel2/50",
    amber: "border-amber/30 text-amber-deep bg-amber/10",
    teal: "border-sage/30 text-sage bg-sage/10",
    brick: "border-brick/30 text-brick bg-brick/10",
  } as const;
  const cls = `inline-flex items-center gap-1.5 rounded-[4px] border px-2 py-[3px] text-[11px] leading-none ${tones[tone]}`;
  if (href) {
    return (
      <Link href={href} className={`${cls} transition-colors hover:border-amber/60 hover:text-blue`}>
        {children}
      </Link>
    );
  }
  return <As className={cls}>{children}</As>;
}

export function ClusterDot({ cluster, size = 8 }: { cluster: number | null; size?: number }) {
  return (
    <span
      aria-hidden
      className="inline-block shrink-0 rounded-full"
      style={{
        width: size,
        height: size,
        background: cluster ? CLUSTER_COLORS[cluster] : "var(--color-line-strong)",
      }}
    />
  );
}

export function ClusterName({
  cluster,
  lang,
  showDot = true,
}: {
  cluster: { id: number; labelTh: string; labelEn: string } | null;
  lang: Lang;
  showDot?: boolean;
}) {
  if (!cluster) return <span className="text-faint">—</span>;
  return (
    <span className="inline-flex items-center gap-1.5 text-[12px] text-muted">
      {showDot ? <ClusterDot cluster={cluster.id} /> : null}
      {lang === "th" ? cluster.labelTh : cluster.labelEn}
    </span>
  );
}

export function Note({ children }: { children: ReactNode }) {
  return (
    <p className="text-[11.5px] leading-relaxed text-faint">{children}</p>
  );
}

export function SourceLine({ children }: { children: ReactNode }) {
  return (
    <p className="mt-3 border-t border-line pt-2.5 text-[11px] leading-relaxed text-faint">
      {children}
    </p>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="flex min-h-[180px] items-center justify-center px-6 text-center text-[13px] text-faint">
      {children || t("common.noData")}
    </div>
  );
}
