// Browser-only; imported lazily by the cost page.
import { useEffect, useRef } from 'react';
import L from 'leaflet';
import { makeMap } from './mapBase';
import { R, num } from '@/lib/results';

export default function DistrictMap({ active, onHover, onPick }: { active: number | null; onHover: (n: number | null) => void; onPick: (n: number) => void }) {
  const el = useRef<HTMLDivElement>(null);
  const layers = useRef(new Map<number, L.Polygon>());
  const callbacks = useRef({ onHover, onPick });
  callbacks.current = { onHover, onPick };
  useEffect(() => {
    if (!el.current) return;
    const { map, dispose } = makeMap(el.current);
    const css = getComputedStyle(el.current), blue = css.getPropertyValue('--cst').trim(), bg = css.getPropertyValue('--background').trim();
    const low = Math.min(...R.districts.map(d => d.x_max)), high = Math.max(...R.districts.map(d => d.x_max));
    const bounds = L.latLngBounds([]);
    const renderer = L.svg();
    for (const d of R.districts) {
      const rings = d.outline.map(ring => ring.map(p => [p[0] ?? 0, p[1] ?? 0] as L.LatLngTuple));
      const polygon = L.polygon(rings, { renderer, color: bg, weight: 1.5, fillColor: `color-mix(in srgb, ${blue} ${(d.x_max - low) / (high - low || 1) * 100}%, ${bg})`, fillOpacity: 0.9 });
      polygon.bindTooltip(`District ${d.district} · Margin CHF ${num(d.x_max, 2)} · ${num(d.eup_day, 1)} pallets/day`);
      polygon.on('mouseover', () => callbacks.current.onHover(d.district));
      polygon.on('mouseout', () => callbacks.current.onHover(null));
      polygon.on('click', () => callbacks.current.onPick(d.district));
      polygon.addTo(map); layers.current.set(d.district, polygon); bounds.extend(polygon.getBounds());

    }
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [20, 20] });
    for (const d of R.districts) {
      const target = layers.current.get(d.district)?.getElement();
      if (target) {
        target.setAttribute('role', 'button');
        target.setAttribute('tabindex', '0');
        target.setAttribute('aria-label', `District ${d.district} select on map`);
        target.addEventListener('focus', () => callbacks.current.onHover(d.district));
        target.addEventListener('blur', () => callbacks.current.onHover(null));
        target.addEventListener('keydown', event => {
          if (!(event instanceof KeyboardEvent)) return;
          if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); callbacks.current.onPick(d.district); }
        });
      }
    }
    return () => { layers.current.clear(); dispose(); };
  }, []);
  useEffect(() => {
    if (!el.current) return;
    const css = getComputedStyle(el.current);
    for (const [n, layer] of layers.current) {
      layer.setStyle({ weight: n === active ? 3 : 1.5, color: css.getPropertyValue(n === active ? '--foreground' : '--background').trim() });
      if (n === active) layer.openTooltip(); else layer.closeTooltip();
    }
  }, [active]);
  return <div ref={el} className="h-full w-full" aria-label="Map of Zürich’s twelve districts" />;
}
