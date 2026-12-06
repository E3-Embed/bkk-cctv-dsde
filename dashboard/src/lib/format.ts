import type { Lang } from "./types";

const thMonths = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."];
const enMonths = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const thDays = ["อา.", "จ.", "อ.", "พ.", "พฤ.", "ศ.", "ส."];
const enDays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

export function fmt(value: number | null | undefined, digits = 1): string {
  if (value == null || !Number.isFinite(value)) return "–";
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

export function fmtInt(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return "–";
  return new Intl.NumberFormat("en-US").format(Math.round(value));
}

export function fmtSigned(value: number | null | undefined, digits = 1): string {
  if (value == null || !Number.isFinite(value)) return "–";
  return `${value > 0 ? "+" : ""}${fmt(value, digits)}`;
}

export function fmtHour(hour: number): string {
  return `${String(hour).padStart(2, "0")}:00`;
}

function parts(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  return { y, m, d, date: new Date(Date.UTC(y, m - 1, d)) };
}

export function fmtDayShort(iso: string, lang: Lang): string {
  const { d, m, date } = parts(iso);
  const weekday = (lang === "th" ? thDays : enDays)[date.getUTCDay()];
  const month = (lang === "th" ? thMonths : enMonths)[m - 1];
  return lang === "th" ? `${weekday} ${d} ${month}` : `${weekday} ${d} ${month}`;
}

export function fmtDay(iso: string, lang: Lang): string {
  const { d, date } = parts(iso);
  return `${(lang === "th" ? thDays : enDays)[date.getUTCDay()]} ${d}`;
}

export function fmtDateRange(from: string, to: string, lang: Lang): string {
  const a = parts(from);
  const b = parts(to);
  if (lang === "th") {
    return `${a.d}–${b.d} ${thMonths[b.m - 1]} ${b.y + 543}`;
  }
  return `${a.d}–${b.d} ${enMonths[b.m - 1]} ${b.y}`;
}

export function fmtWeekday(iso: string, lang: Lang): string {
  const { date } = parts(iso);
  return (lang === "th" ? thDays : enDays)[date.getUTCDay()];
}

export function cameraName(
  camera: { nameTh: string; nameEn: string },
  lang: Lang,
): string {
  return lang === "th" ? camera.nameTh : camera.nameEn || camera.nameTh;
}

export function clusterLabel(
  cluster: { labelTh: string; labelEn: string },
  lang: Lang,
): string {
  return lang === "th" ? cluster.labelTh : cluster.labelEn;
}

/** Correlation with sign, two decimals; values that round to zero show as 0.00. */
export function fmtRho(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return "–";
  return Math.abs(value) < 0.005 ? "0.00" : fmtSigned(value, 2);
}
