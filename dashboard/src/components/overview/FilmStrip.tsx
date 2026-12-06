"use client";

import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme-mode";
import { fmt, fmtDayShort, fmtHour } from "@/lib/format";

export function FilmStrip({
  heatmap,
  dates,
}: {
  heatmap: number[][];
  dates: { date: string }[];
}) {
  const { t, lang } = useI18n();
  const { theme } = useTheme();
  const heat = (t01: number) =>
    theme === "obsidian" ? 0.16 + t01 * 0.84 : 0.1 + t01 * 0.8;
  const hours = [6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20];
  const values = heatmap.map((c) => c[2]).filter((v): v is number => v != null);
  const max = Math.max(...values);
  const min = Math.min(...values);
  const valueByKey = new Map(heatmap.map((c) => [`${c[0]}-${c[1]}`, c[2]]));

  return (
    <div role="img" aria-label={`${t("overview.filmstrip")}. ${t("overview.filmstripNote")}`}>
      <div className="flex items-end justify-between gap-4">
        <div>
          <div className="text-[13px] font-medium text-ink">{t("overview.filmstrip")}</div>
          <div className="mt-0.5 text-[11px] text-faint">{t("overview.filmstripNote")}</div>
        </div>
        <div className="hidden items-center gap-2 sm:flex">
          <span className="text-[11px] text-faint">{t("overview.legendLow")}</span>
          <span className="h-[7px] w-24 bg-gradient-to-r from-amber/10 to-amber" />
          <span className="text-[11px] text-faint">{t("overview.legendHigh")}</span>
        </div>
      </div>

      <div className="mt-4 overflow-x-auto">
        <div className="min-w-0">
          <div
            className="strip grid items-center gap-x-2"
            style={{ gridTemplateColumns: "auto repeat(15, minmax(0, 1fr))" }}
          >
            <div />
            {hours.map((h) =>
              h % 3 === 0 ? (
                <div
                  key={`h-${h}`}
                  className="num pb-1.5 text-center text-[11px] text-faint"
                >
                  {String(h).padStart(2, "0")}
                </div>
              ) : (
                <div key={`h-${h}`} />
              ),
            )}

            {dates.map((d, di) => (
              <div key={d.date} className="contents">
                <div className="whitespace-nowrap pr-2 text-right text-[11px] text-muted">
                  {fmtDayShort(d.date, lang)}
                </div>
                {hours.map((h) => {
                  const v = valueByKey.get(`${di}-${h}`) ?? null;
                  const t01 = v == null ? 0 : (v - min) / (max - min || 1);
                  return (
                    <div
                      key={`${di}-${h}`}
                      title={`${fmtDayShort(d.date, lang)} ${fmtHour(h)} · ${v == null ? t("common.noData") : `${fmt(v, 2)} ${t("common.vehiclesPerImage")}`}`}
                      className="cell h-[19px] rounded-[1px] transition-transform hover:scale-[1.06]"
                      style={{
                        background:
                          v == null
                            ? "repeating-linear-gradient(135deg, color-mix(in oklab, var(--color-line-strong) 75%, transparent) 0 3px, transparent 3px 6px)"
                            : `color-mix(in oklab, var(--color-amber) ${Math.round(heat(t01) * 100)}%, transparent)`,
                      }}
                    />
                  );
                })}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
