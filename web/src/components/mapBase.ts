import { en } from "@/lib/english";
// Browser-only helpers shared by the route maps.
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "maplibre-gl/dist/maplibre-gl.css";
import { setWorkerUrl } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { maplibreGL } from "@maplibre/maplibre-gl-leaflet";

setWorkerUrl(workerUrl);

export function makeMap(el: HTMLElement) {
  const map = L.map(el, { zoomControl: false, zoomSnap: 0.1, preferCanvas: true });
  maplibreGL({ style: "https://tiles.openfreemap.org/styles/positron" }).addTo(map);
  const ro = new ResizeObserver(() => map.invalidateSize());
  ro.observe(el);
  return { map, dispose: () => { ro.disconnect(); map.remove(); } };
}

export function depotMarker(lat: number, lon: number, name: string) {
  return L.marker([lat, lon], {
    icon: L.divIcon({ className: "", html: '<div style="width:12px;height:12px;background:var(--foreground);border:2px solid var(--background)"></div>', iconSize: [12, 12], iconAnchor: [6, 6] }),
    zIndexOffset: 1000,
  }).bindTooltip(en(name), { permanent: true, direction: "right", offset: [8, 0], className: "map-label" });
}
