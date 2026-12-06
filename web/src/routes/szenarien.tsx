import { en } from "@/lib/english";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { CountNumber } from "@/components/site/interactive";
import { annualBudget, leverCombo } from "@/lib/analysis";
import { CartesianGrid, Line, LineChart, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { chf2, num, scope } from "@/lib/results";
import { C, Glossary, Page, Section, axis } from "@/components/site/ui";

export const Route = createFileRoute("/szenarien")({
  head: () => ({ meta: [{ title: "Scenarios · CST Zürich" }, { name: "description", content: "What changes the margin for the main haul." }, { property: "og:title", content: "Scenarios · CST Zürich" }, { property: "og:description", content: "What changes the margin for the main haul." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" }] }),
  component: Scenarios,
});

/** Horizontal bars on a shared scale with a reference line at `base`. */
function BarList({ items, base, max }: { items: { label: string; x: number; sub?: string }[]; base: number; max: number }) {
  const w = (v: number) => `${Math.max(0, (v / max) * 100)}%`;
  return (
    <div className="space-y-3">
      {items.map(it => (
        <div key={it.label} className="grid gap-1 sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] sm:items-center sm:gap-6">
          <div className="min-w-0">
            <div className="text-sm">{it.label}</div>
            {it.sub && <div className="text-xs text-muted-foreground">{it.sub}</div>}
          </div>
          <div className="flex items-center gap-3">
            <div className="relative h-3 flex-1">
              <div className={`absolute inset-y-0 left-0 rounded-sm ${it.x >= base ? "bg-cst" : "bg-truck"}`} style={{ width: w(it.x) }} />
              <div className="absolute -inset-y-1 w-px bg-foreground" style={{ left: w(base) }} />
            </div>
            <span className="w-14 shrink-0 text-right text-sm tabular-nums">{num(it.x, 1)}</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function Scenarios() {
  const { gebiet = "kreis4" } = Route.useSearch();
  const s = scope(gebiet);
  const [selection, setSelection] = useState<{ area: string; on: number[] }>({ area: gebiet, on: [] });
  const on = selection.area === gebiet ? selection.on : [];
  const combo = leverCombo(s, on);
  const noLever = leverCombo(s, []);
  const [volumeIndex, setVolumeIndex] = useState(0);
  const [startIndex, setStartIndex] = useState(0);
  const volume = s.volume[Math.min(volumeIndex, s.volume.length - 1)];
  const start = s.start_time[Math.min(startIndex, s.start_time.length - 1)];
  const base = s.kpi.x_max;
  const polMax = Math.max(base, ...s.policy.map(p => p.x)) * 1.05;
  const swMax = Math.max(base, ...s.switches.map(p => p.x)) * 1.05;
  const tor = [...s.elasticities].map(e => ({ ...e, spread: Math.abs(e.high - e.low) })).sort((a, b) => b.spread - a.spread).slice(0, 10);
  const tMin = Math.min(...tor.flatMap(e => [e.low, e.high]), base), tMax = Math.max(...tor.flatMap(e => [e.low, e.high]), base);
  const tp = (v: number) => ((v - tMin) / (tMax - tMin || 1)) * 100;
  const pkg = s.package.map((p, i) => ({ ...p, n: i + 1 }));
  const baseLine = <ReferenceLine y={base} stroke={C.muted} strokeDasharray="3 3" />;
  return (
    <Page title="What changes the margin?">
      <Section title="Combine measures">
        <div className="grid gap-3 sm:grid-cols-2">
          {s.levers.labels.map((label, i) => <label key={label} className="flex cursor-pointer items-center gap-3 rounded-md border px-4 py-3 text-sm hover:bg-muted">
            <input type="checkbox" className="h-4 w-4 accent-cst" checked={on.includes(i)} onChange={() => setSelection({ area: gebiet, on: on.includes(i) ? on.filter(n => n !== i) : [...on, i] })} />{en(label)}
          </label>)}
        </div>
        <div className="mt-6 min-h-28" aria-live="polite">
          {combo?.x_max != null ? <><div className="text-3xl font-medium tabular-nums text-cst-ink"><CountNumber value={combo.x_max} prefix="CHF " /> <span className="text-sm">Margin per pallet</span></div>
          <p className="mt-2 text-sm tabular-nums">{combo.x_max - (noLever?.x_max ?? base) >= 0 ? '+' : ''}{num(combo.x_max - (noLever?.x_max ?? base), 2)} CHF compared with no measures</p></> : <p className="text-xl font-medium">delivery not possible (delivery window too short)</p>}
          {combo && <p className="mt-2 text-sm text-muted-foreground tabular-nums">truck CHF {chf2(combo.road)} / pallet (EUP) · CST CHF {chf2(combo.cst)} / pallet (EUP)</p>}
        </div>
      </Section>
      <Glossary />

      <Section title="What the city can do" text={`Individual measures and their Margin. The anthracite line is today’s value (CHF ${num(base, 1)}).`}>
        <BarList items={s.policy.map(p => ({ label: en(p.label), x: p.x, sub: en(p.why) }))} base={base} max={polMax} />
      </Section>

      <Section title="Combined measures" text="Measures added one after another: the margin grows step by step.">
        <div className="h-64">
          <ResponsiveContainer>
            <LineChart data={pkg} margin={{ left: 0, right: 16, top: 8 }}>
              <CartesianGrid vertical={false} stroke={C.grid} />
              <XAxis dataKey="n" tick={axis} />
              <YAxis tick={axis} width={40} />
              <Tooltip labelFormatter={(n: number) => en(pkg[n - 1]?.label ?? "")} formatter={(v: number) => [`CHF ${chf2(v)}`, "Margin"]} />
              <Line type="stepAfter" dataKey="x" stroke={C.cst} strokeWidth={2} dot={{ r: 3 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <ol className="mt-4 space-y-1 text-sm">
          {pkg.map(p => <li key={p.n} className="flex gap-3"><span className="w-4 text-muted-foreground tabular-nums">{p.n}</span><span className="flex-1">{en(p.label)}</span><span className="tabular-nums">{num(p.x, 1)}</span></li>)}
        </ol>
      </Section>

      <Section title="Sensitivity (±20%)" text="Each assumption tested 20% lower and higher. The most influential assumptions are at the top.">
        <div className="space-y-2">
          {tor.map(e => {
            const lo = Math.min(e.low, e.high), hi = Math.max(e.low, e.high);
            return (
              <div key={e.label} className="grid gap-1 sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] sm:items-center sm:gap-6">
                <div className="text-sm">{en(e.label)}</div>
                <div className="flex items-center gap-3 text-xs tabular-nums text-muted-foreground">
                  <span className="w-10 text-right">{num(e.low, 1)}</span>
                  <div className="relative h-3 flex-1">
                    <div className="absolute inset-y-0 rounded-sm bg-truck" style={{ left: `${tp(lo)}%`, width: `${Math.max(0, tp(Math.min(hi, base)) - tp(lo))}%` }} />
                    <div className="absolute inset-y-0 rounded-sm bg-cst" style={{ left: `${tp(Math.max(lo, base))}%`, width: `${Math.max(0, tp(hi) - tp(Math.max(lo, base)))}%` }} />
                    <div className="absolute -inset-y-1 w-px bg-foreground" style={{ left: `${tp(base)}%` }} />
                  </div>
                  <span className="w-10">{num(e.high, 1)}</span>
                </div>
              </div>
            );
          })}
        </div>
        <p className="mt-3 text-xs text-muted-foreground">Left: value at −20%. Right: at +20%.</p>
      </Section>

      <Section title="Other assumptions" text="What happens when a model assumption changes.">
        <BarList items={s.switches.map(p => ({ label: en(p.label), x: p.x }))} base={base} max={swMax} />
      </Section>

      <Section title="More participants" text="Margin by the number of pallets handled by CST per day.">
        <label htmlFor="volume" className="text-sm">Pallets per day</label>
        <input id="volume" className="my-4 block w-full max-w-xl accent-cst" type="range" min={0} max={s.volume.length - 1} step={1} value={volumeIndex} onChange={e => setVolumeIndex(Number(e.target.value))} />
        {volume && <p className="mb-6 text-sm tabular-nums" aria-live="polite">{num(volume.eup_day, 1)} pallets/day · Margin CHF {chf2(volume.x_max)} · Annual margin CHF {num(annualBudget(volume.x_max, volume.eup_day, s.benefit.operating_days))}</p>}
        <div className="h-64">
          <ResponsiveContainer>
            <LineChart data={s.volume} margin={{ left: 0, right: 16, top: 8 }}>
              <CartesianGrid vertical={false} stroke={C.grid} />
              <XAxis dataKey="eup_day" type="number" domain={["dataMin", "dataMax"]} tick={axis} tickFormatter={v => num(v)} />
              <YAxis tick={axis} width={40} />
              <Tooltip labelFormatter={(v: number) => `${num(v, 1)} pallets/day`} formatter={(v: number) => [`CHF ${chf2(v)}`, "Margin"]} />
              {baseLine}
              {volume && <ReferenceDot x={volume.eup_day} y={volume.x_max} r={6} fill={C.fg} stroke="var(--background)" />}
              <Line dataKey="x_max" stroke={C.cst} strokeWidth={2} dot={{ r: 3 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Section>

      <Section title="Later departure from the hub" text="How late the e-vans can leave. No value means delivery is no longer possible.">
        <label htmlFor="hub-start" className="text-sm">Hub departure</label>
        <input id="hub-start" className="my-4 block w-full max-w-xl accent-cst" type="range" min={0} max={s.start_time.length - 1} step={1} value={startIndex} onChange={e => setStartIndex(Number(e.target.value))} />
        <p className="mb-6 text-sm tabular-nums" aria-live="polite">{start?.t} · {start?.x_max == null ? 'delivery not possible' : `Margin CHF ${chf2(start.x_max)}`}</p>
        <div className="h-64">
          <ResponsiveContainer>
            <LineChart data={s.start_time} margin={{ left: 0, right: 16, top: 8 }}>
              <CartesianGrid vertical={false} stroke={C.grid} />
              <XAxis dataKey="t" tick={axis} />
              <YAxis tick={axis} width={40} />
              <Tooltip formatter={(v) => [typeof v === "number" ? `CHF ${chf2(v)}` : "delivery not possible", "Margin"]} />
              <Line dataKey="x_max" stroke={C.cst} strokeWidth={2} dot={{ r: 2 }} connectNulls={false} />
              {start && <ReferenceLine x={start.t} stroke={C.fg} />}
              {start?.x_max != null && <ReferenceDot x={start.t} y={start.x_max} r={6} fill={C.fg} stroke="var(--background)" />}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Section>
    </Page>
  );
}
