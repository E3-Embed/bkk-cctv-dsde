"use client";

import Link from "next/link";

export default function ErrorBoundary({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex min-h-[60vh] flex-col items-start justify-center">
      <span className="num text-[11px] text-brick">ERROR</span>
      <h1 className="mt-3 text-[clamp(24px,3.6vw,38px)] font-medium leading-[1.15] tracking-[-0.015em]">
        หน้านี้โหลดไม่สำเร็จ
      </h1>
      <p className="mt-3 max-w-[54ch] whitespace-pre-line text-pretty text-[13px] leading-relaxed text-muted">
        ลองโหลดใหม่อีกครั้ง หากยังไม่หาย ให้กลับไปหน้าภาพรวม{"\n"}
        This view failed to render. Retry, or return to the overview.
      </p>
      {error.digest ? (
        <p className="num mt-2 text-[11px] text-faint">digest {error.digest}</p>
      ) : null}
      <div className="mt-6 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={reset}
          className="inline-flex min-h-[44px] cursor-pointer items-center rounded-[8px] bg-ink px-4 text-[12.5px] text-canvas transition-opacity hover:opacity-90 active:translate-y-[1px]"
        >
          ลองอีกครั้ง · Retry
        </button>
        <Link
          href="/"
          className="inline-flex min-h-[44px] items-center rounded-[8px] border border-line px-4 text-[12.5px] text-ink transition-colors hover:border-line-strong hover:text-blue"
        >
          กลับไปภาพรวม · Back to overview
        </Link>
      </div>
    </div>
  );
}
