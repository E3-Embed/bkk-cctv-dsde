"use client";

import { useTheme } from "@/lib/theme-mode";
import { useI18n } from "@/lib/i18n";

function SunIcon() {
  return (
    <svg
      width="17"
      height="17"
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.3"
      strokeLinecap="round"
      aria-hidden
    >
      <circle cx="10" cy="10" r="3.4" />
      <path d="M10 2v1.6M10 16.4V18M2 10h1.6M16.4 10H18M4.3 4.3l1.1 1.1M14.6 14.6l1.1 1.1M15.7 4.3l-1.1 1.1M5.4 14.6l-1.1 1.1" />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg
      width="17"
      height="17"
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.3"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      <path d="M16.5 12.4A6.8 6.8 0 0 1 7.6 3.5a6.8 6.8 0 1 0 8.9 8.9Z" />
    </svg>
  );
}

export function ThemeToggle({ compact = false }: { compact?: boolean }) {
  const { theme, setTheme } = useTheme();
  const { t } = useI18n();
  const dark = theme === "obsidian";
  const label = dark ? t("theme.toLight") : t("theme.toDark");
  const next = dark ? "daylight" : "obsidian";

  const apply = (e: React.MouseEvent<HTMLButtonElement>) => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const doc = document as Document & {
      startViewTransition?: (cb: () => void) => { finished: Promise<void> };
    };
    if (!doc.startViewTransition || reduce) {
      setTheme(next);
      return;
    }
    const x = e.clientX;
    const y = e.clientY;
    document.documentElement.style.setProperty("--vt-x", `${x}px`);
    document.documentElement.style.setProperty("--vt-y", `${y}px`);
    doc.startViewTransition(() => {
      setTheme(next);
    });
  };

  return (
    <button
      type="button"
      onClick={apply}
      aria-label={label}
      title={label}
      className={`tap-44 glass-control inline-flex cursor-pointer items-center justify-center rounded-[8px] text-muted transition-all duration-150 hover:text-ink active:translate-y-[1px] max-lg:min-h-[44px] max-lg:min-w-[44px] ${
        compact ? "h-8 w-8" : "h-9 w-9"
      }`}
    >
      {dark ? <SunIcon /> : <MoonIcon />}
    </button>
  );
}
