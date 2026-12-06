import { en } from "@/lib/english";
// Browser-only: load via React.lazy behind ClientOnly.
import { useEffect, useRef } from "react";
import L from "leaflet";
import type { Depot } from "@/lib/results";
import type { LatLon } from "@/lib/routing";
import { depotMarker, makeMap } from "./mapBase";

export type PlanStop = LatLon & { key: string; name: string };

export default function PlannerMap({ stops, depot, picked, line, onToggle }: {
  stops: PlanStop[]; depot: Depot; picked: string[]; line: [number, number][] | null; onToggle: (key: string) => void;
}) {
  const el = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layer = useRef<L.LayerGroup | null>(null);
  const toggle = useRef(onToggle);
  toggle.current = onToggle;

  useEffect(() => {
    if (!el.current) return;
    const { map, dispose } = makeMap(el.current);
    mapRef.current = map;
    layer.current = L.layerGroup().addTo(map);
    depotMarker(depot.lat, depot.lon, depot.name).addTo(map);
    map.fitBounds(L.latLngBounds([[depot.lat, depot.lon], ...stops.map(s => [s.lat, s.lon] as L.LatLngTuple)]), { padding: [28, 28] });
    return () => { mapRef.current = null; dispose(); };
  }, [stops, depot]);

  useEffect(() => {
    const g = layer.current;
    if (!g || !el.current) return;
    const css = getComputedStyle(el.current);
    const color = (token: string) => css.getPropertyValue(token).trim();
    g.clearLayers();
    if (line) L.polyline(line, { color: color("--cst"), weight: 3, opacity: 0.85 }).addTo(g);
    for (const s of stops) {
      const n = picked.indexOf(s.key);
      const m = n < 0
        ? L.circleMarker([s.lat, s.lon], { radius: 5, color: color("--background"), weight: 1.5, fillColor: color("--muted-foreground"), fillOpacity: 1 })
        : L.marker([s.lat, s.lon], { icon: L.divIcon({ className: "", iconSize: [20, 20], iconAnchor: [10, 10],
            html: `<div style="width:20px;height:20px;border-radius:50%;background:var(--cst);color:var(--foreground);font:600 11px Inter,sans-serif;display:flex;align-items:center;justify-content:center;border:2px solid var(--background)">${n + 1}</div>` }) });
      m.bindTooltip(en(s.name)).on("click", () => toggle.current(s.key)).addTo(g);
    }
  }, [stops, picked, line]);

  return <div ref={el} className="h-full w-full" />;
}
