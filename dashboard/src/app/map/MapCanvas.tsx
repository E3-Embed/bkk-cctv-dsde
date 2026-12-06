"use client";

import { useEffect } from "react";
import {
  CircleMarker,
  MapContainer,
  Popup,
  Tooltip,
  ZoomControl,
  useMap,
} from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import Link from "next/link";
import type { Camera, Cluster } from "@/lib/types";
import { CLUSTER_COLORS, C } from "@/lib/theme";
import { useI18n } from "@/lib/i18n";
import { useTheme } from "@/lib/theme-mode";
import { cameraName, fmt } from "@/lib/format";

const TILE_STYLES = {
  daylight: {
    base: "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    reference:
      "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
  },
  obsidian: {
    base: "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    reference:
      "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
  },
} as const;

/**
 * Esri tile layers managed imperatively: remounting react-leaflet <TileLayer>
 * on theme change crashes Leaflet ("Map container is being reused"), so the
 * layers are added/removed through the map instance instead.
 */
function ThemeTiles({ theme }: { theme: "daylight" | "obsidian" }) {
  const map = useMap();
  useEffect(() => {
    const style = TILE_STYLES[theme];
    const base = L.tileLayer(style.base, {
      attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
    });
    const reference = L.tileLayer(style.reference, { attribution: "" });
    base.addTo(map);
    reference.addTo(map);
    return () => {
      map.removeLayer(base);
      map.removeLayer(reference);
    };
  }, [map, theme]);
  return null;
}

function FlyTo({ camera }: { camera: Camera | null }) {
  const map = useMap();
  useEffect(() => {
    if (camera?.lat != null && camera?.lon != null) {
      map.flyTo([camera.lat, camera.lon], Math.max(map.getZoom(), 13), {
        duration: 0.8,
      });
    }
  }, [camera, map]);
  return null;
}

export default function MapCanvas({
  cameras,
  selected,
  onSelect,
  clusters,
}: {
  cameras: Camera[];
  selected: Camera | null;
  onSelect: (c: Camera) => void;
  clusters: Cluster[];
}) {
  const { t, lang } = useI18n();
  const { theme } = useTheme();
  const byId = new Map(clusters.map((c) => [c.id, c]));
  const max = Math.max(...cameras.map((c) => c.meanVehicles ?? 0), 1);
  const markerStroke = theme === "obsidian" ? "#14161b" : "#ffffff";

  return (
    <MapContainer
      center={[13.745, 100.525]}
      zoom={12}
      minZoom={10}
      maxZoom={17}
      scrollWheelZoom
      zoomControl={false}
      className="h-full w-full"
    >
      <ThemeTiles theme={theme} />
      <ZoomControl position="bottomright" />
      <FlyTo camera={selected} />
      {cameras.map((c) => {
        if (c.lat == null || c.lon == null) return null;
        const isSelected = selected?.id === c.id;
        const radius = 4 + Math.sqrt((c.meanVehicles ?? 0) / max) * 10;
        const color = c.cluster ? CLUSTER_COLORS[c.cluster] : C.lineStrong;
        return (
          <CircleMarker
            key={c.id}
            center={[c.lat, c.lon]}
            radius={isSelected ? radius + 3 : radius}
            pathOptions={{
              color: isSelected ? C.ink : markerStroke,
              weight: isSelected ? 2 : 1.5,
              fillColor: color,
              fillOpacity: isSelected ? 0.95 : 0.8,
            }}
            eventHandlers={{ click: () => onSelect(c) }}
          >
            <Tooltip direction="top" offset={[0, -4]} opacity={1} className="cam-tip">
              <span className="num text-[11px]">
                {cameraName(c, lang)} · {fmt(c.meanVehicles, 1)} {t("common.vehiclesPerImage")}
              </span>
            </Tooltip>
            <Popup>
              <div className="min-w-[190px]">
                <div className="text-[12.5px] font-medium">{cameraName(c, lang)}</div>
                <div className="num mt-0.5 text-[11px] text-faint">#{c.id}</div>
                <div className="mt-2 flex items-center justify-between gap-3 text-[11px]">
                  <span className="text-muted">{t("common.vehiclesPerImage")}</span>
                  <span className="num">{fmt(c.meanVehicles, 1)}</span>
                </div>
                <div className="mt-1 flex items-center justify-between gap-3 text-[11px]">
                  <span className="text-muted">{t("common.cluster")}</span>
                  <span>{c.cluster ? (lang === "th" ? byId.get(c.cluster)?.labelTh : byId.get(c.cluster)?.labelEn) : "—"}</span>
                </div>
                <Link href={`/camera/${c.id}`} className="mt-2 inline-block text-[11px]">
                  {t("map.open")}
                </Link>
              </div>
            </Popup>
          </CircleMarker>
        );
      })}
      {selected?.lat != null && selected?.lon != null ? (
        <CircleMarker
          key={`pulse-${selected.id}`}
          center={[selected.lat, selected.lon]}
          radius={
            4 +
            Math.sqrt((selected.meanVehicles ?? 0) / max) * 10 +
            10
          }
          pathOptions={{
            color: C.amber,
            weight: 1.5,
            fill: false,
            className: "map-pulse",
          }}
          interactive={false}
        />
      ) : null}
    </MapContainer>
  );
}
