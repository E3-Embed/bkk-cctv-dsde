/**
 * แปลง CSV จากโปรเจกต์หลักเป็น JSON สำหรับ dashboard
 * รัน: npm run data
 */
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "..", "..");
const outDir = resolve(here, "..", "src", "data");
mkdirSync(outDir, { recursive: true });

const HOURS = Array.from({ length: 16 }, (_, i) => i + 6); // 06:00–21:00

function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"') {
        if (text[i + 1] === '"') {
          field += '"';
          i++;
        } else quoted = false;
      } else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") {
      row.push(field);
      field = "";
    } else if (c === "\n") {
      row.push(field);
      field = "";
      if (row.some((v) => v !== "")) rows.push(row);
      row = [];
    } else if (c !== "\r") field += c;
  }
  if (field !== "" || row.length) {
    row.push(field);
    if (row.some((v) => v !== "")) rows.push(row);
  }
  const [header, ...body] = rows;
  return body.map((r) =>
    Object.fromEntries(header.map((h, i) => [h.trim(), (r[i] ?? "").trim()])),
  );
}

const readCsv = (p) => parseCsv(readFileSync(resolve(root, p), "utf8"));
const num = (v) => (v === "" || v == null ? null : Number(v));
const round = (v, d = 2) =>
  v == null || !Number.isFinite(v) ? null : Number(v.toFixed(d));

// ---------- ต้นทาง ----------
const cameraHours = readCsv("data/processed/yolo26s_finetuned_gpu/camera_hour_cv.csv");
const cameraInfo = readCsv("data/raw/cctv_info.csv");
const coverage = readCsv("data/processed/camera_hour_coverage.csv");
const clusterMembers = readCsv("data/processed/traffic_analysis/cluster_members.csv");
const clusterProfiles = readCsv("data/processed/traffic_analysis/cluster_profiles.csv");
const tidalSwing = readCsv("data/processed/traffic_analysis/tidal_swing.csv");
const tidalProfiles = readCsv("data/processed/traffic_analysis/tidal_hour_profiles.csv");
const rainEffect = readCsv("data/processed/traffic_analysis/rain_camera_effect.csv");
const lagPeaks = readCsv("data/processed/traffic_analysis/ratchada_lag_peaks.csv");

// ---------- กล้อง ----------
const infoById = new Map(cameraInfo.map((r) => [Number(r.camera_id), r]));
const clusterById = new Map(clusterMembers.map((r) => [Number(r.camera_id), r]));
const rainById = new Map(rainEffect.map((r) => [Number(r.camera_id), r]));

const usableViews = new Map();
const totalImages = new Map();
const countedImages = new Map();
const hourCount = new Map();
for (const r of cameraHours) {
  const id = Number(r.camera_id);
  usableViews.set(id, (usableViews.get(id) ?? 0) + Number(r.mean_n_vehicle));
  totalImages.set(id, (totalImages.get(id) ?? 0) + Number(r.n_images));
  countedImages.set(id, (countedImages.get(id) ?? 0) + Number(r.n_counted));
  hourCount.set(id, (hourCount.get(id) ?? 0) + 1);
}

// ชื่ออังกฤษที่มีความหมาย (ข้อมูลต้นทางบางแถวเป็น "connect BMAcctv")
function englishName(info) {
  const candidates = [info.location_en, info.location_detail_en].filter(Boolean);
  const good = candidates.find(
    (v) =>
      !/connect\s*bma/i.test(v) &&
      !/^connect\s/i.test(v) &&
      !/\d{2,}\s*$/.test(v) &&
      v.length > 3,
  );
  return good ?? info.location;
}

const clusterNames = {
  1: { th: "พีคเช้า", en: "Morning peak" },
  2: { th: "พีคเย็นสูง", en: "High evening peak" },
  3: { th: "พีคเย็นต่ำ", en: "Low evening peak" },
};

