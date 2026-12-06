"use client";

import NumberFlow from "@number-flow/react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useReducedMotion } from "motion/react";

export function AnimatedNumber({
  value,
  digits = 0,
  className = "",
  prefix,
  suffix,
}: {
  value: number;
  digits?: number;
  className?: string;
  prefix?: string;
  suffix?: string;
}) {
  const reduce = useReducedMotion();
  const [display, setDisplay] = useState(value);
  const started = useRef(false);

  useLayoutEffect(() => {
    if (reduce) return;
    if (!started.current) {
      started.current = true;
      setDisplay(0);
    }
  }, [reduce, value]);

  useEffect(() => {
    if (display === value) return;
    const id = window.setTimeout(() => setDisplay(value), reduce ? 0 : 60);
    return () => window.clearTimeout(id);
  }, [display, reduce, value]);

  return (
    <NumberFlow
      value={display}
      locales="en-US"
      animated={!reduce}
      format={
        digits > 0
          ? { minimumFractionDigits: digits, maximumFractionDigits: digits }
          : { maximumFractionDigits: 0 }
      }
      prefix={prefix}
      suffix={suffix}
      className={className}
      style={{
        font: "inherit",
        letterSpacing: "inherit",
        lineHeight: "inherit",
        display: "inline-flex",
        verticalAlign: "baseline",
        fontVariantNumeric: "tabular-nums",
      }}
    />
  );
}
