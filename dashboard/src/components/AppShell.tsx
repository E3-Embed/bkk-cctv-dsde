"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { motion } from "motion/react";
import { useI18n } from "@/lib/i18n";
import { ScrollProgress } from "@/components/motion/ScrollProgress";
import { ThemeToggle } from "@/components/ThemeToggle";
import { CommandPalette } from "@/components/CommandPalette";
import { Tour } from "@/components/Tour";
import dashboard from "@/data/dashboard.json";
import type { DashboardData } from "@/lib/types";
import { fmt } from "@/lib/format";

const data = dashboard as DashboardData;

function Mark({ size = 26 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden
      className="shrink-0"
    >
      <path d="M4 11V5.5A1.5 1.5 0 0 1 5.5 4H11" stroke="currentColor" strokeWidth="1.5" />
      <path d="M21 4h5.5A1.5 1.5 0 0 1 28 5.5V11" stroke="currentColor" strokeWidth="1.5" />
      <path d="M28 21v5.5a1.5 1.5 0 0 1-1.5 1.5H21" stroke="currentColor" strokeWidth="1.5" />
      <path d="M11 28H5.5A1.5 1.5 0 0 1 4 26.5V21" stroke="currentColor" strokeWidth="1.5" />
      <circle cx="16" cy="16" r="3.2" fill="var(--color-amber)" />
    </svg>
  );
}

const icons = {
  overview: (
    <>
      <rect x="3" y="3" width="5.5" height="5.5" rx="0.5" />
      <rect x="11.5" y="3" width="5.5" height="5.5" rx="0.5" />
      <rect x="3" y="11.5" width="5.5" height="5.5" rx="0.5" />
      <rect x="11.5" y="11.5" width="5.5" height="5.5" rx="0.5" />
    </>
  ),
  map: (
    <>
      <path d="M3 5.5 8 3l4 2.5L17 3v11.5L12 17l-4-2.5L3 17Z" />
      <path d="M8 3v11.5M12 5.5V17" />
    </>
  ),
  insights: (
    <>
      <path d="M3 16V9M8 16V4M13 16v-5M18 16V7" />
    </>
  ),
  compare: (
    <>
      <path d="M5 3v14M15 3v14" />
      <path d="M2 13h6M12 7h6" />
    </>
  ),
  about: (
    <>
      <circle cx="10" cy="10" r="7.5" />
      <path d="M10 9v5M10 6.2v.2" />
    </>
  ),
};

function NavIcon({ name }: { name: keyof typeof icons }) {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      className="shrink-0 opacity-80"
    >
      {icons[name]}
    </svg>
  );
}

const items = [
  { href: "/", key: "nav.overview", icon: "overview", meta: null },
  { href: "/map", key: "nav.map", icon: "map", meta: "99" },
  { href: "/compare", key: "nav.compare", icon: "compare", meta: null },
  { href: "/insights", key: "nav.insights", icon: "insights", meta: "4" },
  { href: "/about", key: "nav.about", icon: "about", meta: null },
] as const;

export function LanguageToggle({
  compact = false,
  rail = false,
}: {
  compact?: boolean;
  rail?: boolean;
}) {
  const { lang, setLang, t } = useI18n();

  if (rail) {
    return (
      <button
        type="button"
        aria-label={t("lang.switch")}
        title={t("lang.switch")}
        onClick={() => setLang(lang === "th" ? "en" : "th")}
        className="num inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-[6px] border border-line bg-panel2/50 text-[11px] uppercase tracking-[0.06em] text-muted transition-colors hover:text-ink active:translate-y-[1px]"
      >
        {lang === "th" ? "TH" : "EN"}
      </button>
    );
  }

  return (
    <div
      role="group"
      aria-label={t("lang.switch")}
      className="glass-control inline-flex items-center rounded-[6px] p-[2px]"
    >
      {(["th", "en"] as const).map((l) => (
        <button
          key={l}
          type="button"
          aria-pressed={lang === l}
          onClick={() => setLang(l)}
          className={`tap-44 num min-h-[26px] cursor-pointer rounded-[4px] border px-2.5 py-1 text-[11px] uppercase tracking-[0.08em] transition-all duration-150 active:translate-y-[1px] max-lg:min-h-[44px] ${
            lang === l
              ? "border-blue/50 bg-blue/10 text-blue"
              : "border-transparent text-muted hover:text-ink"
          } ${compact ? "px-2" : ""}`}
        >
          {l === "th" ? "ไทย" : "EN"}
        </button>
      ))}
    </div>
  );
}