const cameras = [...clusterById.keys()]
  .sort((a, b) => a - b)
  .map((id) => {
    const info = infoById.get(id) ?? {};
    const member = clusterById.get(id) ?? {};
    const rain = rainById.get(id) ?? {};
    const views = hourCount.get(id) ?? 0;
    const imgs = totalImages.get(id) ?? 0;
    const counted = countedImages.get(id) ?? 0;
    return {
      id,
      nameTh: info.location ?? member.name_th ?? `กล้อง ${id}`,
      nameEn: englishName(info),
      detailTh: info.location_detail ?? "",
      directionEn: member.direction_en && member.direction_en !== "nan" ? member.direction_en : null,
      lat: round(num(info.latitude), 5),
      lon: round(num(info.longitude), 5),
      cluster: member.cluster ? Number(member.cluster) : null,
      meanVehicles: round(num(member.mean_vehicles)),
      hours: views,
      images: imgs,
      counted,
      usablePct: imgs ? round((counted / imgs) * 100, 1) : null,
      rainEffect: round(num(rain.effect_vehicles)),
      rainPct: round(num(rain.effect_pct), 1),
      rainWet: round(num(rain.wet_mean)),
      rainDry: round(num(rain.dry_mean)),
      rainPFam: round(num(rain.p_family), 4),
      rainSupported: rain.supported === "True",
      rainSignificant: num(rain.p_family) != null && Number(rain.p_family) < 0.05,
      rail: num(member.n_rail_station_300m),
      busStops: num(member.n_bus_stop_300m),
      schools: num(member.n_school_300m),
      hospitals: num(member.n_hospital_300m),
      lanes: num(member.road_lanes),
    };
  });

// ---------- ภาพรวมรายชั่วโมง / รายวัน ----------
function mean(values) {
  const v = values.filter((x) => x != null && Number.isFinite(x));
  return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
}

const dates = [...new Set(cameraHours.map((r) => r.time.slice(0, 10)))].sort();
const dateIndex = new Map(dates.map((d, i) => [d, i]));

const hourly = HOURS.map((hour) => {
  const rows = cameraHours.filter((r) => Number(r.time.slice(11, 13)) === hour);
  return {
    hour,
    vehicles: round(mean(rows.map((r) => num(r.mean_n_vehicle)))),
    car: round(mean(rows.map((r) => num(r.mean_n_car)))),
    motorcycle: round(mean(rows.map((r) => num(r.mean_n_motorcycle)))),
    bus: round(mean(rows.map((r) => num(r.mean_n_bus)))),
    truck: round(mean(rows.map((r) => num(r.mean_n_truck)))),
    cameraHours: rows.length,
    cameras: new Set(rows.map((r) => r.camera_id)).size,
    images: rows.reduce((a, r) => a + Number(r.n_images), 0),
    counted: rows.reduce((a, r) => a + Number(r.n_counted), 0),
  };
});

const daily = dates.map((date, i) => {
  const rows = cameraHours.filter((r) => r.time.startsWith(date));
  return {
    date,
    index: i,
    vehicles: round(mean(rows.map((r) => num(r.mean_n_vehicle)))),
    cameras: new Set(rows.map((r) => r.camera_id)).size,
    images: rows.reduce((a, r) => a + Number(r.n_images), 0),
    counted: rows.reduce((a, r) => a + Number(r.n_counted), 0),
  };
});

const heatmap = [];
for (const hour of HOURS) {
  for (const date of dates) {
    const rows = cameraHours.filter(
      (r) => r.time.startsWith(date) && Number(r.time.slice(11, 13)) === hour,
    );
    heatmap.push([dateIndex.get(date), hour, round(mean(rows.map((r) => num(r.mean_n_vehicle))), 2)]);
  }
}

const coveredViews = [...hourCount.values()].reduce((a, b) => a + b, 0);
const totalCounted = cameras.reduce((a, c) => a + c.counted, 0);
const totalFrames = cameras.reduce((a, c) => a + c.images, 0);
const totalHours = cameras.reduce((a, c) => a + c.hours, 0);

