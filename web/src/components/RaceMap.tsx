import { en } from "@/lib/english";
// Browser-only: load via React.lazy behind ClientOnly.
import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "maplibre-gl/dist/maplibre-gl.css";
import { setWorkerUrl } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { maplibreGL } from "@maplibre/maplibre-gl-leaflet";
import type { RaceCase, Snapshot } from "@/lib/sim";

setWorkerUrl(workerUrl);
const escapeHtml = (text: string) => text.replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] ?? c);
const icon = (cls: string, label = "") => L.divIcon({ className: "", iconSize: [0, 0], html: `<div class="race-marker ${cls}"><span class="race-dot"></span>${label ? `<span class="race-label">${escapeHtml(label)}</span>` : ""}</div>` });
const storeIcon = (truck: boolean, cst: boolean) => L.divIcon({ className: "", iconSize: [0, 0], html: `<div class="race-store"><span class="${truck ? "is-truck" : ""}"></span><span class="${cst ? "is-cst" : ""}"></span></div>` });

export default function RaceMap({ snap, race }: { snap: Snapshot; race: RaceCase }) {
  const el = useRef<HTMLDivElement>(null);
  const state = useRef<{
    map: L.Map; truck: L.Marker; capsule: L.Marker; hub: L.Marker; vans: L.Marker[]; stores: L.Marker[];
    truckTrail: L.Polyline; vanTrails: L.Polyline[]; storeKeys: string[]; zoomed: boolean;
    truckLabel: string | null; hubActive: boolean; overview: L.LatLngBounds; cityBounds: L.LatLngBounds;
    finishZoom: (() => void) | null;
  } | null>(null);

  useEffect(() => {
    if (!el.current) return;
    const colors = getComputedStyle(el.current);
    const truckColor = colors.getPropertyValue("--truck").trim();
    const cstColor = colors.getPropertyValue("--cst").trim();
    const map = L.map(el.current, { zoomControl: false, attributionControl: true, zoomSnap: 0.1 });
    const overview = L.latLngBounds([race.ch, race.hub]);
    const cityBounds = L.latLngBounds([race.hub, ...race.stores]);
    map.fitBounds(overview, { padding: [28, 28] });
    maplibreGL({ style: "https://tiles.openfreemap.org/styles/positron" }).addTo(map);
    L.polyline([race.ch, race.hub], { color: cstColor, weight: 2, opacity: 0.6, dashArray: "4 6" }).addTo(map);
    const mid: L.LatLngTuple = [(race.ch[0] + race.hub[0]) / 2 - 0.02, (race.ch[1] + race.hub[1]) / 2];
    L.marker(mid, { icon: L.divIcon({ className: "", iconSize: [0, 0], html: '<span class="race-label race-label-static">underground · traffic-free</span>' }), interactive: false }).addTo(map);
    L.marker(race.ch, { icon: icon("is-place", "Härkingen"), interactive: false }).addTo(map);
    const hub = L.marker(race.hub, { icon: icon("is-hub", "Distribution hub"), interactive: false, zIndexOffset: 500 }).addTo(map);
    const stores = race.stores.map(p => L.marker(p, { icon: storeIcon(false, false), interactive: false }).addTo(map));
    const truck = L.marker(race.ch, { icon: icon("is-truck label-below", `Night driving ban until ${race.data.truck.dep}`), interactive: false, zIndexOffset: 1000 }).addTo(map);
    const capsule = L.marker(race.ch, { icon: icon("is-capsule label-above", "Funicular"), interactive: false, zIndexOffset: 1000 }).addTo(map);
    const vans = race.vans.map(() => L.marker(race.hub, { icon: icon("is-van"), interactive: false, zIndexOffset: 900 }));
    const truckTrail = L.polyline([], { color: truckColor, weight: 2, opacity: 0.6 }).addTo(map);
    const vanTrails = race.vans.map(() => L.polyline([], { color: cstColor, weight: 1.5, opacity: 0.45 }).addTo(map));
    state.current = { map, truck, capsule, hub, vans, stores, truckTrail, vanTrails, storeKeys: stores.map(() => ""), zoomed: false, truckLabel: null, hubActive: false, overview, cityBounds, finishZoom: null };
    const resize = new ResizeObserver(() => map.invalidateSize());
    resize.observe(el.current);
    return () => { resize.disconnect(); map.remove(); state.current = null; };
  }, [race]);

  useEffect(() => {
    const s = state.current;
    if (!s) return;
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (snap.t >= race.times.hubArrival && !s.zoomed) {
      s.zoomed = true;
      const finish = () => {
        s.finishZoom = null;
        if (s.zoomed) s.map.fitBounds(s.cityBounds, { paddingTopLeft: [28, 88], paddingBottomRight: [28, 56], maxZoom: 15, animate: !reducedMotion });
      };
      if (reducedMotion) { s.map.setView(race.hub, 15); finish(); }
      else { s.finishZoom = finish; s.map.once("moveend", finish); s.map.flyTo(race.hub, 15, { duration: 1.5 }); }
    }
    if (snap.t < race.times.hubArrival && s.zoomed) {
      s.zoomed = false;
      if (s.finishZoom) { s.map.off("moveend", s.finishZoom); s.finishZoom = null; }
      s.map.stop();
      s.map.fitBounds(s.overview, { padding: [28, 28], animate: false });
    }
    s.truck.setLatLng(snap.truck.pos);
    s.truckTrail.setLatLngs(snap.truck.trail);
    if (snap.truck.label !== s.truckLabel) {
      s.truckLabel = snap.truck.label;
      s.truck.setIcon(icon(`is-truck${snap.t < race.times.depart ? " label-below is-pulse" : ""}`, en(snap.truck.label)));
    }
    if (snap.cst.capsule) { s.capsule.setLatLng(snap.cst.capsule); if (!s.map.hasLayer(s.capsule)) s.capsule.addTo(s.map); }
    else s.capsule.remove();
    if (snap.cst.hubActive !== s.hubActive) {
      s.hubActive = snap.cst.hubActive;
      s.hub.setIcon(icon(`is-hub${snap.cst.hubActive ? " is-pulse" : ""}`, snap.cst.hubActive ? "Transfer" : "Distribution hub"));
    }
    s.vans.forEach((v, i) => {
      const pos = snap.cst.vans?.[i];
      if (pos) { v.setLatLng(pos); if (!s.map.hasLayer(v)) v.addTo(s.map); } else v.remove();
      s.vanTrails[i]?.setLatLngs(snap.cst.trails[i] ?? []);
    });
    s.stores.forEach((marker, i) => {
      const key = `${snap.truck.delivered[i]}${snap.cst.delivered[i]}`;
      if (key !== s.storeKeys[i]) { s.storeKeys[i] = key; marker.setIcon(storeIcon(Boolean(snap.truck.delivered[i]), Boolean(snap.cst.delivered[i]))); }
    });
  }, [snap, race]);

  return <div ref={el} className="h-full w-full bg-muted" />;
}
