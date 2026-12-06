import type { Metadata } from "next";
import { notFound } from "next/navigation";
import dashboard from "@/data/dashboard.json";
import hoursJson from "@/data/hours.json";
import type { Camera, CameraSeries, DashboardData } from "@/lib/types";
import { CameraDetail } from "./CameraDetail";

const data = dashboard as DashboardData;
const hours = hoursJson as unknown as { dates: string[]; hoursByCamera: Record<string, CameraSeries[]> };

export const instant = false;

export function generateStaticParams() {
  return data.cameras.map((c) => ({ id: String(c.id) }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ id: string }>;
}): Promise<Metadata> {
  const { id } = await params;
  const camera = data.cameras.find((c) => String(c.id) === id);
  return {
    title: camera ? `${camera.nameTh} · #${camera.id}` : "Camera",
  };
}

export default async function CameraPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const camera = data.cameras.find((c) => String(c.id) === id) as Camera | undefined;
  if (!camera) notFound();

  return (
    <CameraDetail
      camera={camera}
      series={hours.hoursByCamera[String(camera.id)] ?? []}
      dates={hours.dates}
      cluster={data.clusters.find((c) => c.id === camera.cluster) ?? null}
      external={data.external}
    />
  );
}
