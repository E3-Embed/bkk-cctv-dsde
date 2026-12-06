export type Lang = "th" | "en";

export interface Camera {
  id: number;
  nameTh: string;
  nameEn: string;
  detailTh: string;
  directionEn: string | null;
  lat: number | null;
  lon: number | null;
  cluster: number | null;
  meanVehicles: number | null;
  hours: number;
  images: number;
  counted: number;
  usablePct: number | null;
  rainEffect: number | null;
  rainPct: number | null;
  rainWet: number | null;
  rainDry: number | null;
  rainPFam: number | null;
  rainSupported: boolean;
  rainSignificant: boolean;
  rail: number | null;
  busStops: number | null;
  schools: number | null;
  hospitals: number | null;
  lanes: number | null;
  traffyAll: number | null;
  traffyTraffic: number | null;
  pmRho: number | null;
  pmHours: number;
}

export interface HourPoint {
  hour: number;
  vehicles: number | null;
  car: number | null;
  motorcycle: number | null;
  bus: number | null;
  truck: number | null;
  cameraHours: number;
  cameras: number;
  images: number;
  counted: number;
}

export interface Cluster {
  id: number;
  labelTh: string;
  labelEn: string;
  count: number;
  meanVehicles: number;
  rail: number;
  lanes: number;
  profile: { hour: number; value: number }[];
  memberIds: number[];
}

export interface TidalPair {
  a: number;
  b: number;
  nameA: string;
  nameB: string;
  site: string;
  directionA: string;
  directionB: string;
  highHour: number;
  highValue: number;
  lowHour: number;
  lowValue: number;
  swing: number;
  positiveDays: number;
  negativeDays: number;
  p: number;
  profiles: {
    hour: number;
    imbalance: number;
    relA: number;
    relB: number;
    meanA: number;
    meanB: number;
    matched: number;
  }[];
}

export interface RainRow {
  id: number;
  name: string;
  nameEn: string;
  effect: number;
  pct: number;
  wet: number;
  dry: number;
  pFam: number;
  significant: boolean;
}

export interface LagRow {
  upstream: number;
  downstream: number;
  nameUp: string;
  nameDown: string;
  direction: string;
  lag: number;
  r: number;
  r0: number;
  gain: number;
  bins: number;
  days: number;
  boundary: boolean;
}

export interface DashboardData {
  generatedAt: string;
  source: {
    commit: string;
    dates: { from: string; to: string };
    hours: number[];
    note: string;
  };
  totals: {
    cameras: number;
    hours: number;
    cameraHours: number;
    images: number;
    counted: number;
    usablePct: number;
    coverageOk: number;
    coverageRows: number;
    peakHour: { hour: number; vehicles: number };
    quietHour: { hour: number; vehicles: number };
    busiestCamera: { id: number; name: string; meanVehicles: number };
    rainMedian: number;
  };
  cameras: Camera[];
  hourly: HourPoint[];
  daily: {
    date: string;
    index: number;
    vehicles: number;
    cameras: number;
    images: number;
    counted: number;
  }[];
  heatmap: number[][];
  dayHour: {
    d: number;
    h: number;
    n: number;
    v: number;
    car: number;
    motorcycle: number;
    bus: number;
    truck: number;
    images: number;
  }[];
  vehicleMix: { key: string; value: number; share: number }[];
  coverageStatus: Record<string, number>;
  tidalPairs: TidalPair[];
  rain: { rows: RainRow[]; median: number };
  lag: LagRow[];
  clusters: Cluster[];
  external: ExternalData;
}

export interface ExternalHourPoint {
  hour: number;
  vehicles: number | null;
  pm25: number | null;
  precipitation: number | null;
  cameras: number;
}

export interface ExternalData {
  hourly: ExternalHourPoint[];
  rho: {
    median: number;
    positive: number;
    cameras: number;
    minHours: number;
    min: number;
    max: number;
    bins: { from: number; to: number; count: number }[];
  };
  traffy: {
    medianAll: number;
    medianTraffic: number;
    totalAll: number;
    totalTraffic: number;
  };
  pm25Range: number[];
}

export type CameraSeries = [
  day: number,
  hour: number,
  car: number | null,
  motorcycle: number | null,
  bus: number | null,
  truck: number | null,
  vehicles: number | null,
  counted: number,
  images: number,
  pm25: number | null,
  precipitation: number | null,
];