function Ticker() {
  const { t, lang } = useI18n();
  const { totals } = data;
  const coverage = fmt((totals.coverageOk / totals.coverageRows) * 100, 1);
  return (
    <div className="ticker">
      <span>{t("footer.periodValue")}</span>
      <span>
        {totals.cameras} {t("common.cameras")}
      </span>
      <span>
        {totals.counted.toLocaleString(lang === "th" ? "th-TH" : "en-US")} {t("common.images")}
      </span>
      <span>
        {t("footer.coverageLabel")} {coverage}%
      </span>
      <span className="ml-auto hidden sm:inline">{t("footer.sourceValue")}</span>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { t } = useI18n();
  const collapsed = useSyncExternalStore(
    (onChange) => {
      window.addEventListener("sidebar-change", onChange);
      return () => window.removeEventListener("sidebar-change", onChange);
    },
    () => document.documentElement.dataset.sidebar === "collapsed",
    () => false,
  );

  const toggleSidebar = () => {
    const el = document.documentElement;
    const next = el.dataset.sidebar === "collapsed" ? "expanded" : "collapsed";
    el.dataset.sidebar = next;
    window.localStorage.setItem("bkk-sidebar", next);
    window.dispatchEvent(new Event("sidebar-change"));
  };

  const [paletteOpen, setPaletteOpen] = useState(false);
  const [tourOpen, setTourOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const isActive = (href: string) =>
    href === "/" ? pathname === "/" : pathname.startsWith(href);

  return (
    <div className="min-h-dvh">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[100] focus:rounded-[8px] focus:border focus:border-blue/40 focus:bg-panel focus:px-3 focus:py-2 focus:text-[12px] focus:text-blue"
      >
        {t("nav.skip")}
      </a>
      <ScrollProgress />
      <aside className="sb-aside glass-layer fixed inset-y-0 left-0 z-40 hidden flex-col border-r lg:flex">
        <div className="sb-head flex items-center justify-between gap-2 px-6 pb-5 pt-6">
          <Link href="/" className="sb-brand flex min-w-0 items-center gap-3">
            <span className="text-ink">
              <Mark />
            </span>
            <span className="sb-hide flex flex-col">
              <span className="font-display text-[15px] font-medium leading-tight tracking-[0.01em]">
                {t("brand.name")}
              </span>
              <span className="text-[11px] text-faint">{t("brand.sub")}</span>
            </span>
          </Link>
          <button
            type="button"
            onClick={toggleSidebar}
            aria-label={collapsed ? t("nav.expand") : t("nav.collapse")}
            aria-expanded={!collapsed}
            title={collapsed ? t("nav.expand") : t("nav.collapse")}
            className="inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-[6px] text-faint transition-colors hover:bg-panel2/60 hover:text-ink active:translate-y-[1px]"
          >
            <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" aria-hidden>
              <rect x="3" y="3.5" width="14" height="13" rx="2" />
              <path d="M8 3.5v13" />
            </svg>
          </button>
        </div>

        <div className="sb-divider mx-6 hairline" />

        <button
          type="button"
          onClick={() => setPaletteOpen(true)}
          aria-label={t("cmd.open")}
          title={t("cmd.open")}
          className={`mt-4 flex min-h-[36px] cursor-pointer items-center gap-2.5 rounded-[6px] border border-line px-3 text-[12px] text-muted transition-colors hover:border-line-strong hover:text-ink ${
            collapsed ? "mx-auto w-[36px] justify-center px-0" : "mx-4"
          }`}
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 20 20"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            aria-hidden
            className="shrink-0"
          >
            <circle cx="9" cy="9" r="5.5" />
            <path d="m13.5 13.5 3 3" />
          </svg>
          <span className="sb-hide flex-1 text-left">{t("cmd.open")}</span>
          <kbd className="sb-hide num rounded-[4px] border border-line px-1 py-0.5 text-[10px] text-faint">
            ⌘K
          </kbd>
        </button>

        <button
          type="button"
          onClick={() => setTourOpen(true)}
          aria-label={t("tour.start")}
          title={t("tour.start")}
          className={`mt-2 flex min-h-[36px] cursor-pointer items-center gap-2.5 rounded-[6px] border border-line px-3 text-[12px] text-muted transition-colors hover:border-line-strong hover:text-ink ${
            collapsed ? "mx-auto w-[36px] justify-center px-0" : "mx-4"
          }`}
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 20 20"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden
            className="shrink-0"
          >
            <circle cx="10" cy="10" r="7.5" />
            <path d="M8.5 7.2 13 10l-4.5 2.8Z" fill="currentColor" stroke="none" />
          </svg>
          <span className="sb-hide flex-1 text-left">{t("tour.start")}</span>
        </button>

        <nav className="mt-4 flex flex-col gap-0.5 px-4" aria-label="Main">
          {items.map((it) => {
            const active = isActive(it.href);
            return (
              <Link
                key={it.href}
                href={it.href}
                aria-current={active ? "page" : undefined}
                aria-label={t(it.key)}
                title={t(it.key)}
                className={`relative flex min-h-[40px] items-center gap-3 rounded-[6px] px-3 py-2 text-[13px] transition-all duration-150 hover:translate-x-[1px] ${
                  active ? "text-ink" : "text-muted hover:text-ink"
                }`}
              >
                {active ? (
                  <motion.span
                    layoutId="nav-dot"
                    className="absolute left-0 top-1/2 h-[5px] w-[5px] -translate-y-1/2 rounded-full bg-amber"
                    transition={{ type: "spring", stiffness: 420, damping: 34 }}
                  />
                ) : null}
                <span className="flex flex-1 items-center gap-3">
                  <NavIcon name={it.icon} />
                  <span className="sb-hide flex-1">{t(it.key)}</span>
                  {it.meta ? (
                    <span className="sb-hide num text-[11px] text-faint">{it.meta}</span>
                  ) : null}
                </span>
              </Link>
            );
          })}
        </nav>

        <div className="sb-foot mt-auto px-6 pb-6">
          <div className="sb-controls flex items-center justify-between gap-2 border-t border-line pt-4">
            <div className={collapsed ? "flex flex-col items-center gap-2" : "flex items-center gap-2"}>
              <ThemeToggle />
              <LanguageToggle rail={collapsed} />
            </div>
            <span className="sb-hide num text-[11px] text-faint">v2.0</span>
          </div>
        </div>
      </aside>

      <header className="glass-layer sticky top-0 z-40 border-b lg:hidden">
        <div className="flex items-center justify-between px-4 py-3">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="text-ink">
              <Mark size={22} />
            </span>
            <span className="font-display text-[13px] font-semibold tracking-[0.01em]">
              {t("brand.name")}
            </span>
          </Link>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              aria-label={t("cmd.open")}
              title={t("cmd.open")}
              className="glass-control inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-[8px] text-muted transition-colors hover:text-ink active:translate-y-[1px]"
            >
              <svg width="15" height="15" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" aria-hidden>
                <circle cx="9" cy="9" r="5.5" />
                <path d="m13.5 13.5 3 3" />
              </svg>
            </button>
            <ThemeToggle compact />
            <LanguageToggle compact />
          </div>
        </div>
        <nav
          className="flex gap-3 overflow-x-auto px-4 pb-1.5 [scrollbar-width:none]"
          aria-label="Main"
        >
          {items.map((it) => {
            const active = isActive(it.href);
            return (
              <Link
                key={it.href}
                href={it.href}
                aria-current={active ? "page" : undefined}
                className={`flex min-h-[36px] items-center whitespace-nowrap border-b-2 px-1 text-[12.5px] transition-colors ${
                  active
                    ? "border-amber text-ink"
                    : "border-transparent text-muted"
                }`}
              >
                {t(it.key)}
              </Link>
            );
          })}
        </nav>
      </header>

      <div className="sb-content">
        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full max-w-[1440px] px-4 pb-2 pt-5 sm:px-7 sm:pt-7 lg:px-9 lg:pt-8"
        >
          <Ticker />
          <div className="mt-6">
            <div key={pathname} className="page-enter">
              {children}
            </div>
          </div>
        </main>
        <footer className="mx-auto w-full max-w-[1440px] px-4 pb-8 pt-6 sm:px-7 lg:px-9">
          <div className="ticker border-b-0 border-t-0">
            <span>
              {t("footer.dataLabel")} {t("footer.sourceValue")}
            </span>
            <span>
              {t("footer.periodLabel")} {t("footer.periodValue")}
            </span>
            <span>
              {t("footer.coverageLabel")} {t("footer.coverageValue")}
            </span>
            <span>{t("footer.note")}</span>
          </div>
        </footer>
      </div>
      {paletteOpen ? (
        <CommandPalette open onClose={() => setPaletteOpen(false)} />
      ) : null}
      {tourOpen ? <Tour pathname={pathname} onClose={() => setTourOpen(false)} /> : null}
    </div>
  );
}