const vehicleMix = (() => {
  const sums = {
    car: hourly.reduce((a, h) => a + (h.car ?? 0), 0),
    motorcycle: hourly.reduce((a, h) => a + (h.motorcycle ?? 0), 0),
    bus: hourly.reduce((a, h) => a + (h.bus ?? 0), 0),
    truck: hourly.reduce((a, h) => a + (h.truck ?? 0), 0),
  };
  const total = Object.values(sums).reduce((a, b) => a + b, 0);
  return Object.entries(sums).map(([key, value]) => ({
    key,
    value: round(value / 16, 2),
    share: round((value / total) * 100, 1),
  }));
})();

// 21:00 มีภาพเพียง 1 เฟรมต่อกล้อง จึงไม่ใช้ตัดสินชั่วโมงที่เงียบที่สุด
const fullHours = hourly.filter((h) => h.hour <= 20);
const peakHour = fullHours.reduce((a, b) => ((b.vehicles ?? 0) > (a.vehicles ?? 0) ? b : a));
const quietHour = fullHours.reduce((a, b) => ((b.vehicles ?? 0) < (a.vehicles ?? 0) ? b : a));
const busiestCamera = [...cameras].sort((a, b) => (b.meanVehicles ?? 0) - (a.meanVehicles ?? 0))[0];

// ---------- เวลาที่มีข้อมูลจริง (จาก coverage) ----------
const coverageStatus = {};
for (const r of coverage) {
  coverageStatus[r.status] = (coverageStatus[r.status] ?? 0) + 1;
}
const coverageOk = coverage.filter((r) => r.coverage_ok === "True").length;

// ---------- tidal ----------
const nameOf = (id) => cameras.find((c) => c.id === id)?.nameTh ?? `กล้อง ${id}`;
const tidalPairs = tidalSwing.map((s) => {
  const a = Number(s.camera_a);
  const b = Number(s.camera_b);
  const prof = tidalProfiles
    .filter((r) => Number(r.camera_a) === a && Number(r.camera_b) === b)
    .map((r) => ({
      hour: Number(r.hour_of_day),
      imbalance: round(num(r.mean_imbalance), 3),
      relA: round(num(r.mean_relative_a), 3),
      relB: round(num(r.mean_relative_b), 3),
      meanA: round(num(r.mean_a), 2),
      meanB: round(num(r.mean_b), 2),
      matched: Number(r.matched_hours),
    }))
    .sort((x, y) => x.hour - y.hour);
  return {
    a,
    b,
    nameA: nameOf(a),
    nameB: nameOf(b),
    site: s.site,
    directionA: s.direction_a,
    directionB: s.direction_b,
    highHour: Number(s.hour_of_day_high),
    highValue: round(num(s.mean_imbalance_high), 3),
    lowHour: Number(s.hour_of_day_low),
    lowValue: round(num(s.mean_imbalance_low), 3),
    swing: round(num(s.swing), 3),
    positiveDays: Number(s.positive_days_high),
    negativeDays: Number(s.negative_days_low),
    p: round(num(s.p_value), 4),
    profiles: prof,
  };
});

// ---------- rain ----------
const rainRows = cameras
  .filter((c) => c.rainEffect != null)
  .map((c) => ({
    id: c.id,
    name: c.nameTh,
    nameEn: c.nameEn,
    effect: c.rainEffect,
    pct: c.rainPct,
    wet: c.rainWet,
    dry: c.rainDry,
    pFam: c.rainPFam,
    significant: c.rainSignificant,
  }))
  .sort((a, b) => Math.abs(b.effect) - Math.abs(a.effect));
const rainMedian = (() => {
  const v = rainRows.map((r) => r.effect).sort((a, b) => a - b);
  return v.length ? (v[(v.length - 1) >> 1] + v[v.length >> 1]) / 2 : null;
})();

