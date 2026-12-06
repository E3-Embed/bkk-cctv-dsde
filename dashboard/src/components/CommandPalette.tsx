"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useI18n } from "@/lib/i18n";
import { cameraName, fmt } from "@/lib/format";
import dashboard from "@/data/dashboard.json";
import type { Camera, DashboardData } from "@/lib/types";

const data = dashboard as DashboardData;

type Row = {
  id: string;
  href: string;
  label: string;
  meta?: string;
  group: "page" | "camera";
};

export function CommandPalette({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { t, lang } = useI18n();
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);

  const pages: Row[] = useMemo(
    () =>
      [
        { href: "/", key: "nav.overview" },
        { href: "/map", key: "nav.map" },
        { href: "/compare", key: "nav.compare" },
        { href: "/insights", key: "nav.insights" },
        { href: "/about", key: "nav.about" },
      ].map((p) => ({
        id: `page-${p.href}`,
        href: p.href,
        label: t(p.key),
        group: "page" as const,
      })),
    [t],
  );

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    const matchPage = (r: Row) =>
      !q || r.label.toLowerCase().includes(q) || r.href.includes(q);
    const pageRows = pages.filter(matchPage);

    const camRows: Row[] = q
      ? data.cameras
          .filter(
            (c: Camera) =>
              String(c.id).includes(q) ||
              cameraName(c, lang).toLowerCase().includes(q) ||
              (c.directionEn ?? "").toLowerCase().includes(q),
          )
          .slice(0, 8)
          .map((c) => ({
            id: `cam-${c.id}`,
            href: `/camera/${c.id}`,
            label: cameraName(c, lang),
            meta: `#${c.id} · ${fmt(c.meanVehicles, 1)} ${t("common.vehiclesPerImage")}`,
            group: "camera" as const,
          }))
      : [];

    return [...pageRows, ...camRows];
  }, [query, lang, pages, t]);

  useEffect(() => {
    if (!open) return;
    const id = window.setTimeout(() => inputRef.current?.focus(), 20);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.clearTimeout(id);
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = prev;
    };
  }, [open, onClose]);

  if (!open) return null;

  const safeActive = Math.min(active, Math.max(rows.length - 1, 0));

  const go = (row: Row) => {
    onClose();
    router.push(row.href);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((i) => (rows.length ? (i + 1) % rows.length : 0));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => (rows.length ? (i - 1 + rows.length) % rows.length : 0));
    } else if (e.key === "Enter" && rows[safeActive]) {
      e.preventDefault();
      go(rows[safeActive]);
    }
  };

  const groups: { key: Row["group"]; label: string }[] = [
    { key: "page", label: t("cmd.pages") },
    { key: "camera", label: t("cmd.cameras") },
  ];

  let index = -1;

  return (
    <div
      className="fixed inset-0 z-[90] flex items-start justify-center bg-canvas/55 px-4 pt-[14vh] backdrop-blur-[6px]"
      role="dialog"
      aria-modal="true"
      aria-label={t("cmd.title")}
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="panel w-full max-w-[560px] overflow-hidden">
        <div className="flex items-center gap-2.5 border-b border-line px-4 py-3">
          <svg
            width="15"
            height="15"
            viewBox="0 0 20 20"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            aria-hidden
            className="shrink-0 text-faint"
          >
            <circle cx="9" cy="9" r="5.5" />
            <path d="m13.5 13.5 3 3" />
          </svg>
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setActive(0);
            }}
            onKeyDown={onKeyDown}
            placeholder={t("cmd.placeholder")}
            aria-label={t("cmd.placeholder")}
            className="w-full bg-transparent text-[13px] text-ink outline-none placeholder:text-faint"
          />
          <kbd className="num rounded-[4px] border border-line px-1.5 py-0.5 text-[10px] text-faint">
            esc
          </kbd>
        </div>

        <div className="max-h-[52vh] overflow-y-auto py-1.5">
          {rows.length === 0 ? (
            <div className="px-4 py-8 text-center text-[12px] text-faint">
              {t("cmd.empty")}
            </div>
          ) : (
            groups.map((g) => {
              const groupRows = rows.filter((r) => r.group === g.key);
              if (!groupRows.length) return null;
              return (
                <div key={g.key}>
                  <div className="px-4 pb-1 pt-2 text-[11px] text-faint">{g.label}</div>
                  {groupRows.map((r) => {
                    index += 1;
                    const i = index;
                    return (
                      <button
                        key={r.id}
                        type="button"
                        onMouseEnter={() => setActive(i)}
                        onClick={() => go(r)}
                        className={`flex w-full cursor-pointer items-center justify-between gap-4 px-4 py-2 text-left text-[12.5px] transition-colors ${
                          i === safeActive ? "bg-panel2 text-ink" : "text-muted"
                        }`}
                      >
                        <span className="min-w-0">
                          <span className="block truncate">{r.label}</span>
                          {r.meta ? (
                            <span className="num block text-[11px] text-faint">{r.meta}</span>
                          ) : null}
                        </span>
                        <span className="num shrink-0 text-[10px] text-faint">↵</span>
                      </button>
                    );
                  })}
                </div>
              );
            })
          )}
        </div>

        <div className="border-t border-line px-4 py-2 text-[11px] text-faint">
          {t("cmd.hint")}
        </div>
      </div>
    </div>
  );
}
