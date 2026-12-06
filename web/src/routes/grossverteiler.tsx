import { en } from "@/lib/english";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { Segments } from "@/components/site/interactive";
import { R, chf0, chf2, num } from "@/lib/results";
import { Glossary, KpiRow, Page, Section } from "@/components/site/ui";

export const Route = createFileRoute("/grossverteiler")({
  head: () => ({ meta: [{ title: "Retail chains · CST Zürich" }, { name: "description", content: "Retail chains as a source of volume for the Funicular." }, { property: "og:title", content: "Retail chains · CST Zürich" }, { property: "og:description", content: "Retail chains as a source of volume for the Funicular." }, { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" }] }),
  component: Gross,
});

function Gross() {
  const r = R.retail;
  const [limitIndex, setLimitIndex] = useState(0);
  const selected = r.limits[limitIndex];
  return (
    <Page title="Retail chains: volume for the Funicular">
      <KpiRow items={[
        [num(r.stores), "Stores"],
        [num(r.eup_day), "Pallets per day"],
        [`${chf0(r.road)} / ${num(r.cst)}`, "truck vs CST per pallet (EUP)"],
        [chf0(r.x_max), "Margin per pallet (EUP)"],
        [chf0(r.budget_day), "Daily margin"],
        [`${num(r.co2_kg_road / 1000, 1)} → ${num(r.co2_kg_cst / 1000, 1)} t`, "CO₂ per day today → CST"],
      ]} />
      <Glossary />
      <Section title="Limited hub space" text="When each hub has a space limit, more hubs are needed and the margin falls."
        note="Demand estimated top-down (population × kg per person × market share). An estimate, not a customer commitment.">
        <Segments label="Maximum hub area" options={r.limits.map(l => l.max_area_m2 === 0 ? 'unlimited' : `${num(l.max_area_m2)} m²`)} value={limitIndex} onChange={setLimitIndex} />
        {selected && <div className="my-6 min-h-24" aria-live="polite"><div className="text-3xl font-medium text-cst-ink tabular-nums">CHF {num(selected.x_max)} <span className="text-sm">Margin per pallet (EUP)</span></div><p className="mt-2 text-sm">{num(selected.hubs.length)} {selected.hubs.length === 1 ? 'Hub' : 'Hubs'} · {selected.hubs.map(en).join(', ')}</p></div>}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[520px] text-sm [&_th]:px-3 [&_td]:px-3 [&_th:first-child]:pl-0 [&_td:first-child]:pl-0">
            <thead className="text-left text-xs text-muted-foreground"><tr className="border-b">
              <th className="py-2 font-normal">Max. area per hub</th><th className="py-2 font-normal">Hubs</th><th className="py-2 text-right font-normal">Margin</th>
            </tr></thead>
            <tbody>{r.limits.map(l => (
              <tr key={l.max_area_m2} className={`border-b align-top last:border-0 ${l === selected ? "bg-muted" : ""}`}>
                <td className="py-2 tabular-nums">{l.max_area_m2 === 0 ? "unlimited" : `${num(l.max_area_m2)} m²`}</td>
                <td className="py-2">{l.hubs.map(en).join(", ")}</td>
                <td className="py-2 text-right font-medium tabular-nums">{chf2(l.x_max)}</td>
              </tr>))}
            </tbody>
          </table>
        </div>
      </Section>
    </Page>
  );
}
