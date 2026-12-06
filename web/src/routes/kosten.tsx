import { en } from "@/lib/english";
import { ClientOnly, createFileRoute } from "@tanstack/react-router";
import { lazy, Suspense, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { R, chf0, chf2, num, scope } from "@/lib/results";
import { Button } from "@/components/ui/button";
import { C, Glossary, KpiRow, Page, Section, axis } from "@/components/site/ui";

import { Segments, RangePill } from "@/components/site/interactive";
import { annualBudget, costModel } from "@/lib/analysis";
const DistrictMap = lazy(() => import("@/components/DistrictMap"));

export const Route = createFileRoute("/kosten")({
  head: () => ({ meta: [{ title: "Costs per pallet · CST Zürich" }, { name: "description", content: "Costs per pallet: today’s truck versus CST, with margin for the main haul." }, { property: "og:title", content: "Costs per pallet · CST Zürich" }, { property: "og:description", content: "Costs per pallet: today’s truck versus CST, with margin for the main haul." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" }] }),
  component: Costs,
});

const shade = (base: string, i: number, n: number) => `color-mix(in oklab, ${base} ${100 - (i * 55) / Math.max(1, n - 1)}%, var(--background))`;

function Costs() {
  const { gebiet = "kreis4" } = Route.useSearch();
  const s = scope(gebiet);
  const [optimised, setOptimised] = useState(false);
  const [district, setDistrict] = useState<number | null>(null);
  const navigate = Route.useNavigate();
  const k = s.kpi;
  const model = costModel(s, optimised);
  const road: [string, number][] = optimised ? [["Optimised truck tours", model.road]] : Object.entries(s.cost_items.road).map(([l, v]) => [en(l), v] as [string, number]);
  const cst: [string, number][] = optimised ? [["Optimised CST tours", model.cst]] : Object.entries(s.cost_items.cst).map(([l, v]) => [en(l), v] as [string, number]);
  const pickDistrict = (n: number) => { if (n === 4 || n === 7) void navigate({ search: { gebiet: n === 4 ? 'kreis4' : 'kreis7' } }); };
  const rows = [
    { name: "truck", ...Object.fromEntries(road.map(([l, v]) => [`r:${l}`, v])) },
    { name: "CST", ...Object.fromEntries(cst.map(([l, v]) => [`c:${l}`, v])), gap: model.xMax },
  ];
  return (
    <Page title="Costs per pallet">
      <div className="mt-8 space-y-3">
        <Segments label="Truck planning" options={["Today’s truck: model (planned by delivery window)", "Optimised truck tours"]} value={optimised ? 1 : 0} onChange={i => setOptimised(i === 1)} />
        <p className="text-xs text-muted-foreground">The better today’s trucks are planned, the smaller the margin. In practice, Margin lies somewhere between the two.</p>
        <RangePill low={s.routed.x_max} high={k.x_max} />
      </div>
      <KpiRow items={[
        [chf0(model.road), "Today’s truck per pallet (EUP)"],
        [chf0(model.cst), "CST excluding main haul per pallet (EUP)"],
        [chf0(model.xMax), "Margin per pallet (EUP)"],
        [num(k.eup_day, 1), "Pallets per day"],
        [num(k.customers), "Customers"],
        [`${num(annualBudget(model.xMax, k.eup_day, s.benefit.operating_days) / 1e6, 1)} million`, "Annual margin (CHF)"],
      ]} />
      <Glossary />
      <MainRun xMax={model.xMax} eupDay={k.eup_day} days={s.benefit.operating_days} />

      <Section title="Cost breakdown" text="Full costs per pallet, broken down by item. The gap between CST and truck costs is the margin for the main haul."
        note={`With willingness to pay (+CHF ${chf2(k.wtp)}) and extra revenue (+CHF ${chf2(k.extras)}), the margin rises to CHF ${chf2(model.xMax + k.wtp + k.extras)}.`}>
        <p className="mb-4 min-h-8 text-xs text-muted-foreground">{optimised ? "Optimised tours have total costs only, with no itemised breakdown." : "Cost items from the analytical model."}</p>
        <div className="h-44">
          <ResponsiveContainer>
            <BarChart data={rows} layout="vertical" margin={{ left: 0, right: 16 }}>
              <CartesianGrid horizontal={false} stroke={C.grid} />
              <XAxis type="number" tick={axis} tickFormatter={v => num(v)} />
              <YAxis type="category" dataKey="name" tick={axis} width={44} />
              <Tooltip contentStyle={{ maxWidth: 240, whiteSpace: 'normal' }} shared={false} formatter={(v: number, n: string) => [`CHF ${chf2(v)} / pallet (EUP)${n === 'gap' ? '' : ` · ${num(v / (n.startsWith('r:') ? model.road : model.cst) * 100, 1)} %`}`, n === "gap" ? "Margin" : n.slice(2)]} />
              {road.map(([l], i) => <Bar key={l} dataKey={`r:${l}`} stackId="a" fill={shade(C.truck, i, road.length)} />)}
              {cst.map(([l], i) => <Bar key={l} dataKey={`c:${l}`} stackId="a" fill={shade(C.cst, i, cst.length)} />)}
              <Bar dataKey="gap" stackId="a" fill="transparent" stroke={C.muted} strokeDasharray="4 4">
                <LabelList dataKey="gap" position="center" formatter={(v: number) => (v ? `Margin ${num(v)}` : "")} style={{ fontSize: 12, fill: "var(--foreground)" }} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-4 min-h-24 grid content-start gap-x-8 gap-y-1 text-xs text-muted-foreground sm:grid-cols-2">
          {[...road.map(([l, v], i) => [l, v, shade(C.truck, i, road.length)] as const), ...cst.map(([l, v], i) => [l, v, shade(C.cst, i, cst.length)] as const)].map(([l, v, c]) => (
            <div key={l} className="flex items-center gap-2"><span className="inline-block h-2 w-2 shrink-0 rounded-sm" style={{ background: c }} /><span className="min-w-0 flex-1 truncate">{l}</span><span className="tabular-nums">{chf2(v)}</span></div>
          ))}
        </div>
      </Section>

      <Section title="All 12 districts" text="Margin per pallet when CST serves each district separately. These district figures come from the analytical model.">
        <div className="mb-6 h-[380px] overflow-hidden rounded-lg border">
          <ClientOnly fallback={<div className="h-full bg-muted" />}><Suspense fallback={<div className="h-full bg-muted" />}><DistrictMap active={district} onHover={setDistrict} onPick={pickDistrict} /></Suspense></ClientOnly>
        </div>
        <div className="mb-4 flex items-center gap-3 text-xs text-muted-foreground"><span>Less margin</span><span className="h-2 w-8 bg-cst/20" /><span className="h-2 w-8 bg-cst/50" /><span className="h-2 w-8 bg-cst/80" /><span>More margin</span></div>
        <div className="h-64">
          <ResponsiveContainer>
            <BarChart data={R.districts.map(d => ({ ...d, name: `District ${d.district}` }))} margin={{ left: 0, right: 8 }}>
              <CartesianGrid vertical={false} stroke={C.grid} />
              <XAxis dataKey="name" tick={axis} interval={0} angle={-35} textAnchor="end" height={56} />
              <YAxis tick={axis} width={36} />
              <Tooltip formatter={(v: number) => [`CHF ${chf2(v)}`, "Margin"]} />
              <Bar dataKey="x_max" fill={C.cst} radius={[2, 2, 0, 0]} onMouseEnter={(_, i) => setDistrict(R.districts[i]?.district ?? null)} onMouseLeave={() => setDistrict(null)} onClick={(_, i) => { const d = R.districts[i]; if (d) pickDistrict(d.district); }}>
                {R.districts.map(d => <Cell key={d.district} fill={district === d.district ? C.fg : C.cst} opacity={district === null || district === d.district ? 1 : 0.4} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-8 overflow-x-auto">
          <table className="w-full min-w-[560px] text-sm tabular-nums [&_th]:px-3 [&_td]:px-3 [&_th:first-child]:pl-0 [&_td:first-child]:pl-0">
            <thead className="text-left text-xs text-muted-foreground"><tr className="border-b">
              <th className="py-2 font-normal">District</th><th className="py-2 text-right font-normal">pallets/day</th><th className="py-2 text-right font-normal">truck CHF/pallet (EUP)</th><th className="py-2 text-right font-normal">CST CHF/pallet (EUP)</th><th className="py-2 text-right font-normal">Margin</th>
            </tr></thead>
            <tbody>{R.districts.map(d => (
              <tr key={d.district} className="border-b last:border-0">
                <td className="py-2"><Button variant="ghost" size="sm" onMouseEnter={() => setDistrict(d.district)} onMouseLeave={() => setDistrict(null)} onFocus={() => setDistrict(d.district)} onBlur={() => setDistrict(null)} onClick={() => pickDistrict(d.district)} aria-label={`District ${d.district} select`} className="px-0">District {d.district}</Button></td><td className="py-2 text-right">{num(d.eup_day, 1)}</td><td className="py-2 text-right">{chf2(d.road)}</td><td className="py-2 text-right">{chf2(d.cst)}</td><td className="py-2 text-right font-medium">{chf2(d.x_max)}</td>
              </tr>))}
            </tbody>
          </table>
        </div>
      </Section>
    </Page>
  );
}

function MainRun({ xMax, eupDay, days }: { xMax: number; eupDay: number; days: number }) {
  const [v, setV] = useState(40);
  const margin = xMax - v;
  const year = (margin * eupDay * days) / 1e6;
  return (
    <section className="border-t py-14 mt-14">
      <h2 className="text-xl font-semibold tracking-tight">What remains with a main haul of CHF {num(v)} per pallet?</h2>
      <div className="mt-8 max-w-xl rounded-lg border p-5">
        <div className="flex items-baseline justify-between">
          <label htmlFor="hauptlauf" className="text-sm font-medium">Main haul (assumption) CHF/pallet</label>
          <span className="text-sm tabular-nums">{v}</span>
        </div>
        <input id="hauptlauf" type="range" min={0} max={200} step={5} value={v} onChange={e => setV(Number(e.target.value))} className="mt-3 w-full accent-cst" />
        <div className={`mt-6 text-3xl font-medium tabular-nums ${margin >= 0 ? "text-cst-ink" : "text-truck-ink"}`}>CHF {num(margin)} per pallet</div>
        <p className="mt-1 text-sm text-muted-foreground">≈ CHF {num(Math.abs(year), 1)} million per year {margin >= 0 ? "savings" : "extra cost"} compared with the truck</p>
        <div className="relative mt-8 mb-6 h-1 rounded bg-border">
          <div className="absolute inset-y-0 left-0 rounded bg-foreground/60" style={{ width: `${(v / 200) * 100}%` }} />
          <div className="absolute -top-1.5 h-4 w-px bg-foreground" style={{ left: `${Math.min(100, (xMax / 200) * 100)}%` }} />
          <div className="absolute top-4 -translate-x-1/2 whitespace-nowrap text-xs text-muted-foreground tabular-nums" style={{ left: `${Math.min(100, (xMax / 200) * 100)}%` }}>Break-even CHF {num(xMax)}</div>
        </div>
      </div>
      <p className="mt-4 max-w-2xl text-xs text-muted-foreground">The main-haul cost is an assumption. CST has not yet quoted a price.</p>
    </section>
  );
}
