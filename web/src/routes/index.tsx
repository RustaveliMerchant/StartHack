import { createFileRoute, Link } from "@tanstack/react-router";
import { R, bestHubs, num, toMin } from "@/lib/results";
import cases from "@/data/cases.json";
import { CountNumber, RangePill } from "@/components/site/interactive";
import { Glossary } from "@/components/site/ui";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Zürich last-mile analysis" },
      { name: "description", content: "Cargo sous terrain brings pallets underground to Zürich. E-vans deliver from a hub in the city." },
      { property: "og:title", content: "Zürich last-mile analysis" },
      { property: "og:description", content: "Freight beneath the city. Electric last-mile delivery." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: Overview,
});

const K4 = R.scopes.kreis4, ZH = R.scopes.zuerich;
const KPIS = [
  { value: K4.kpi.x_max, prefix: 'CHF ', suffix: '', digits: 0, label: "Main-haul margin per pallet, District 4" },
  { value: ZH.kpi.x_max, prefix: 'CHF ', suffix: '', digits: 0, label: "Margin per pallet, all of Zürich" },
  { value: -ZH.benefit.heavy_trips, prefix: '', suffix: '', digits: 0, label: "heavy truck trips per day in Zürich" },
  { value: -(ZH.benefit.co2_kg_road - ZH.benefit.co2_kg_cst) / 1000, prefix: '', suffix: ' t', digits: 1, label: "CO₂e per day in Zürich" },
];
const F = K4.day.funicular;
const k4 = cases.kreis4;
const earlierMin = toMin(k4.truck.last) - toMin(k4.cst.last);
const { inner, edge } = bestHubs(ZH);

const STEPS = [
  ["Härkingen", "Goods are loaded into CST containers at the consolidation hub."],
  ["Funicular", `Underground, traffic-free, including at night (${F.start}–${F.end}).`],
  ["Hub Lagerstrasse", "In the heart of District 4. Transfer to e-vans."],
  ["Shops and restaurants", `Deliveries from ${k4.truck.dep}, finishing ${earlierMin} minutes earlier than the truck.`],
] as const;

const CARDS = [
  ["Small deliveries", "Shops and restaurants receive less than one pallet per stop. Consolidating at the hub saves trips."],
  ["A hub close to customers", `A city hub costs about CHF ${num((edge?.cst ?? 0) - (inner?.cst ?? 0))} less per pallet than one on the outskirts.`],
  ["Early delivery window", "Trucks over 3.5 t cannot drive before 05:00. CST is already in the city by then."],
] as const;

const MORE = [["/kosten", "Costs"], ["/hub", "Hub location"], ["/betrieb", "Operations & benefit"], ["/szenarien", "Scenarios"], ["/grossverteiler", "Retail chains"]] as const;

const btn = "inline-flex items-center rounded-md bg-primary px-5 py-2.5 text-sm font-medium text-background transition-opacity hover:opacity-85";

function Overview() {
  const { gebiet = "kreis4" } = Route.useSearch();
  const truck = K4.kpi.road, cst = K4.kpi.hub;
  return (
    <div className="mx-auto max-w-[1100px] px-6 pb-16">
      <section className="py-20 sm:py-28">
        <h1 className="max-w-3xl text-4xl font-semibold tracking-tight sm:text-5xl">Freight beneath the city. Electric last-mile delivery.</h1>
        <p className="mt-6 max-w-2xl text-lg text-muted-foreground">Cargo sous terrain brings pallets underground to Zürich. E-vans deliver from a hub in the city. We calculated when this costs less than direct truck delivery.</p>
        <Link to="/demo" search={{ gebiet }} className={`${btn} mt-8`}>View demo</Link>
        <div className="mt-10 flex flex-wrap gap-x-6 gap-y-2 text-sm text-muted-foreground">
          {MORE.map(([to, l]) => <Link key={to} to={to} search={{ gebiet }} className="hover:text-foreground">{l} →</Link>)}
        </div>
      </section>

      <section className="grid grid-cols-2 gap-x-6 gap-y-10 border-y py-10 lg:grid-cols-4">
        {KPIS.map(k => (
          <div key={k.label}>
            <div className="text-3xl font-medium tabular-nums sm:text-4xl"><CountNumber value={k.value} prefix={k.prefix} suffix={k.suffix} digits={k.digits} firstView /></div>
            <div className="mt-2 text-sm text-muted-foreground">{k.label}</div>
          </div>
        ))}
      </section>

      <div className="mt-4"><RangePill low={K4.routed.x_max} high={K4.kpi.x_max} overview /></div>
      <section className="py-20">
        <h2 className="text-2xl font-semibold tracking-tight">How it works</h2>
        <ol className="mt-10 flex flex-col gap-4 lg:flex-row lg:items-stretch">
          {STEPS.map(([t, d], i) => (
            <li key={t} className="flex flex-col gap-4 lg:flex-1 lg:flex-row lg:items-center">
              <div className="flex-1">
                <div className="text-xs tabular-nums text-cst-ink">{i + 1}</div>
                <div className="mt-1 font-medium">{t}</div>
                <p className="mt-1 text-sm text-muted-foreground">{d}</p>
              </div>
              {i < STEPS.length - 1 && <span aria-hidden className="text-muted-foreground"><span className="lg:hidden">↓</span><span className="hidden lg:inline">→</span></span>}
            </li>
          ))}
        </ol>
      </section>

      <section className="border-t py-20">
        <h2 className="text-2xl font-semibold tracking-tight">What does “Margin” mean?</h2>
        <p className="mt-4 max-w-2xl text-muted-foreground">The cost of the main haul in the Funicular is still unknown. We work backwards: this is the most it can cost per pallet without CST becoming more expensive than a direct truck. In District 4, that is CHF {num(K4.kpi.x_max)}.</p>
        <Glossary />
        <div className="mt-10 max-w-2xl space-y-5">
          <div>
            <div className="text-sm">Today’s truck: CHF {num(truck)} per pallet</div>
            <div className="mt-1.5 h-3 w-full rounded-sm bg-truck" />
          </div>
          <div>
            <div className="text-sm">CST excluding main haul: CHF {num(cst)} per pallet</div>
            <div className="mt-1.5 flex h-3 w-full items-center">
              <div className="h-full rounded-sm bg-cst" style={{ width: `${(cst / truck) * 100}%` }} />
              <div className="relative h-full flex-1 border-y border-r border-dashed border-muted-foreground/50" />
            </div>
            <div className="mt-1.5 flex"><div style={{ width: `${(cst / truck) * 100}%` }} /><div className="flex-1 text-center text-sm font-medium">Margin CHF {num(K4.kpi.x_max)}</div></div>
          </div>
        </div>
      </section>

      <section className="border-t py-20">
        <h2 className="text-2xl font-semibold tracking-tight">Why it works</h2>
        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {CARDS.map(([t, d]) => (
            <div key={t} className="rounded-lg border p-6">
              <div className="font-medium">{t}</div>
              <p className="mt-2 text-sm text-muted-foreground">{d}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="border-t pt-12 text-center text-xs text-muted-foreground">
        <p>START Hack 2026 · Full-cost model, rounded figures. The main haul is an assumption.</p>
        <Link to="/demo" search={{ gebiet }} className="mt-3 inline-block text-sm text-foreground underline underline-offset-4">View demo</Link>
      </section>
    </div>
  );
}
