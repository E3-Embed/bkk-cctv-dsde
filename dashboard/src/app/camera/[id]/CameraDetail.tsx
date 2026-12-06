"use client";

import Link from "next/link";
import { useI18n } from "@/lib/i18n";
import { cameraName, fmt, fmtInt, fmtSigned, fmtHour, fmtRho } from "@/lib/format";
import { C } from "@/lib/theme";
import type { Camera, CameraSeries, Cluster, ExternalData } from "@/lib/types";
import { Panel, SectionHead, Stat, ClusterDot, Chip } from "@/components/ui";
import { CameraWeekChart } from "@/components/charts/CameraWeekChart";
import { CameraHourProfile } from "@/components/charts/CameraHourProfile";
import { AnimatedNumber } from "@/components/motion/AnimatedNumber";

export function CameraDetail({
  camera,
  series,
  dates,
  cluster,
  external,
}: {
  camera: Camera;
  series: CameraSeries[];
  dates: string[];
  cluster: Cluster | null;
  external: ExternalData;
}) {
  const { t, lang } = useI18n();
  const hours = series.filter((r) => r[1] <= 20);
  const peak = hours.reduce(
    (a, b) => ((b[6] ?? 0) > (a[6] ?? 0) ? b : a),
    hours[0] ?? [0, 6, 0, 0, 0, 0, 0, 0, 0],
  );
  const rainMax = Math.max(camera.rainWet ?? 0, camera.rainDry ?? 0, 1);

  const pois = [
    { label: t("camera.rail"), value: camera.rail },
    { label: t("camera.bus"), value: camera.busStops },
    { label: t("camera.school"), value: camera.schools },
    { label: t("camera.hospital"), value: camera.hospitals },
  ];

  return (
    <div className="flex flex-col gap-6">
      <header>
        <Link
          href="/map"
          className="text-[11px] text-muted transition-colors hover:text-blue"
        >
          ← {t("nav.map")}
        </Link>
        <h1 className="mt-3 text-[clamp(24px,3.4vw,38px)] font-medium leading-[1.15] tracking-[-0.015em]">
          {cameraName(camera, lang)}
        </h1>
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[11.5px] text-muted">
          <span className="num text-faint">#{camera.id}</span>
          {cluster ? (
            <span className="inline-flex items-center gap-1.5">
              <ClusterDot cluster={cluster.id} />
              {lang === "th" ? cluster.labelTh : cluster.labelEn}
            </span>
          ) : null}
          {camera.directionEn ? <span>{camera.directionEn}</span> : null}
          {camera.lat != null && camera.lon != null ? (
            <span className="num text-faint">
              {camera.lat.toFixed(5)}, {camera.lon.toFixed(5)}
            </span>
          ) : null}
          {camera.lanes != null ? (
            <span>
              {t("common.lanes")} {camera.lanes}
            </span>
          ) : null}
        </div>
      </header>

      <section className="grid grid-cols-2 border-y border-line sm:grid-cols-3 sm:divide-x sm:divide-line">
        <div className="min-w-0 py-4 pr-4">
          <Stat
            label={t("common.average")}
            value={<AnimatedNumber value={camera.meanVehicles ?? 0} digits={1} />}
            unit={t("common.vehiclesPerImage")}
            note={`${t("common.peak")} ${fmtHour(peak[1])} · ${fmt(peak[6], 1)}`}
          />
        </div>
        <div className="min-w-0 py-4 pl-4 sm:px-5">
          <Stat
            label={t("common.counted")}
            value={<AnimatedNumber value={camera.counted} />}
            unit={t("common.images")}
            note={`${fmtInt(camera.images)} ${t("common.images")}`}
          />
        </div>
        <div className="col-span-2 min-w-0 border-t border-line py-4 pr-4 sm:col-span-1 sm:border-t-0 sm:px-5">
          <Stat
            label={t("camera.usableShare")}
            value={<AnimatedNumber value={camera.usablePct ?? 0} digits={1} />}
            unit="%"
            note={`${fmtInt(camera.counted)} / ${fmtInt(camera.images)}`}
          />
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-3">
        <Panel className="p-5 sm:p-6 lg:col-span-2">
          <SectionHead title={t("camera.weekTitle")} desc={t("camera.weekDesc")} />
          <div className="mt-4">
            <CameraWeekChart series={series} dates={dates} />
          </div>
          <p className="mt-2 text-[11px] text-faint">
            {t("camera.partialHour")} · {t("ext.caveat")}
          </p>
        </Panel>
        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("camera.hourTitle")} desc={t("camera.hourDesc")} />
          <div className="mt-4">
            <CameraHourProfile series={series} />
          </div>
        </Panel>
      </section>

      <section className="grid gap-4 lg:grid-cols-3">
        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("camera.rainTitle")} desc={t("camera.rainDesc")} />
          {camera.rainEffect == null ? (
            <p className="mt-6 text-[12px] text-faint">{t("camera.noRain")}</p>
          ) : (
            <div className="mt-5">
              <div className="flex items-baseline justify-between gap-3">
                <span className="num text-[26px] leading-none text-ink">
                  {fmtSigned(camera.rainEffect, 1)}
                </span>
                <span className="text-[11px] text-muted">
                  {fmtSigned(camera.rainPct, 1)}%
                </span>
              </div>
              <div className="mt-1 text-[11px] text-faint">{t("common.vehiclesPerImage")}</div>

              <div className="mt-4 flex flex-col gap-2.5">
                {[
                  { label: t("camera.rainWet"), value: camera.rainWet, color: C.sky },
                  { label: t("camera.rainDry"), value: camera.rainDry, color: C.amber },
                ].map((r) => (
                  <div key={r.label}>
                    <div className="flex justify-between text-[11px]">
                      <span className="text-muted">{r.label}</span>
                      <span className="num text-ink">{fmt(r.value, 2)}</span>
                    </div>
                    <div className="mt-1 h-[5px] w-full bg-line/60">
                      <div
                        className="h-full"
                        style={{
                          width: `${((r.value ?? 0) / rainMax) * 100}%`,
                          background: r.color,
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <div className="mt-4 border-t border-line pt-3">
                <Chip tone={camera.rainSignificant ? "amber" : "line"}>
                  {camera.rainSignificant
                    ? t("camera.rainSignificant", { p: camera.rainPFam ?? "" })
                    : t("camera.rainNotSignificant", { p: camera.rainPFam ?? "" })}
                </Chip>
              </div>
            </div>
          )}
        </Panel>

        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("camera.poiTitle")} desc={t("camera.poiDesc")} />
          <div className="mt-5 grid grid-cols-2 gap-x-4 gap-y-5">
            {pois.map((p) => (
              <div key={p.label}>
                <div className="num text-[24px] leading-none text-ink">
                  {p.value ?? "–"}
                </div>
                <div className="mt-1 text-[11px] text-faint">{p.label}</div>
              </div>
            ))}
          </div>
          <div className="mt-5 border-t border-line pt-3 text-[11px] text-faint">
            {t("cluster.poiNote")}
          </div>
        </Panel>

        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("ext.panelTitle")} desc={t("ext.panelDesc")} />
          <div className="mt-5 flex flex-col gap-5">
            <div>
              <div className="text-[11px] text-muted">{t("ext.traffyLabel")}</div>
              <div className="mt-1 flex flex-wrap items-baseline gap-x-1.5">
                <span className="num text-[26px] leading-none text-ink">{camera.traffyAll ?? "–"}</span>
                <span className="text-[11px] text-faint">
                  {t("ext.traffyValue", { n: camera.traffyTraffic ?? "–" })}
                </span>
              </div>
              <div className="mt-1 text-[11px] text-faint">
                {t("ext.traffyMedian", {
                  all: external.traffy.medianAll,
                  traffic: external.traffy.medianTraffic,
                })}
              </div>
            </div>
            <div>
              <div className="text-[11px] text-muted">{t("ext.rhoLabel")}</div>
              {camera.pmRho == null ? (
                <div className="mt-1 text-[12px] text-faint">
                  {t("ext.rhoNone", { n: external.rho.minHours })}
                </div>
              ) : (
                <>
                  <div className="num mt-1 text-[26px] leading-none text-ink">
                    {fmtRho(camera.pmRho)}
                  </div>
                  <div className="mt-1 text-[11px] text-faint">
                    {t("ext.rhoNote", { n: camera.pmHours })} · {t("common.median")}{" "}
                    {fmtRho(external.rho.median)}
                  </div>
                </>
              )}
            </div>
          </div>
          <div className="mt-5 border-t border-line pt-3 text-[11px] leading-relaxed text-faint">
            {t("ext.traffyCaveat")}
          </div>
        </Panel>
      </section>
    </div>
  );
}
