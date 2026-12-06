import { en } from "@/lib/english";
import { ClientOnly, createFileRoute } from "@tanstack/react-router";
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { WINDOW_LABEL, depots, num, type ScopeKey, type Tour } from "@/lib/results";
import { optimiseOrder, tourKm } from "@/lib/routing";
import { Page, Section } from "@/components/site/ui";
import { tours } from "@/lib/tours";
import { Button } from "@/components/ui/button";
import { Play } from "lucide-react";
import { DriveControls, useDriveClock } from "@/components/DriveControls";
import { preparePlayback, clockText } from "@/lib/tourSimulation";
import type { PlanStop } from "@/components/PlannerMap";

const ToursMap = lazy(() => import("@/components/ToursMap"));
const PlannerPlaybackMap = lazy(() => import("@/components/PlannerPlaybackMap"));
const PlannerMap = lazy(() => import("@/components/PlannerMap"));

export const Route = createFileRoute("/routen")({
  head: () => ({ meta: [{ title: "Route planner · CST Zürich" }, { name: "description", content: "Optimised CST and truck tours, plus a custom route planner." }, { property: "og:title", content: "Route planner · CST Zürich" }, { property: "og:description", content: "Optimised CST and truck tours, plus a custom route planner." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" }] }),
  component: Routen,
});

const BLUES = Array.from({ length: 7 }, (_, i) => `--tour-cst-${i}`);
const REDS = Array.from({ length: 7 }, (_, i) => `--tour-truck-${i}`);
const fallback = <div className="h-full bg-muted" />;
const seg = (on: boolean) => `whitespace-nowrap rounded px-3 py-1.5 text-sm transition-colors ${on ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground"}`;

function Routen() {
  const { gebiet = "kreis4" } = Route.useSearch();
  return (
    <Page title="Route planner">
      <Optimised key={`o-${gebiet}`} gebiet={gebiet} />
      <Planner key={`p-${gebiet}`} gebiet={gebiet} />
    </Page>
  );
}

function Optimised({ gebiet }: { gebiet: ScopeKey }) {
  const [chain, setChain] = useState<"cst" | "road">("cst");
  const [hover, setHover] = useState<number | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const all = tours(gebiet);
  const list = useMemo(() => all.filter(t => t.chain === chain), [all, chain]);
  const d = depots(gebiet);
  const sum = (c: "cst" | "road") => all.filter(t => t.chain === c).reduce((a, t) => a + t.km, 0);
  const groups = [...new Set(list.map(t => t.group))];
  const active = hover ?? open;
  const clock = useDriveClock(120, Math.max(1020, ...list.map(t => { const [h = 0, m = 0] = t.end.split(":").map(Number); return h * 60 + m; })));
  const counters = useRef<HTMLDivElement>(null);
  const statusEls = useRef(new Map<number, HTMLSpanElement>());
  const onFrame = (_t: number, delivered: number, vehicles: number, km: number, statuses: string[]) => {
    if (counters.current) counters.current.textContent = `Stops delivered ${delivered} / ${list.reduce((n, t) => n + t.stops.length, 0)} · Vehicles on the road ${vehicles} · km travelled ${num(km, 1)}`;
    statuses.forEach((status, i) => { const el = statusEls.current.get(i); if (el) el.textContent = en(status); });
  };
  const pick = (c: "cst" | "road") => { clock.reset(); setChain(c); setHover(null); setOpen(null); };
  return (
    <Section title="Optimised tours" text="Tours optimised with OR-Tools for delivery windows and capacity, using road routes from OSRM.">
      <div className="flex w-fit max-w-full flex-wrap rounded-md border p-0.5" role="group" aria-label="Delivery chain">
        <Button variant="ghost" className={seg(chain === "cst")} onClick={() => pick("cst")}>CST · e-vans from the hub</Button>
        <Button variant="ghost" className={seg(chain === "road")} onClick={() => pick("road")}>Today’s truck from Härkingen</Button>
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div className="min-w-0">
        <div className="relative h-[480px] overflow-hidden rounded-lg border">
          <ClientOnly fallback={fallback}>
            <Suspense fallback={fallback}>
              <ToursMap key={chain} tours={list} depot={chain === "cst" ? d.cst : d.road} time={clock.time} cityWide={gebiet === "zuerich"} onFrame={onFrame} colors={chain === "cst" ? BLUES : REDS} road={chain === "road"} active={active} onHover={setHover} />
            </Suspense>
          </ClientOnly>
          <div className="pointer-events-none absolute left-3 top-3 z-[500] rounded bg-background/95 px-3 py-2"><span ref={clock.label} className="text-xl font-medium tabular-nums">02:00 Simulation time</span></div>
          {chain === "road" && <div className="pointer-events-none absolute left-3 bottom-3 z-[500] rounded bg-background/90 px-2 py-1 text-xs text-muted-foreground">Journey from Härkingen ~60 km</div>}
        </div>
        <DriveControls clock={clock} />
        <div ref={counters} className="mt-3 text-xs text-muted-foreground tabular-nums">Stops delivered 0 / {list.reduce((n, t) => n + t.stops.length, 0)} · Vehicles on the road 0 · km travelled 0</div>
        </div>
        <div className="min-w-0">
          <div className="grid grid-cols-3 gap-4 border-b pb-4">
            {([[num(list.length), "Tours"], [num(list.reduce((a, t) => a + t.stops.length, 0)), "stops"], [num(list.reduce((a, t) => a + t.km, 0), 1), "Vehicle km"]] as const).map(([v, l]) => (
              <div key={l}><div className="text-xl font-medium tabular-nums">{v}</div><div className="text-xs text-muted-foreground">{l}</div></div>
            ))}
          </div>
          <p className="mt-3 text-xs text-muted-foreground">CST: {num(sum("cst"), 1)} km in the neighbourhood · truck: {num(sum("road"), 1)} km total (including the journey to the city)</p>
          <div className="mt-4 max-h-[380px] overflow-y-auto pr-1">
            {groups.map(g => (
              <div key={g} className="mb-4">
                <div className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">{en(g)}</div>
                {list.map((t, i) => t.group === g && (
                  <TourRow key={i} t={t} color={`var(${(chain === "cst" ? BLUES : REDS)[i % 7] ?? "--cst"})`} statusRef={el => { if (el) statusEls.current.set(i, el); else statusEls.current.delete(i); }} open={open === i} dim={active !== null && active !== i}
                    onEnter={() => setHover(i)} onLeave={() => setHover(null)} onClick={() => setOpen(open === i ? null : i)} />
                ))}
              </div>
            ))}
          </div>
        </div>
      </div>
    </Section>
  );
}

function TourRow({ t, color, statusRef, open, dim, onEnter, onLeave, onClick }: { t: Tour; color: string; statusRef: (el: HTMLSpanElement | null) => void; open: boolean; dim: boolean; onEnter: () => void; onLeave: () => void; onClick: () => void }) {
  return (
    <div onMouseEnter={onEnter} onMouseLeave={onLeave} className={`border-b transition-opacity ${dim ? "opacity-50" : ""}`}>
      <Button variant="ghost" onClick={onClick} aria-expanded={open} className="h-auto flex w-full items-start justify-start gap-2 px-0 py-2 text-left text-sm whitespace-normal">
        <span className="inline-block h-2 w-2 shrink-0 rounded-full" style={{ background: color }} />
        <span className="min-w-0 flex-1 tabular-nums">Tour {t.tour} · {t.start}–{t.end} · {t.stops.length} stops · {num(t.km, 1)} km · {num(t.eup, 1)} pallets</span>
        <span ref={statusRef} className="shrink-0 text-xs text-muted-foreground">waiting</span>
      </Button>
      {open && (
        <ol className="pb-3 pl-4 text-xs">
          {t.stops.map((s, j) => (
            <li key={j} className="grid grid-cols-[20px_minmax(0,1fr)_auto] gap-2 py-0.5 tabular-nums">
              <span className="text-muted-foreground">{j + 1}</span>
              <span className="truncate">{en(s.name)} <span className="text-muted-foreground">· {WINDOW_LABEL[s.window] ?? s.window}</span></span>
              <span>{s.arrival} · {num(s.eup, 1)} pallets (EUP)</span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

type Result = { line: [number, number][]; km: number; min: number | null; fallback: boolean };

function Planner({ gebiet }: { gebiet: ScopeKey }) {
  const hub = depots(gebiet).cst;
  const stops = useMemo<PlanStop[]>(() => {
    const m = new Map<string, PlanStop>();
    for (const t of tours(gebiet)) if (t.chain === "cst") for (const s of t.stops) {
      const key = `${s.lat},${s.lon}`;
      if (!m.has(key)) m.set(key, { key, name: s.name, lat: s.lat, lon: s.lon });
    }
    return [...m.values()];
  }, [gebiet]);
  const [picked, setPicked] = useState<string[]>([]);
  const [res, setRes] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [playback, setPlayback] = useState(false);
  const requestId = useRef(0);
  const toggle = (k: string) => {
    requestId.current++; setPlayback(false); setRes(null);
    setPicked(p => p.includes(k) ? p.filter(x => x !== k) : p.length >= 23 ? p : [...p, k]);
  };
  const optimise = async () => {
    const id = ++requestId.current;
    setPlayback(false);
    const byKey = new Map(stops.map(s => [s.key, s]));
    const order = optimiseOrder(hub, picked.flatMap(k => { const stop = byKey.get(k); return stop ? [stop] : []; }));
    setPicked(order.map(s => s.key));
    const pts = [hub, ...order, hub];
    setBusy(true);
    try {
      const r = await fetch(`https://router.project-osrm.org/route/v1/driving/${pts.map(p => `${p.lon},${p.lat}`).join(";")}?overview=full&geometries=geojson`);
      if (!r.ok) throw new Error(String(r.status));
      const j = await r.json();
      const route = j.routes?.[0];
      if (!route) throw new Error("no route");
      if (id !== requestId.current) return;
      setRes({ line: route.geometry.coordinates.map(([lon, lat]: [number, number]) => [lat, lon]), km: route.distance / 1000, min: route.duration / 60, fallback: false });
    } catch {
      if (id !== requestId.current) return;
      setRes({ line: pts.map(p => [p.lat, p.lon]), km: tourKm(hub, order), min: null, fallback: true });
    } finally { setBusy(false); }
  };
  return (
    <Section title="Plan your own route" text="Select shops on the map to add them to the route. The CST hub is the start and finish."
      note="Distance and time only, not costs. See Costs for costs per pallet.">
      <div className="h-[460px] overflow-hidden rounded-lg border">
        <ClientOnly fallback={fallback}>
          <Suspense fallback={fallback}><PlannerMap stops={stops} depot={hub} picked={picked} line={res?.line ?? null} onToggle={busy ? () => {} : toggle} /></Suspense>
        </ClientOnly>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Button variant="outline" disabled={!picked.length || busy} onClick={optimise} className="rounded-md bg-primary px-4 py-2 text-sm text-background disabled:opacity-40">Optimise stop order</Button>
        <Button variant="outline" disabled={!picked.length || busy} onClick={() => { requestId.current++; setPlayback(false); setPicked([]); setRes(null); }} className="rounded-md border px-4 py-2 text-sm disabled:opacity-40">Reset</Button>
        <span className="text-sm text-muted-foreground tabular-nums">{picked.length} stops selected{busy ? " · Calculating route …" : ""}</span>
      </div>
      {res && res.min !== null && <Button variant="outline" className="mt-4" onClick={() => setPlayback(v => !v)}><Play size={14} />{playback ? "Close playback" : "Play drive"}</Button>}
      {res && (
        <p className="mt-4 text-sm tabular-nums">
          <span className="font-medium">{num(res.km, 1)} km</span>
          {res.min !== null && <> · {num(res.min)} min driving time</>}
          {" "}+ {picked.length} × 5 min stop time ≈ {num((res.min ?? 0) + picked.length * 5)} min
          {res.fallback && <span className="ml-2 text-muted-foreground">Straight-line estimate (road routing unavailable)</span>}
        </p>
      )}
      {res && res.min !== null && playback && <Playback result={res} stops={picked.flatMap(k => { const stop = stops.find(s => s.key === k); return stop ? [stop] : []; })} />}
    </Section>
  );
}

function Playback({ result, stops }: { result: Result; stops: PlanStop[] }) {
  const route = useMemo(() => preparePlayback(result.line, stops, result.min ?? 0), [result, stops]);
  const clock = useDriveClock(300, route.end);
  useEffect(() => { clock.play(); }, []);
  return <div className="mt-6">
    <div className="relative h-[360px] overflow-hidden rounded-lg border">
      <ClientOnly fallback={fallback}><Suspense fallback={fallback}><PlannerPlaybackMap route={route} time={clock.time} /></Suspense></ClientOnly>
      <div className="pointer-events-none absolute left-3 top-3 z-[500] rounded bg-background/95 px-3 py-2"><span ref={clock.label} className="text-xl font-medium tabular-nums">{clockText(300)} Simulation time</span></div>
    </div>
    <DriveControls clock={clock} />
  </div>;
}
