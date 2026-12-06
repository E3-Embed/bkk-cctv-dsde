export const C = {
  amber: "var(--color-amber)",
  amberDeep: "var(--color-amber-deep)",
  canvas: "var(--color-canvas)",
  teal: "var(--color-steel2)",
  sage: "var(--color-sage)",
  honey: "var(--color-honey)",
  brick: "var(--color-brick)",
  sky: "var(--color-steel1)",
  blue: "var(--color-blue)",
  ink: "var(--color-ink)",
  muted: "var(--color-muted)",
  faint: "var(--color-faint)",
  line: "var(--color-line)",
  lineStrong: "var(--color-line-strong)",
  panel: "var(--color-panel)",
  weekend: "var(--color-weekend)",
  steel1: "var(--color-steel1)",
  steel2: "var(--color-steel2)",
  steel3: "var(--color-steel3)",
};

/**
 * Chart language: monochrome steel series + a single champagne accent.
 * The accent marks the dominant or significant series; everything else is steel.
 */
export const CLUSTER_COLORS: Record<number, string> = {
  1: "var(--color-cluster-1)",
  2: "var(--color-cluster-2)",
  3: "var(--color-cluster-3)",
};

export const VEHICLE_COLORS = {
  car: C.amber,
  motorcycle: C.steel1,
  bus: C.steel2,
  truck: C.steel3,
} as const;

export const VEHICLE_KEYS = ["car", "motorcycle", "bus", "truck"] as const;
