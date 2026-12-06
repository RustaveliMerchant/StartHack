import { en } from "@/lib/english";
// Browser-only: load via React.lazy behind ClientOnly.
import { useEffect, useRef } from 'react';
import type { MutableRefObject } from 'react';
import L from 'leaflet';
import type { Depot, Tour } from '@/lib/results';
import { prepareTour, sampleTour } from '@/lib/tourSimulation';
import { depotMarker, makeMap } from './mapBase';

export default function ToursMap({ tours, depot, colors, road, active, onHover, time, cityWide, onFrame }: {
  tours: Tour[]; depot: Depot; colors: string[]; road: boolean; active: number | null; onHover: (i: number | null) => void;
  time: MutableRefObject<number>; cityWide: boolean; onFrame: (t: number, delivered: number, vehicles: number, km: number, statuses: string[]) => void;
}) {
  const el = useRef<HTMLDivElement>(null);
  const hover = useRef(onHover), frame = useRef(onFrame), selected = useRef(active);
  hover.current = onHover; frame.current = onFrame; selected.current = active;
  useEffect(() => {
    if (!el.current) return;
    const { map, dispose } = makeMap(el.current);
    const css = getComputedStyle(el.current), border = css.getPropertyValue('--card').trim();
    const renderer = L.canvas({ padding: 0.3 });
    const pts: L.LatLngTuple[] = [];
    const prepared = tours.map(t => prepareTour(t, depot));
    const layers = tours.map((tour, i) => {
      const token = colors[i % colors.length];
      const color = (token ? css.getPropertyValue(token).trim() : "") || css.getPropertyValue(road ? '--truck' : '--cst').trim();
      const line = L.polyline(tour.path, { renderer, color, weight: cityWide ? 2 : 3, opacity: 0.5 }).addTo(map);
      line.on('mouseover', () => hover.current(i)).on('mouseout', () => hover.current(null));
      const dots = tour.stops.map(s => {
        pts.push([s.lat, s.lon]);
        return L.circleMarker([s.lat, s.lon], { renderer, radius: cityWide ? 2 : 4, color, weight: 1, fillColor: color, fillOpacity: 0 }).bindTooltip(en(s.name)).addTo(map);
      });
      const vehicle = road
        ? L.rectangle([[depot.lat - 0.000025, depot.lon - 0.00004], [depot.lat + 0.000025, depot.lon + 0.00004]], { renderer, color: border, weight: 1.5, fillColor: color, fillOpacity: 1 })
        : L.circleMarker([depot.lat, depot.lon], { renderer, radius: cityWide ? 4 : 5, color: border, weight: 1.5, fillColor: color, fillOpacity: 1 });
      vehicle.bindTooltip(`Tour ${tour.tour} · ${en(tour.group)}`);
      return { line, dots, vehicle, shown: false, delivered: -1, opacity: -1 };
    });
    if (!road) { depotMarker(depot.lat, depot.lon, depot.name).addTo(map); pts.push([depot.lat, depot.lon]); }
    if (pts.length) map.fitBounds(L.latLngBounds(pts), { padding: [28, 28] });
    let raf = 0, lastStats = -Infinity;
    const tick = (now: number) => {
      let delivered = 0, vehicles = 0, km = 0;
      const statuses: string[] = [];
      prepared.forEach((p, i) => {
        const layer = layers[i]; if (!layer) return;
        const state = sampleTour(p, time.current);
        delivered += state.delivered; km += state.km; statuses.push(state.status);
        const moving = state.status === 'unterwegs'; if (moving) vehicles++;
        if (moving && !layer.shown) { layer.vehicle.addTo(map); layer.shown = true; }
        if (!moving && layer.shown) { map.removeLayer(layer.vehicle); layer.shown = false; }
        if (moving) {
          const [lat, lon] = state.position;
          if (layer.vehicle instanceof L.CircleMarker) layer.vehicle.setLatLng(state.position);
          else layer.vehicle.setBounds([[lat - 0.000025, lon - 0.00004], [lat + 0.000025, lon + 0.00004]]);
        }
        const opacity = selected.current === null || selected.current === i ? 1 : 0.2;
        if (opacity !== layer.opacity || layer.delivered !== state.delivered) {
          layer.line.setStyle({ opacity: opacity * 0.55, weight: selected.current === i ? 4 : cityWide ? 2 : 3 });
          layer.vehicle.setStyle({ opacity, fillOpacity: opacity });
          layer.dots.forEach((dot, j) => dot.setStyle({ opacity, fillOpacity: j < state.delivered ? opacity : 0 }));
          layer.opacity = opacity; layer.delivered = state.delivered;
          if (selected.current === i) { layer.line.bringToFront(); layer.vehicle.bringToFront(); }
        }
      });
      if (now - lastStats > 100) { frame.current(time.current, delivered, vehicles, km, statuses); lastStats = now; }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); dispose(); };
  }, [tours, depot, colors, road, time, cityWide]);
  return <div ref={el} className="h-full w-full" />;
}
