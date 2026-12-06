import { en } from "@/lib/english";
import { ClientOnly, createFileRoute } from "@tanstack/react-router";
import { lazy, Suspense, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { bestHubs, chf2, num, scope } from "@/lib/results";
import { Button } from "@/components/ui/button";
import { C, Glossary, Page, Section, axis } from "@/components/site/ui";

const HubMap = lazy(() => import("@/components/HubMap"));

export const Route = createFileRoute("/hub")({
  head: () => ({ meta: [{ title: "Hub location · CST Zürich" }, { name: "description", content: "Comparing distribution hub locations in Zürich." }, { property: "og:title", content: "Hub location · CST Zürich" }, { property: "og:description", content: "Comparing distribution hub locations in Zürich." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" }] }),
  component: Hub,
});

function Hub() {
  const { gebiet = "kreis4" } = Route.useSearch();
  const s = scope(gebiet);
  const ranked = [...s.hubs].sort((a, b) => a.cst - b.cst).map(h => ({
    ...h, label: `${en(h.name)}${h.in_ring ? "" : " *"}`,
    info: `${chf2(h.cst)} · Margin CHF ${num(h.x_max, 1)} · ${num(h.ev_km_day, 1)} km/day`,
  }));
  const { inner, edge } = bestHubs(s);
  const [selection, setSelection] = useState<{ area: string; name: string } | null>(null);
  const selected = ranked.find(h => h.name === (selection?.area === gebiet ? selection.name : s.hub.name)) ?? ranked[0];
  const pick = (name: string) => setSelection({ area: gebiet, name });
  return (
    <Page title="Where should the hub be?">
      {inner && edge && (
        <p className="mt-8 max-w-2xl text-lg">
          The best city hub ({en(inner.name)}) costs CHF {chf2(inner.cst)} per pallet. The best hub on the outskirts ({en(edge.name)}) costs CHF {chf2(edge.cst)}: CHF {chf2(edge.cst - inner.cst)} more per pallet.
        </p>
      )}

      <Section title="Possible locations" text="Teal: city hubs. Warm coral: outskirts. Anthracite: selected hub. Grey dots: customers.">
        <div className="h-[460px] overflow-hidden rounded-lg border">
          <ClientOnly fallback={<div className="h-full bg-muted" />}>
            <Suspense fallback={<div className="h-full bg-muted" />}><HubMap key={gebiet} s={s} selected={selected?.name ?? s.hub.name} onSelect={pick} /></Suspense>
          </ClientOnly>
        </div>
        {selected && <div className="mt-6 rounded-lg border p-5" aria-live="polite">
          <h3 className="font-medium">{en(selected.name)}</h3>
          <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4 text-sm tabular-nums">
            <div><span className="text-muted-foreground">CHF/pallet (EUP)</span><p>{chf2(selected.cst)}</p></div>
            <div><span className="text-muted-foreground">Margin CHF</span><p>{chf2(selected.x_max)}</p></div>
            <div><span className="text-muted-foreground">e-van km/day</span><p>{num(selected.ev_km_day, 1)}</p></div>
            <div><p>{selected.inner_city ? 'City' : 'Outskirts'}</p><p>Within ring: {selected.in_ring ? 'yes' : 'no'}</p></div>
          </div>
          <p className="mt-4 text-sm text-muted-foreground">+CHF {chf2(selected.cst - (ranked[0]?.cst ?? selected.cst))} per pallet compared with the best hub ({en(ranked[0]?.name ?? "")}).</p>
        </div>}
      </Section>

      <Section title="Ranked by cost" text="CST costs per pallet excluding the main haul, with Margin and e-van km per day." note="* outside the 45–55 km ring from Härkingen">
        <div style={{ height: ranked.length * 44 + 30 }}>
          <ResponsiveContainer>
            <BarChart data={ranked} layout="vertical" margin={{ left: 0, right: 16 }}>
              <CartesianGrid horizontal={false} stroke={C.grid} />
              <XAxis type="number" tick={axis} />
              <YAxis type="category" dataKey="label" tick={{ ...axis, width: 110 }} width={120} />
              <Tooltip contentStyle={{ maxWidth: 240, whiteSpace: 'normal' }} formatter={(v: number) => [`CHF ${chf2(v)}`, "CST per pallet (EUP)"]} />
              <Bar onClick={(_, i) => { const h = ranked[i]; if (h) pick(h.name); }} dataKey="cst" barSize={14} radius={[0, 2, 2, 0]}>
                {ranked.map(h => <Cell key={h.name} fill={h.name === selected?.name ? C.fg : h.inner_city ? C.cst : C.truck} opacity={h.name === selected?.name ? 1 : 0.6} />)}

              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-6 divide-y">
          {ranked.map(h => <Button key={h.name} variant="ghost" aria-pressed={h.name === selected?.name} onClick={() => pick(h.name)} className={`flex h-auto w-full flex-wrap justify-between gap-2 py-3 text-left whitespace-normal ${h.name === selected?.name ? 'bg-muted' : ''}`}><span>{h.label}</span><span className="text-xs tabular-nums text-muted-foreground">CHF {chf2(h.cst)} · Margin CHF {chf2(h.x_max)} · {num(h.ev_km_day, 1)} km/day</span></Button>)}
        </div>
        <Glossary />
      </Section>
    </Page>
  );
}
