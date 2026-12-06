"use client";

import dashboard from "@/data/dashboard.json";
import type { DashboardData } from "@/lib/types";
import { useI18n } from "@/lib/i18n";
import { Panel, SectionHead } from "@/components/ui";

const data = dashboard as DashboardData;
const REPO = "https://github.com/E3-Embed/bkk-cctv-dsde";

export default function AboutPage() {
  const { t, lang } = useI18n();
  const generated = new Date(data.generatedAt).toLocaleDateString(
    lang === "th" ? "th-TH" : "en-GB",
    { day: "numeric", month: "short", year: "numeric" },
  );

  const steps = [
    { n: "01", title: t("about.p1"), desc: t("about.p1d") },
    { n: "02", title: t("about.p3"), desc: t("about.p3d") },
    { n: "03", title: t("about.p5"), desc: t("about.p5d") },
  ];

  const numbers = [
    { label: t("about.n1"), value: "61,319", unit: "" },
    { label: t("about.n2"), value: "60,204", unit: "" },
    { label: t("about.n4"), value: "41,797", unit: "" },
    { label: t("about.n5"), value: "2.51", unit: t("common.vehiclesPerImage") },
  ];

  const links = [
    { label: t("about.linkData"), href: `${REPO}/blob/main/docs/data_engineering.md` },
    { label: t("about.linkCv"), href: `${REPO}/blob/main/docs/computer_vision.md` },
    { label: t("about.linkInsights"), href: `${REPO}/blob/main/reports/traffic_insights.md` },
    { label: t("about.linkNotebook"), href: `${REPO}/blob/main/notebooks/traffic_data_science.ipynb` },
    { label: t("about.linkExternal"), href: `${REPO}/blob/main/docs/external_data.md` },
  ];

  return (
    <div className="flex flex-col gap-8">
      <header>
        <h1 className="max-w-[26ch] text-[clamp(26px,3.8vw,42px)] font-medium leading-[1.15] tracking-[-0.015em]">
          {t("about.title")}
        </h1>
        <p className="mt-3 max-w-[74ch] text-[13px] leading-relaxed text-muted">
          {t("about.lede")}
        </p>
      </header>

      <Panel className="p-5 sm:p-6">
        <SectionHead title={t("about.pipelineTitle")} desc={t("about.pipelineDesc")} />
        <ol className="mt-5 grid grid-cols-1 gap-x-3 gap-y-4 sm:grid-cols-3">
          {steps.map((s, i) => (
            <li key={s.n} className="relative border-t border-line pt-3">
              <span className="absolute -top-px left-0 h-px w-8 bg-amber" />
              <div className="num text-[11px] text-amber">{s.n}</div>
              <div className="mt-1.5 text-[12.5px] text-ink">{s.title}</div>
              <div className="mt-1 text-[11px] leading-relaxed text-faint">{s.desc}</div>
              {i < steps.length - 1 ? (
                <span className="absolute right-0 top-0 hidden text-[11px] text-line-strong sm:block">
                  →
                </span>
              ) : null}
            </li>
          ))}
        </ol>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("about.data")} desc={t("about.dataDesc")} />
        </Panel>
        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("about.method")} desc={t("about.methodDesc")} />
        </Panel>
        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("about.limits")} desc={t("about.limitsDesc")} />
        </Panel>
      </div>

      <section className="grid gap-4 lg:grid-cols-2">
        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("about.numbersTitle")} />
          <div className="mt-4 border-t border-line">
            {numbers.map((n) => (
              <div
                key={n.label}
                className="flex items-baseline justify-between gap-4 border-b border-line/70 py-2.5"
              >
                <span className="text-[11.5px] text-muted">{n.label}</span>
                <span className="num text-[17px] text-ink">
                  {n.value}
                  {n.unit ? <span className="ml-1 text-[11px] text-faint">{n.unit}</span> : null}
                </span>
              </div>
            ))}
          </div>
          <p className="mt-3 text-[11px] leading-relaxed text-faint">{t("about.notDesc")}</p>
        </Panel>

        <Panel className="p-5 sm:p-6">
          <SectionHead title={t("about.linksTitle")} desc={t("about.linksDesc")} />
          <div className="mt-4 border-t border-line">
            {links.map((l) => (
              <a
                key={l.href}
                href={l.href}
                target="_blank"
                rel="noreferrer"
                className="group flex items-center justify-between gap-3 border-b border-line/70 py-2.5 text-[12px] text-muted transition-colors hover:text-blue"
              >
                <span>{l.label}</span>
                <span className="num text-[11px] text-faint group-hover:text-blue">↗</span>
              </a>
            ))}
          </div>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-[11px] text-faint">
            <span>
              {t("about.generated")} {generated} · {data.source.commit}
            </span>
            <a href={REPO} target="_blank" rel="noreferrer" className="link-underline hover:text-blue">
              E3-Embed/bkk-cctv-dsde
            </a>
          </div>
        </Panel>
      </section>

      <p className="border-t border-line pt-4 text-[11px] leading-relaxed text-faint">
        {t("about.built")}
      </p>
    </div>
  );
}
