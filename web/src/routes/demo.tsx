import { en } from "@/lib/english";
import { createFileRoute, ClientOnly } from "@tanstack/react-router";
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import {
  CASES, co2, cstCost, formatClock, simulate, truckCost, type CaseId, type RaceCase,
} from "@/lib/sim";

import { Button } from "@/components/ui/button";
import { RotateCcw } from "lucide-react";

const RaceMap = lazy(() => import("@/components/RaceMap"));

export const Route = createFileRoute("/demo")({
  head: () => ({
    meta: [
      { title: "Truck vs CST · District 4 delivery race" },
      { name: "description", content: "Live simulation: truck versus Cargo sous terrain delivering in Zürich Districts 4 and 7." },
      { property: "og:title", content: "Truck vs CST · Zürich delivery race" },
      { property: "og:description", content: "Two Zürich cases compared: delivery times, costs and CO₂ on real road routes." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: Index,
});

const SPEEDS = [1, 3, 10] as const;
const MS_PER_MIN = 250;

const chf = (v: number) => v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const kg = (v: number) => v.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function useSimClock(race: RaceCase) {
  const [t, setT] = useState(race.start);
  const [running, setRunning] = useState(false);
  const [speed, setSpeed] = useState<(typeof SPEEDS)[number]>(3);
  const speedRef = useRef(speed);
  speedRef.current = speed;

  useEffect(() => {
    if (!running) return;
    let raf = 0;
    let last = performance.now();
    const tick = (now: number) => {
      const dt = now - last;
      last = now;
      setT((prev) => {
        const next = Math.min(race.end, prev + (dt / MS_PER_MIN) * speedRef.current);
        if (next >= race.end) setRunning(false);
        return next;
      });
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [running, race.end]);

  const toggle = () => { if (t >= race.end) setT(race.start); setRunning((r) => !r); };
  const restart = () => { setT(race.start); setRunning(false); };
  return { t, running, speed, setSpeed, toggle, restart };
}

function MapFallback() {
  return <div className="h-full w-full bg-muted" />;
}

function Index() {
  const { gebiet = "kreis4" } = Route.useSearch();
  return <>{gebiet === 'zuerich' && <p className="px-6 pt-4 text-xs text-muted-foreground">The race is available for Districts 4 and 7. For all of Zürich, see the Route planner.</p>}<InitialRace key={gebiet} initial={gebiet === 'kreis7' ? 'kreis7' : 'kreis4'} /></>;
}

function InitialRace({ initial }: { initial: CaseId }) {
  const [caseId, setCaseId] = useState<CaseId>(initial);
  return <Race key={caseId} race={CASES[caseId]} onCaseChange={setCaseId} />;
}

function Race({ race, onCaseChange }: { race: RaceCase; onCaseChange: (id: CaseId) => void }) {
  const clock = useSimClock(race);
  const N = race.data.n_stops;
  const district = race.id === "kreis4" ? 4 : 7;
  const [mainRun, setMainRun] = useState(40);
  const snap = useMemo(() => simulate(clock.t, race), [clock.t, race]);

  const truckChf = truckCost(snap.truck.progress, race);
  const cstChf = cstCost(snap.cst.progress, mainRun, race);
  const saving = truckChf - cstChf;
  const bothDone = clock.t >= Math.max(race.times.truckDone, race.times.cstDone);
  const costPct = Math.round((1 - cstCost(N, mainRun, race) / truckCost(N, race)) * 100);

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="flex flex-wrap items-start justify-between gap-4 border-b px-6 py-4 lg:px-10">
        <div>
          <h1 className="text-lg font-semibold">Truck vs CST · District {district} delivery race</h1>
          <p className="text-sm text-muted-foreground">Early window 05:00–07:00 · {N} shops · {race.data.early_eup} pallets</p>
        </div>
        <div className="max-w-full lg:max-w-sm">
          <div className="flex w-fit rounded-md border p-0.5 lg:ml-auto" role="group" aria-label="Case">
            {(["kreis4", "kreis7"] as const).map(id => <Button key={id} variant="ghost" aria-pressed={race.id === id} onClick={() => onCaseChange(id)} className={race.id === id ? "bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground" : "text-muted-foreground"}>District {id === "kreis4" ? 4 : 7}</Button>)}
          </div>
          {district === 7 && <p className="mt-2 text-xs text-muted-foreground lg:text-right">Hub: {race.data.dh_name} (only location in the 45–55 km ring)</p>}
        </div>
      </header>

      <main className="grid gap-8 px-6 py-6 lg:grid-cols-[minmax(0,65fr)_minmax(0,35fr)] lg:px-10">
        <section className="flex min-w-0 flex-col gap-4">
          <div className="relative h-[60vh] min-h-[420px] overflow-hidden rounded-lg border lg:h-[calc(100vh-15rem)]">
            <div className="pointer-events-none absolute left-4 top-4 z-[1000] rounded-md bg-background/90 px-4 py-2">
              <div className="text-4xl font-medium tabular-nums" data-testid="clock">{formatClock(clock.t)}</div>
              <div className="text-xs text-muted-foreground">Simulation time</div>
            </div>
            <ClientOnly fallback={<MapFallback />}>
              <Suspense fallback={<MapFallback />}>
                <RaceMap snap={snap} race={race} />
              </Suspense>
            </ClientOnly>
            {clock.t >= race.times.hubArrival && clock.t < race.times.arrive && <div className="pointer-events-none absolute bottom-7 left-3 right-3 z-[1000] w-fit rounded-md bg-background/95 px-3 py-2 text-xs text-muted-foreground">
              {clock.t < race.times.depart ? `Truck waiting until ${race.data.truck.dep}` : "Truck on the A1"} · Arrival {race.data.truck.arr_city}
            </div>}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Button variant="ghost" onClick={clock.toggle} className="rounded-md bg-primary px-5 py-2 text-sm font-medium text-background transition-opacity hover:opacity-85">
              {clock.running ? "Pause" : clock.t > race.start && clock.t < race.end ? "Resume" : "Start"}
            </Button>
            <Button variant="outline" size="icon" onClick={clock.restart} aria-label="Restart" title="Restart"><RotateCcw /></Button>
            <div className="ml-auto flex rounded-md border p-0.5" role="group" aria-label="Speed">
              {SPEEDS.map((s) => (
                <Button variant="ghost" key={s} onClick={() => clock.setSpeed(s)} aria-pressed={clock.speed === s}
                  className={`rounded px-3 py-1.5 text-sm tabular-nums transition-colors ${clock.speed === s ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground"}`}>
                  {s}×
                </Button>
              ))}
            </div>
          </div>
          <Legend />
        </section>

        <aside className="flex min-w-0 flex-col gap-4">
          <Scoreboard title="Truck · today" sub={`Road, ${race.data.truck.vehicles} truck`} accent="truck" chfValue={truckChf} count={snap.truck.count} progress={snap.truck.progress} n={N} co2={co2(snap.truck.progress, "truck", race)} status={snap.truck.status} />
          <Scoreboard title="CST" sub={`Funicular + Hub + ${race.data.cst.vans} e-vans`} accent="cst" chfValue={cstChf} count={snap.cst.count} progress={snap.cst.progress} n={N} co2={co2(snap.cst.progress, "cst", race)} status={snap.cst.status} />

          <div className="flex items-baseline justify-between border-t pt-4">
            <span className="text-sm text-muted-foreground">CST savings</span>
            <span className={`text-2xl font-medium tabular-nums ${saving > 0.005 ? "text-positive" : "text-muted-foreground"}`}>
              {saving < -0.005 ? "−" : ""}CHF {chf(Math.abs(saving))}
            </span>
          </div>

          <div className="rounded-lg border p-5">
            <div className="flex items-baseline justify-between">
              <label htmlFor="mainrun" className="text-sm font-medium">Main haul (assumption) CHF/pallet</label>
              <span className="text-sm tabular-nums">{mainRun}</span>
            </div>
            <input id="mainrun" type="range" min={0} max={Math.max(100, Math.ceil(race.data.x_max / 10) * 10 + 20)} value={mainRun} onChange={(e) => setMainRun(Number(e.target.value))}
              className="mt-3 w-full accent-cst" />
            <p className={`mt-2 text-xs ${mainRun > race.data.x_max ? "text-foreground" : "text-muted-foreground"}`}>
              Up to CHF {Math.round(race.data.x_max)} per pallet, CST stays cheaper than the truck (break-even, District {district}).
            </p>
          </div>
        </aside>
      </main>

      {bothDone && (
        <section className="mb-6 border-y px-6 py-8 lg:px-10" aria-label="Results">
          <div className="grid gap-8 sm:grid-cols-3">
            <Kpi value={`${race.times.truckDone - race.times.cstDone} min`} label={`finished earlier (${race.data.cst.last} instead of ${race.data.truck.last})`} />
            <Kpi value={`${costPct >= 0 ? "−" : "+"}${Math.abs(costPct)} %`} label="Costs" muted={costPct < 0} />
            <Kpi value={`−${((1 - race.data.cst_co2_day / race.data.road_co2_day) * 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} %`} label="CO₂" />
          </div>
          <p className="mt-8 text-sm text-muted-foreground">
            Scaled to all of Zürich: 348 pallets per day, with a main haul costing up to CHF 109 per pallet — CST stays cheaper.
          </p>
        </section>
      )}

      <footer className="px-6 pb-8 text-xs text-muted-foreground lg:px-10">
        Values from our cost model (full costs, baseline values, District {district}, START Hack 2026). Travel times and costs per pallet come from the model; the main haul is an assumption. Map data © OpenStreetMap contributors; shops from OpenStreetMap.
      </footer>
    </div>
  );
}

function Legend() {
  const dot = "inline-block h-2 w-2 rounded-full";
  return (
    <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground">
      <span className="flex items-center gap-1.5"><span className={`${dot} bg-truck`} />Truck delivered</span>
      <span className="flex items-center gap-1.5"><span className={`${dot} bg-cst`} />CST delivered</span>
      <span className="flex items-center gap-1.5"><span className={`${dot} bg-border`} />pending</span>
      <span>Two dots per shop: truck on the left, CST on the right</span>
    </div>
  );
}

function Scoreboard(p: { title: string; sub: string; accent: "truck" | "cst"; n: number; chfValue: number; count: number; progress: number; co2: number; status: string }) {
  const text = p.accent === "truck" ? "text-truck-ink" : "text-cst-ink";
  const bar = p.accent === "truck" ? "bg-truck" : "bg-cst";
  return (
    <div className="rounded-lg border p-5" data-testid={`board-${p.accent}`}>
      <div className="flex items-baseline justify-between gap-3">
        <h2 className={`text-sm font-semibold ${text}`}>{p.title}</h2>
        <span className="truncate text-xs text-muted-foreground">{p.sub}</span>
      </div>
      <div className="mt-3 text-4xl font-medium tabular-nums">CHF {chf(p.chfValue)}</div>
      <div className="mt-4 flex items-baseline justify-between text-sm">
        <span className="text-muted-foreground">Shops delivered</span>
        <span className="tabular-nums">{p.count} / {p.n}</span>
      </div>
      <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-muted">
        <div className={`h-full ${bar}`} style={{ width: `${(p.progress / p.n) * 100}%` }} />
      </div>
      <div className="mt-3 flex items-baseline justify-between text-sm">
        <span className="text-muted-foreground">CO₂</span>
        <span className="tabular-nums">{kg(p.co2)} kg</span>
      </div>
      <div className="mt-1 flex items-baseline justify-between text-sm">
        <span className="text-muted-foreground">Status</span>
        <span>{en(p.status)}</span>
      </div>
    </div>
  );
}

function Kpi({ value, label, muted }: { value: string; label: string; muted?: boolean }) {
  return (
    <div>
      <div className={`text-4xl font-medium tabular-nums ${muted ? "text-muted-foreground" : ""}`}>{value}</div>
      <div className="mt-1 text-sm text-muted-foreground">{label}</div>
    </div>
  );
}
