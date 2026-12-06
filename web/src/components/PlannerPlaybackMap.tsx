// Browser-only: load via React.lazy behind ClientOnly.
import { useEffect, useRef, type MutableRefObject } from 'react';
import L from 'leaflet';
import { sampleTour, type PreparedTour } from '@/lib/tourSimulation';
import { makeMap } from './mapBase';

export default function PlannerPlaybackMap({ route, time }: { route: PreparedTour; time: MutableRefObject<number> }) {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!el.current) return;
    const { map, dispose } = makeMap(el.current);
    const css = getComputedStyle(el.current), color = css.getPropertyValue('--cst').trim(), border = css.getPropertyValue('--card').trim();
    L.polyline(route.path, { color, weight: 3 }).addTo(map);
    map.fitBounds(L.latLngBounds(route.path), { padding: [28, 28] });
    const vehicle = L.circleMarker(route.path[0] ?? [0, 0], { radius: 6, color: border, weight: 2, fillColor: color, fillOpacity: 1 }).addTo(map);
    const dots = route.anchors.filter((_, i) => i > 0 && i % 2 === 1 && i < route.anchors.length - 1).map(a => {
      const state = sampleTour(route, a.t);
      return L.circleMarker(state.position, { radius: 4, color, fillColor: color, fillOpacity: 0, weight: 1 }).addTo(map);
    });
    let raf = 0;
    const tick = () => {
      const state = sampleTour(route, time.current);
      vehicle.setLatLng(state.position);
      dots.forEach((dot, i) => dot.setStyle({ fillOpacity: i < state.delivered ? 1 : 0 }));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); dispose(); };
  }, [route, time]);
  return <div className="h-full w-full" ref={el} />;
}