// ---------- lag ----------
const lag = lagPeaks.map((r) => ({
  upstream: Number(r.upstream),
  downstream: Number(r.downstream),
  nameUp: nameOf(Number(r.upstream)),
  nameDown: nameOf(Number(r.downstream)),
  direction: r.direction,
  lag: Number(r.lag_minutes),
  r: round(num(r.pearson_r), 3),
  r0: round(num(r.r_at_zero), 3),
  gain: round(num(r.gain_over_zero), 3),
  bins: Number(r.reference_bins),
  days: Number(r.sample_days),
  boundary: r.at_search_boundary === "True",
}));

// ---------- clusters ----------
const clusters = clusterProfiles.map((r) => {
  const id = Number(r.cluster);
  const members = cameras.filter((c) => c.cluster === id);
  const profile = HOURS.slice(0, 15).map((h) => ({
    hour: h,
    value: round(num(r[String(h)]), 3),
  }));
  return {
    id,
    labelTh: clusterNames[id]?.th ?? `กลุ่ม ${id}`,
    labelEn: clusterNames[id]?.en ?? `Cluster ${id}`,
    count: members.length,
    meanVehicles: round(mean(members.map((m) => m.meanVehicles))),
    rail: round(mean(members.map((m) => m.rail))),
    lanes: round(mean(members.map((m) => m.lanes))),
    profile,
    memberIds: members.map((m) => m.id),
  };
});

// ---------- ต่อกล้อง (รายชั่วโมงทั้งสัปดาห์) ----------
const hoursByCamera = {};
for (const r of cameraHours) {
  const id = String(Number(r.camera_id));
  const date = r.time.slice(0, 10);
  const hour = Number(r.time.slice(11, 13));
  (hoursByCamera[id] ??= []).push([
    dateIndex.get(date),
    hour,
    round(num(r.mean_n_car), 2),
    round(num(r.mean_n_motorcycle), 2),
    round(num(r.mean_n_bus), 2),
    round(num(r.mean_n_truck), 2),
    round(num(r.mean_n_vehicle), 2),
    Number(r.n_counted),
    Number(r.n_images),
  ]);
}
for (const id of Object.keys(hoursByCamera)) {
  hoursByCamera[id].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
}

const dashboard = {
  generatedAt: new Date().toISOString(),
  source: {
    commit: "d2eef13",
    dates: { from: dates[0], to: dates[dates.length - 1] },
    hours: [HOURS[0], HOURS[HOURS.length - 1]],
    note: "ข้อมูลเวลาไทย (ICT) · ผลนับจาก YOLO26s fine-tuned",
  },
  totals: {
    cameras: cameras.length,
    hours: totalHours,
    cameraHours: coveredViews,
    images: totalFrames,
    counted: totalCounted,
    usablePct: round((totalCounted / totalFrames) * 100, 1),
    coverageOk,
    coverageRows: coverage.length,
    peakHour: { hour: peakHour.hour, vehicles: peakHour.vehicles },
    quietHour: { hour: quietHour.hour, vehicles: quietHour.vehicles },
    busiestCamera: {
      id: busiestCamera.id,
      name: busiestCamera.nameTh,
      meanVehicles: busiestCamera.meanVehicles,
    },
    rainMedian: round(rainMedian),
  },
  cameras,
  hourly,
  daily,
  heatmap,
  vehicleMix,
  coverageStatus,
  tidalPairs,
  rain: { rows: rainRows, median: round(rainMedian) },
  lag,
  clusters,
};

writeFileSync(resolve(outDir, "dashboard.json"), JSON.stringify(dashboard));
writeFileSync(resolve(outDir, "hours.json"), JSON.stringify({ dates, hoursByCamera }));

console.log(
  `dashboard.json ${(JSON.stringify(dashboard).length / 1024).toFixed(0)} KB · hours.json ${(
    JSON.stringify({ dates, hoursByCamera }).length / 1024
  ).toFixed(0)} KB`,
);
console.log(
  `cameras=${cameras.length} cameraHours=${coveredViews} images=${totalFrames} counted=${totalCounted}`,
);
