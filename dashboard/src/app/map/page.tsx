import { Suspense } from "react";
import type { Metadata } from "next";
import { MapShell } from "./MapShell";

export const metadata: Metadata = {
  title: "แผนที่กล้อง",
};

export default function MapPage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-[60vh] items-center justify-center text-[12px] text-faint">
          …
        </div>
      }
    >
      <MapShell />
    </Suspense>
  );
}
