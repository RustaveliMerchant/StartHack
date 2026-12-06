import { en } from "@/lib/english";
import { Link } from "@tanstack/react-router";
import type { ReactNode } from "react";
import { SCOPE_KEYS, R, type ScopeKey } from "@/lib/results";

export const pill = "whitespace-nowrap rounded px-3 py-1.5 text-sm transition-colors text-muted-foreground hover:text-foreground data-[status=active]:bg-primary data-[status=active]:text-primary-foreground";
const plain = "whitespace-nowrap rounded px-3 py-1.5 text-sm transition-colors";

export function Page({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mx-auto max-w-[1100px] px-6 pb-12">
      <h1 className="pt-14 text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h1>
      {children}
    </div>
  );
}

export function Section({ title, text, children, note }: { title: string; text?: string; children: ReactNode; note?: ReactNode }) {
  return (
    <section className="border-t py-14 first-of-type:border-t-0">
      <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
      {text && <p className="mt-2 max-w-2xl text-muted-foreground">{text}</p>}
      <div className="mt-8">{children}</div>
      {note && <p className="mt-4 max-w-2xl text-xs text-muted-foreground">{note}</p>}
    </section>
  );
}

export function KpiRow({ items }: { items: [string, string][] }) {
  return (
    <div className="mt-10 grid grid-cols-2 gap-x-6 gap-y-8 border-y py-8 md:grid-cols-3 lg:grid-cols-6">
      {items.map(([v, l]) => (
        <div key={l} className="min-w-0">
          <div className="text-2xl font-medium tabular-nums">{v}</div>
          <div className="mt-1 text-xs text-muted-foreground">{l}</div>
        </div>
      ))}
    </div>
  );
}

export function ScopeSwitch({ to, value, keys = SCOPE_KEYS }: { to: "/kosten" | "/hub" | "/betrieb" | "/szenarien" | "/routen"; value: ScopeKey; keys?: ScopeKey[] }) {
  return (
    <div className="mt-6 flex w-fit rounded-md border p-0.5" role="group" aria-label="Area">
      {keys.map(k => (
        <Link key={k} to={to} search={{ gebiet: k }} aria-current={k === value ? "true" : undefined} className={`${plain} ${k === value ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground"}`} activeProps={{}} inactiveProps={{}}>
          {k === "zuerich" ? "All of Zürich" : en(R.scopes[k].label)}
        </Link>
      ))}
    </div>
  );
}

export const Glossary = () => (
  <p className="mt-3 max-w-2xl text-xs text-muted-foreground">
    Margin = the most the main haul in the funicular may cost per pallet so that CST is not more expensive than today's direct truck. EUP = Euro pallet.
  </p>
);

export function Footer() {
  return (
    <footer className="mx-auto max-w-[1100px] px-6 pb-8 pt-4 text-xs text-muted-foreground">
      Model v{R.version} · Full costs using CST cost rates · Main haul is an assumption · START Hack 2026 team project · not an official Cargo sous terrain website
    </footer>
  );
}

export const C = { truck: "var(--truck)", cst: "var(--cst)", grid: "var(--border)", muted: "var(--muted-foreground)", fg: "var(--foreground)" };
export const axis = { fontSize: 12, fill: "var(--muted-foreground)" };
