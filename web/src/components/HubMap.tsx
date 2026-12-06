import { en } from "@/lib/english";
// Browser-only: load via React.lazy behind ClientOnly.
import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "maplibre-gl/dist/maplibre-gl.css";
import { setWorkerUrl } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { maplibreGL } from "@maplibre/maplibre-gl-leaflet";
import type { Scope } from "@/lib/results";

setWorkerUrl(workerUrl);

export default function HubMap({ s, selected, onSelect }: { s: Scope; selected: string; onSelect: (name: string) => void }) {
  const markers = useRef(new Map<string, L.CircleMarker>());
  const callback = useRef(onSelect);
  callback.current = onSelect;
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!el.current) return;
    const css = getComputedStyle(el.current);
    const v = (n: string) => css.getPropertyValue(n).trim();
    const map = L.map(el.current, { zoomControl: false, zoomSnap: 0.1 });
    maplibreGL({ style: "https://tiles.openfreemap.org/styles/positron" }).addTo(map);
    const pts: L.LatLngTuple[] = [];
    for (const c of s.customers) {
      L.circleMarker([c.lat, c.lon], { radius: 2.5, stroke: false, fillColor: v("--muted-foreground"), fillOpacity: 0.6 }).addTo(map);
      pts.push([c.lat, c.lon]);
    }
    for (const h of s.hubs) {
      const marker = L.circleMarker([h.lat, h.lon], { radius: 6, color: v("--background"), weight: 2, fillColor: h.inner_city ? v("--cst") : v("--truck"), fillOpacity: 1 })
        .bindTooltip(`${en(h.name)} · CHF ${h.cst.toFixed(2)}`).addTo(map);
      marker.on("click", () => callback.current(h.name));

      markers.current.set(h.name, marker);
      pts.push([h.lat, h.lon]);
    }

    map.fitBounds(L.latLngBounds(pts), { padding: [24, 24] });
    for (const h of s.hubs) {
      const target = markers.current.get(h.name)?.getElement();
      if (target) {
        target.setAttribute('role', 'button');
        target.setAttribute('tabindex', '0');
        target.setAttribute('aria-label', `Select hub ${en(h.name)}`);
        target.addEventListener('keydown', event => {
          if (!(event instanceof KeyboardEvent)) return;
          if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); callback.current(h.name); }
        });
      }
    }
    const ro = new ResizeObserver(() => map.invalidateSize());
    ro.observe(el.current);
    return () => { markers.current.clear(); ro.disconnect(); map.remove(); };
  }, [s]);
  useEffect(() => {
    if (!el.current) return;
    const css = getComputedStyle(el.current), v = (n: string) => css.getPropertyValue(n).trim();
    for (const h of s.hubs) {
      const marker = markers.current.get(h.name);
      if (!marker) continue;
      marker.setRadius(h.name === selected ? 10 : 6);
      marker.setStyle({ fillColor: h.name === selected ? v('--foreground') : h.inner_city ? v('--cst') : v('--truck') });
      marker.getElement()?.setAttribute('aria-pressed', String(h.name === selected));
      if (h.name === selected) { marker.bringToFront(); marker.openTooltip(); } else marker.closeTooltip();
    }
  }, [s, selected]);
  return <div ref={el} className="h-full w-full" />;
}
