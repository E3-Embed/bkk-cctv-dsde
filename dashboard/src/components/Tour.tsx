"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useI18n } from "@/lib/i18n";

const STEPS: Record<string, string[]> = {
  "/": ["hero", "film", "hourly", "daily", "top"],
  "/map": ["hero", "filters", "map"],
  "/compare": ["hero", "pickers", "chart", "summary"],
  "/insights": ["hero", "f1", "f2", "f3", "f4"],
  "/camera": ["hero", "stats", "week", "rain"],
};

type Box = { top: number; left: number; width: number; height: number };

export function Tour({
  pathname,
  onClose,
}: {
  pathname: string;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const [i, setI] = useState(0);
  const [box, setBox] = useState<Box | null>(null);
  const [content, setContent] = useState({ title: "", desc: "" });
  const targetRef = useRef<HTMLElement | null>(null);

  const key = pathname.startsWith("/camera/") ? "/camera" : pathname;
  const steps = STEPS[key] ?? STEPS["/"];
  const total = steps.length;

  const measure = useCallback(() => {
    const el = targetRef.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    setBox({ top: r.top, left: r.left, width: r.width, height: r.height });
  }, []);

  useEffect(() => {
    const el = document.querySelector<HTMLElement>(`[data-tour="${steps[i]}"]`);
    targetRef.current = el;
    if (!el) {
      // ข้ามขั้นที่ไม่มีบนหน้านี้ ถ้าเป็นขั้นสุดท้ายให้ปิด tour (ไม่ให้ i เพิ่มเกินจำนวนขั้น)
      const skip = window.setTimeout(() => (i < total - 1 ? setI(i + 1) : onClose()), 0);
      return () => window.clearTimeout(skip);
    }
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
    const heading = el.querySelector("h1, h2");
    const para = el.querySelector("p");
    const id = window.setTimeout(() => {
      setContent({
        title: heading?.textContent?.trim() || "",
        desc: (para?.textContent ?? "").trim().slice(0, 180),
      });
      measure();
    }, reduce ? 30 : 380);
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, { passive: true });
    return () => {
      window.clearTimeout(id);
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure);
    };
  }, [i, steps, total, measure, onClose]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowRight") setI((v) => Math.min(v + 1, total - 1));
      if (e.key === "ArrowLeft") setI((v) => Math.max(v - 1, 0));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose, total]);

  const last = i >= total - 1;
  const vw = typeof window !== "undefined" ? window.innerWidth : 1440;
  const vh = typeof window !== "undefined" ? window.innerHeight : 900;
  const cardW = Math.min(340, vw - 32);
  const top = box
    ? box.top + box.height + 12 + 200 < vh
      ? box.top + box.height + 12
      : Math.max(16, box.top - 208)
    : 80;
  const left = box ? Math.min(Math.max(16, box.left), vw - cardW - 16) : 16;

  return (
    <div className="fixed inset-0 z-[80]" role="dialog" aria-modal="true" aria-label={t("tour.start")}>
      {box ? (
        <div
          aria-hidden
          className="pointer-events-none fixed rounded-[10px] border-2 border-amber transition-all duration-200"
          style={{
            top: box.top - 6,
            left: box.left - 6,
            width: box.width + 12,
            height: box.height + 12,
            boxShadow: "0 0 0 9999px rgba(5,5,6,0.62)",
          }}
        />
      ) : null}
      <div
        className="panel fixed w-full max-w-[340px] p-4"
        style={{ top, left, width: cardW }}
      >
        <div className="num text-[11px] text-faint">
          {t("tour.step", { n: i + 1, m: total })}
        </div>
        <div className="mt-1.5 font-display text-[16px] font-medium leading-snug text-ink">
          {content.title}
        </div>
        {content.desc ? (
          <p className="mt-1.5 text-[12px] leading-relaxed text-muted">{content.desc}</p>
        ) : null}
        <div className="mt-4 flex items-center gap-2">
          <button
            type="button"
            onClick={onClose}
            className="min-h-[36px] cursor-pointer rounded-[6px] px-2.5 text-[11.5px] text-faint transition-colors hover:text-ink"
          >
            {t("tour.skip")}
          </button>
          <span className="flex-1" />
          {i > 0 ? (
            <button
              type="button"
              onClick={() => setI((v) => Math.max(v - 1, 0))}
              className="min-h-[36px] cursor-pointer rounded-[6px] border border-line px-3 text-[11.5px] text-muted transition-colors hover:text-ink"
            >
              {t("tour.prev")}
            </button>
          ) : null}
          <button
            type="button"
            onClick={() => (last ? onClose() : setI((v) => Math.min(v + 1, total - 1)))}
            className="min-h-[36px] cursor-pointer rounded-[6px] bg-ink px-3 text-[11.5px] text-canvas transition-opacity hover:opacity-90 active:translate-y-[1px]"
          >
            {last ? t("tour.done") : t("tour.next")}
          </button>
        </div>
      </div>
    </div>
  );
}
