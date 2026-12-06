"use client";

import { useI18n } from "@/lib/i18n";
import { fmt } from "@/lib/format";
import { VEHICLE_COLORS } from "@/lib/theme";

type Mix = { key: string; value: number; share: number }[];

export function VehicleMix({ data }: { data: Mix }) {
  const { t } = useI18n();
  const total = data.reduce((a, d) => a + d.value, 0);

  return (
    <div role="img" aria-label={t("overview.mixTitle")} className="flex h-full flex-col justify-center gap-6 px-1 py-2">
      <div>
        <div className="flex h-[26px] w-full overflow-hidden rounded-[8px]">
          {data.map((d) => (
            <div
              key={d.key}
              title={`${t(`chart.${d.key}`)} · ${d.share}%`}
              style={{
                width: `${(d.value / total) * 100}%`,
                background: VEHICLE_COLORS[d.key as keyof typeof VEHICLE_COLORS],
              }}
            />
          ))}
        </div>
      </div>

      <div className="flex flex-col gap-2.5">        {data.map((d) => (
          <div key={d.key} className="flex items-center gap-2 text-[12px]">
            <span
              className="h-[8px] w-[8px] shrink-0"
              style={{ background: VEHICLE_COLORS[d.key as keyof typeof VEHICLE_COLORS] }}
            />
            <span className="flex-1 text-muted">{t(`chart.${d.key}`)}</span>
            <span className="num text-ink">{fmt(d.value, 2)}</span>
            <span className="num w-12 text-right text-faint">{fmt(d.share, 1)}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}
