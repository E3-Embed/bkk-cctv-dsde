import Link from "next/link";

export default function NotFound() {
  return (
    <div className="flex min-h-[60vh] flex-col items-start justify-center">
      <span className="num text-[11px] text-amber">404</span>
      <h1 className="mt-3 text-[clamp(26px,4vw,44px)] font-medium leading-[1.15] tracking-[-0.015em]">
        ไม่พบหน้านี้
      </h1>
      <p className="mt-1 text-[13px] text-muted">Page not found</p>
      <p className="mt-3 max-w-[52ch] whitespace-pre-line text-pretty text-[13px] leading-relaxed text-muted">
        หน้านี้อาจถูกย้ายหรือไม่มีอยู่ในชุดข้อมูล 99 กล้อง{"\n"}
        This page may have moved, or it is not part of the 99-camera dataset.
      </p>
      <Link
        href="/"
        className="mt-6 inline-flex min-h-[44px] items-center rounded-[8px] border border-line px-4 text-[12.5px] text-ink transition-colors hover:border-line-strong hover:text-blue"
      >
        กลับไปภาพรวม · Back to overview
      </Link>
    </div>
  );
}
