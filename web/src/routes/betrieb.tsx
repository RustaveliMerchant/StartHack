import { en } from "@/lib/english";
import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Segments } from "@/components/site/interactive";
import { activeAt } from "@/lib/analysis";
import { clockText } from "@/lib/tourSimulation";
import { WINDOW_LABEL, num, scope, toMin } from "@/lib/results";
import { Page, Section } from "@/components/site/ui";

export const Route = createFileRoute("/betrieb")({
  head: () => ({ meta: [{ title: "Operations & benefit · CST Zürich" }, { name: "description", content: "A typical day with CST and the benefits for the city." }, { property: "og:title", content: "Operations & benefit · CST Zürich" }, { property: "og:description", content: "A typical day with CST and the benefits for the city." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" }] }),
  component: Betrieb,
});

const T0 = 2 * 60, T1 = 17 * 60;
const pos = (t: string) => ((toMin(t) - T0) / (T1 - T0)) * 100;
const HOURS = Array.from({ length: 16 }, (_, i) => i + 2);

type Row = { name: string; sub: string; start: string; end: string; tone: "cst" | "truck"; tours: number };

function Betrieb() {
  const { gebiet = "kreis4" } = Route.useSearch();
  const s = scope(gebiet);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState<number | null>(null);
  const [period, setPeriod] = useState(0);
  const frame = useRef(0);
  useEffect(() => { setPlaying(false); setTime(null); }, [gebiet]);
  useEffect(() => {
    if (!playing) return;
    const began = performance.now();
    let last = 0;
    const tick = (now: number) => {
      const fraction = Math.min(1, (now - began) / 15000);
      if (now - last > 50 || fraction === 1) { setTime(T0 + fraction * (T1 - T0)); last = now; }
      if (fraction < 1) frame.current = requestAnimationFrame(tick);
      else setPlaying(false);
    };
    frame.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame.current);
  }, [playing]);
  const d = s.day, b = s.benefit;
  const order = ["early", "morning", "day"];
  const sortW = <T extends { window: string }>(xs: T[]) => [...xs].sort((a, c) => order.indexOf(a.window) - order.indexOf(c.window));
  const rows: Row[] = [
    { name: "Funicular", sub: `${num(d.funicular.containers)} containers, ${num(d.funicular.km, 1)} km`, start: d.funicular.start, end: d.funicular.end, tone: "cst", tours: 0 },
    ...sortW(d.cst).map(c => ({ name: `CST · ${WINDOW_LABEL[c.window] ?? c.window}`, sub: `${num(c.vehicles)} vehicles, ${num(c.tours)} tours, ${num(c.stops)} stops`, start: c.start, end: c.end, tone: "cst" as const, tours: c.tours })),
    ...sortW(d.road).map(c => ({ name: `truck ${en(c.label)} · ${WINDOW_LABEL[c.window] ?? c.window}`, sub: `${num(c.vehicles)} vehicles, ${num(c.tours)} tours, ${num(c.stops)} stops`, start: c.start, end: c.end, tone: "truck" as const, tours: c.tours })),
  ];
  const activeRows = time === null ? [] : rows.filter(r => activeAt(toMin(r.start), toMin(r.end), time));
  const activeCst = activeRows.filter(r => r.tone === 'cst').reduce((n, r) => n + r.tours, 0);
  const activeRoad = activeRows.filter(r => r.tone === 'truck').reduce((n, r) => n + r.tours, 0);
  const days = b.operating_days;
  const factor = period === 0 ? 1 : days;
  const ben: [string, number, number, number][] = [
    ["Heavy truck trips per day", b.heavy_trips, 0, 0],
    ["of which before 07:00", b.heavy_trips_early, 0, 0],
    ["Heavy truck km per day", b.heavy_km, 0, 0],
    ["km in the delivery area", b.area_km_road, b.area_km_cst, 0],
    ["CO₂e t per day", b.co2_kg_road / 1000, b.co2_kg_cst / 1000, 1],
  ];
  return (
    <Page title="A typical day">
      <Section title="Daily schedule" text="The Funicular runs at night, and e-vans deliver from the hub. Today’s trucks are shown below for comparison.">
        <Button variant="outline" aria-pressed={playing} onClick={() => { if (playing) setPlaying(false); else { setTime(T0); setPlaying(true); } }}>{playing ? 'Stop' : 'Play day'}</Button>
        <p className="my-4 min-h-5 text-xs text-muted-foreground tabular-nums" aria-live={playing ? 'off' : 'polite'}>{clockText(time ?? T0)} · active: {activeRows.some(r => r.name === 'Funicular') ? 'Funicular / ' : ''}{activeCst} CST tours / {activeRoad} truck tours</p>
        <div className="overflow-x-auto">
          <div className="min-w-[720px]">
            <div className="relative ml-56 h-5 text-[11px] text-muted-foreground">
              {HOURS.map(h => <span key={h} className="absolute -translate-x-1/2 tabular-nums" style={{ left: `${pos(`${h}:00`)}%` }}>{String(h).padStart(2, "0")}</span>)}
            </div>
            {rows.map((r, i) => (
              <div key={i} className="flex items-center border-t py-2">
                <div className="w-56 shrink-0 pr-4">
                  <div className="truncate text-sm">{r.name}</div>
                  <div className="truncate text-xs text-muted-foreground">{r.sub}</div>
                </div>
                <div className="relative h-4 flex-1">
                  {HOURS.map(h => <span key={h} className="absolute top-0 h-full w-px bg-border" style={{ left: `${pos(`${h}:00`)}%` }} />)}
                  <Button variant="ghost" aria-label={`${r.name}: ${r.start}–${r.end}, ${r.sub}`} className={`group absolute top-0 h-full min-h-0 rounded-sm p-0 transition-opacity hover:opacity-100 focus:opacity-100 ${r.tone === "cst" ? "bg-cst hover:bg-cst" : "bg-truck hover:bg-truck"} ${time !== null && !activeAt(toMin(r.start), toMin(r.end), time) ? 'opacity-25' : 'opacity-100'}`}
                    style={{ left: `${pos(r.start)}%`, width: `${Math.max(0.5, pos(r.end) - pos(r.start))}%` }}>
                    <span className="pointer-events-none absolute bottom-6 left-0 z-20 hidden w-56 whitespace-normal rounded border bg-background px-3 py-2 text-left text-xs text-foreground group-hover:block group-focus:block">{r.start}–{r.end} · {r.sub}</span>
                  </Button>
                  {time !== null && <span className="pointer-events-none absolute -inset-y-2 z-10 w-px bg-foreground" style={{ left: `${(time - T0) / (T1 - T0) * 100}%` }} />}
                </div>
              </div>
            ))}
          </div>
        </div>
      </Section>

      <Section title="Benefits for the city" text="Fewer heavy trucks in neighbourhoods, with almost no CO₂ on the last mile." note="CO₂e includes the truck journey from Härkingen, but excludes electricity for the Funicular.">
        <div className="mb-6"><Segments label="Period" options={['per day', 'per year']} value={period} onChange={setPeriod} /></div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-sm tabular-nums [&_th]:px-3 [&_td]:px-3 [&_th:first-child]:pl-0 [&_td:first-child]:pl-0">
            <thead className="text-left text-xs text-muted-foreground"><tr className="border-b">
              <th className="py-2 font-normal" /><th className="py-2 text-right font-normal">Today</th><th className="py-2 text-right font-normal">CST</th><th className="py-2 text-right font-normal">Reduction {period === 0 ? "per day" : "per year"}</th>
            </tr></thead>
            <tbody>{ben.map(([l, a, c, dg]) => (
              <tr key={l} className="border-b last:border-0">
                <td className="py-2">{period === 0 ? l : l.replace("per day", "per year")}</td>
                <td className="py-2 text-right text-truck-ink">{num(a * factor, dg)}</td>
                <td className="py-2 text-right text-cst-ink">{num(c * factor, dg)}</td>
                <td className="py-2 text-right font-medium">{num((a - c) * factor, dg)}</td>
              </tr>))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-muted-foreground">{num(days)} operating days per year.</p>
      </Section>
    </Page>
  );
}
