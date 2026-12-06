"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import dashboard from "@/data/dashboard.json";
import type { Camera, Cluster, DashboardData } from "@/lib/types";
import { useI18n } from "@/lib/i18n";
import { cameraName, fmt } from "@/lib/format";
import { CLUSTER_COLORS } from "@/lib/theme";
import { Panel, ClusterDot } from "@/components/ui";

const MapCanvas = dynamic(() => import("./MapCanvas"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full w-full flex-col items-center justify-center gap-3 bg-panel2/40">
      <div className="h-[10px] w-[120px] animate-pulse rounded-[2px] bg-line" />
      <div className="h-[10px] w-[72px] animate-pulse rounded-[2px] bg-line" />
      <span className="sr-only">Map</span>
    </div>
  ),
});

const data = dashboard as DashboardData;

export function MapShell() {
  const { t, lang } = useI18n();
  const params = useSearchParams();
  const router = useRouter();
  const clusterParam = params.get("cluster");
  const cluster =
    clusterParam === "1" || clusterParam === "2" || clusterParam === "3"
      ? Number(clusterParam)
      : null;
  const setCluster = (value: number | null) => {
    router.replace(value ? `/map?cluster=${value}` : "/map", { scroll: false });
  };
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Camera | null>(null);
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "/") return;
      const t = e.target as HTMLElement | null;
      const typing =
        t instanceof HTMLInputElement ||
        t instanceof HTMLTextAreaElement ||
        t?.isContentEditable;
      if (typing) return;
      e.preventDefault();
      searchRef.current?.focus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const clusters = data.clusters as Cluster[];

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return data.cameras.filter((c) => {
      if (cluster && c.cluster !== cluster) return false;
      if (!q) return true;
      return (
        String(c.id).includes(q) ||
        c.nameTh.toLowerCase().includes(q) ||
        c.nameEn.toLowerCase().includes(q) ||
        (c.directionEn ?? "").toLowerCase().includes(q)
      );
    });
  }, [cluster, query]);

  const selectedCluster = selected?.cluster
    ? clusters.find((c) => c.id === selected.cluster)
    : null;

  return (
    <div className="flex flex-col gap-5">
      <header>
        <h1 className="text-[clamp(26px,3.4vw,38px)] font-medium leading-[1.15] tracking-[-0.015em]">
          {t("map.title")}
        </h1>
        <p className="mt-2 max-w-[64ch] text-[13px] leading-relaxed text-muted">
          {t("map.lede")}
        </p>
      </header>

      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            aria-pressed={cluster === null}
            onClick={() => setCluster(null)}
            className={`min-h-[38px] cursor-pointer rounded-[8px] border px-2.5 py-2 text-[11.5px] transition-all duration-150 active:translate-y-[1px] ${
              cluster === null
                ? "border-blue/40 bg-blue/10 text-blue"
                : "border-line text-muted hover:border-line-strong hover:text-ink"
            }`}
          >
            {t("map.all")} · 99
          </button>
          {clusters.map((c) => (
            <button
              key={c.id}
              type="button"
              aria-pressed={cluster === c.id}
              onClick={() => setCluster(c.id)}
              className={`flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-[8px] border px-2.5 py-2 text-[11.5px] transition-all duration-150 active:translate-y-[1px] ${
                cluster === c.id
                  ? "border-blue/40 bg-blue/10 text-blue"
                  : "border-line text-muted hover:border-line-strong hover:text-ink"
              }`}
            >
              <ClusterDot cluster={c.id} size={7} />
              {lang === "th" ? c.labelTh : c.labelEn}
              <span className="num text-[11px] text-faint">{c.count}</span>
            </button>
          ))}
        </div>

        <div className="flex items-center gap-3 sm:ml-auto">
          <span className="num hidden text-[11px] text-faint sm:block">
            {t("map.showing", { n: visible.length })}
          </span>
          <input
            ref={searchRef}
            type="search"
            name="camera-search"
            autoComplete="off"
            spellCheck={false}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("map.search")}
            aria-label={t("map.search")}
            title="/"
            className="min-h-[38px] w-full rounded-[8px] border border-line bg-panel px-2.5 py-2 text-[12px] text-ink transition-colors placeholder:text-faint focus:border-blue/60 sm:w-[250px]"
          />
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[310px_1fr]">
        <Panel className="order-2 flex max-h-[520px] flex-col overflow-hidden lg:order-1 lg:h-[calc(100dvh-250px)] lg:max-h-none">
          <div className="border-b border-line px-4 py-2.5 text-[11px] text-faint" aria-live="polite">
            {t("map.showing", { n: visible.length })}
          </div>
          <div className="flex-1 overflow-y-auto">
            {visible.length === 0 ? (
              <div className="px-4 py-10 text-center text-[12px] text-faint">
                {t("map.noResult")}
              </div>
            ) : (
              visible.map((c) => {
                const active = selected?.id === c.id;
                return (
                  <button
                    key={c.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setSelected(c)}
                    className={`flex w-full cursor-pointer items-center gap-2.5 border-b border-line/60 px-4 py-2 text-left transition-colors active:bg-panel2/40 hover:bg-panel2/60 ${
                      active ? "bg-panel2" : ""
                    }`}
                  >
                    <ClusterDot cluster={c.cluster} size={7} />
                    <span className="min-w-0 flex-1">
                      <span
                        className={`block text-[12px] leading-snug ${active ? "text-blue" : "text-ink"}`}
                      >
                        {cameraName(c, lang)}
                      </span>
                      <span className="num text-[11px] text-faint">
                        #{c.id}
                        {c.directionEn ? ` · ${c.directionEn}` : ""}
                      </span>
                    </span>
                    <span className="num shrink-0 text-[12px] text-muted">
                      {fmt(c.meanVehicles, 1)}
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </Panel>

        <Panel className="relative order-1 flex h-[52vh] min-h-[380px] flex-col overflow-hidden lg:order-2 lg:h-[calc(100dvh-250px)]">
          <div className="relative min-h-0 flex-1">
            <MapCanvas
              cameras={visible}
              selected={selected}
              onSelect={setSelected}
              clusters={clusters}
            />
          </div>

          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-line bg-panel px-3 py-1.5 text-[11px] text-muted sm:hidden">
            {clusters.map((c) => (
              <span key={c.id} className="flex items-center gap-1.5">
                <span
                  className="h-[7px] w-[7px] rounded-full"
                  style={{ background: CLUSTER_COLORS[c.id] }}
                />
                {lang === "th" ? c.labelTh : c.labelEn}
              </span>
            ))}
            <span className="ml-auto text-faint">{t("map.volume")}</span>
          </div>

          <div className="glass-layer pointer-events-none absolute left-3 top-3 z-[500] hidden max-w-[230px] rounded-[8px] border border-line px-3 py-2 sm:block">
            <div className="flex flex-col gap-1 max-sm:flex-row max-sm:items-center max-sm:gap-x-3">
              {clusters.map((c) => (
                <div key={c.id} className="flex items-center gap-2 text-[11px] text-muted">
                  <span
                    className="h-[7px] w-[7px] rounded-full"
                    style={{ background: CLUSTER_COLORS[c.id] }}
                  />
                  {lang === "th" ? c.labelTh : c.labelEn}
                </div>
              ))}
              <div className="mt-1 border-t border-line pt-1 text-[11px] leading-snug text-faint max-sm:hidden">
                {t("map.volume")}
              </div>
            </div>
          </div>

          {selected ? (
            <div className="glass-layer absolute bottom-8 left-3 z-[500] w-[280px] rounded-[8px] border border-line p-3 shadow-[0_16px_40px_-28px_rgba(24,32,31,0.4)]">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-[12.5px] leading-snug text-ink">
                    {cameraName(selected, lang)}
                  </div>
                  <div className="num text-[11px] text-faint">
                    #{selected.id}
                    {selectedCluster
                      ? ` · ${lang === "th" ? selectedCluster.labelTh : selectedCluster.labelEn}`
                      : ""}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="cursor-pointer text-[14px] leading-none text-faint hover:text-ink"
                  aria-label={t("common.close")}
                >
                  ×
                </button>
              </div>
              <div className="mt-2 flex items-end justify-between gap-3">
                <div>
                  <div className="num text-[22px] leading-none text-ink">
                    {fmt(selected.meanVehicles, 1)}
                  </div>
                  <div className="mt-1 text-[11px] text-faint">
                    {t("common.vehiclesPerImage")}
                  </div>
                </div>
                <Link
                  href={`/camera/${selected.id}`}
                  className="rounded-[8px] border border-blue/40 bg-blue/10 px-2.5 py-1.5 text-[11px] text-blue transition-colors hover:bg-blue/15"
                >
                  {t("map.open")}
                </Link>
              </div>
            </div>
          ) : null}
        </Panel>
      </div>

      <p className="text-[11px] text-faint">
        {t("map.tiles")} · {t("map.volume")}
      </p>
    </div>
  );
}
