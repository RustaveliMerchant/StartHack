"""Build the pitch charts, the numbers file and the overview page from the model.

    pip install -r pitch/requirements.txt
    python -m pitch.build_pitch

Outputs (all regenerated, never edited by hand):
    pitch/img/*.png        charts for slides
    pitch/kennzahlen.json  every number used in the charts
    pitch/KENNZAHLEN.md    the same numbers as tables
    pitch/index.html       overview page with all charts
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from . import analysis as A  # noqa: E402

OUT = Path(__file__).resolve().parent
IMG = OUT / "img"

# ---------------------------------------------------------------- look
# Colours from CST_PowerPoint_Template.pptx
NAVY, INK, MUTED, GRID = "#292D2E", "#292D2E", "#616969", "#DDE5E3"
PRO, CON, CST, ROAD, GOLD = "#38B7A5", "#A64C38", "#227C70", "#E5826C", "#E5826C"
LIGHT, TINT, PAPER = "#DDE5E3", "#EAF7F4", "#FAFCFB"
SCALE_COLORS = {"Kreis 7": "#227C70", "Ganz Zürich": "#E5826C"}

plt.rcParams.update({
    "font.family": ["Arial", "Liberation Sans", "DejaVu Sans"], "font.size": 11, "axes.edgecolor": GRID, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": INK, "axes.titleweight": "bold", "axes.titlesize": 15,
    "axes.titlecolor": NAVY, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.facecolor": "white", "savefig.dpi": 200, "savefig.bbox": "tight",
})


EN = {
    "Kreis 7": "District 7", "Ganz Zürich": "All of Zurich",
    "+ Lieferfenster bis 06:30": "+ delivery window until 06:30",
    "+ Mobility Pricing Diesel-LKW": "+ mobility pricing diesel trucks",
    "+ weniger Parkraum für LKW": "+ less parking for trucks",
    "3. Umschlag am Hub": "3rd handling at the hub",
    "Alle Empfänger akzeptieren ein gemeinsames Fenster": "All receivers accept one shared window",
    "Auslastung LKW (geteilte Anfahrt)": "Truck load factor (shared approach)",
    "Beladen am Hub": "Loading at the hub",
    "Bündelung aus": "Bundling off",
    "DH: CST-Behälter entladen": "Unloading CST containers",
    "DH: Kommissionieren und letzte Meile beladen": "Picking",
    "Dienstleistungen für Gemeinden": "Services for municipalities",
    "Diesel-Lieferwagen statt E-Lieferwagen": "Diesel van instead of e-van",
    "Doppelkunden (beide Grosshändler)": "Shared customers (both wholesalers)",
    "E-Cargo-Bike statt E-Lieferwagen": "E-cargo bike instead of e-van",
    "E-LKW 18 t statt E-Lieferwagen": "18 t e-truck instead of e-van",
    "Emissionsfreie Lieferung": "Zero-emission delivery",
    "Enge Zeitfenster": "Narrow time windows",
    "Fläche je Palette": "Area per pallet",
    "Frühfenster ab 04:00 für leise E-Fahrzeuge": "Early window from 04:00 for quiet EVs",
    "Gesetzliche Pausen aus": "Statutory breaks off",
    "Heute (Startwerte)": "Today (base case)",
    "Hubfläche": "Hub area",
    "Hubmiete (Spanne)": "Hub rent (range)",
    "Kapazität E-Lieferwagen": "E-van capacity",
    "Keine Doppelkunden (Überlappung 0 %)": "No shared customers (0 % overlap)",
    "LKW fährt nur für das Gebiet (keine geteilte Anfahrt)": "Truck serves only this area (no shared approach)",
    "Ladezonen für E-Lieferwagen": "Loading zones for e-vans",
    "Leergut- und Ladungsträgermanagement": "Empties and load carrier management",
    "Letzte Meile: Fahrt & Stunden": "Last mile",
    "Lieferfenster Innenstadt bis 06:30 (früher Schluss)": "City delivery window until 06:30 (earlier end)",
    "Lohn Hubpersonal": "Hub staff wages",
    "Marktpreise statt Vollkosten": "Market prices instead of full costs",
    "Mehr Stau auf der Zufahrt (+30 %)": "More congestion on the approach (+30 %)",
    "Mobility Pricing / höhere LSVA: Diesel-LKW +20 % je km": "Mobility pricing / higher HVF: diesel trucks +20 % per km",
    "Nacht-/Frühlieferung (vor 07:00)": "Night/early delivery (before 07:00)",
    "Neubau statt Miete": "New build instead of rent",
    "Off-Hours-Zuschlag DH-Personal": "Off-hours surcharge hub staff",
    "Paletten je Laden": "Pallets per shop",
    "Paletten je Restaurant": "Pallets per restaurant",
    "Parkplatzsuche LKW (+3 min je Stopp)": "Truck parking search (+3 min per stop)",
    "Pufferzeit im Hub": "Buffer time at the hub",
    "Reservierte Ladezonen für E-Lieferwagen (Stopp −3 min)": "Reserved loading zones for e-vans (stop −3 min)",
    "Retouren": "Returns",
    "Risiko: Nachtfahrverbot gelockert, LKW fährt ab 04:00": "Risk: night ban relaxed, trucks run from 04:00",
    "Stadt stellt Hubfläche günstig bereit (Miete am unteren Rand)": "City provides cheap hub area (rent at low end)",
    "Stadttempo LKW": "Truck city speed",
    "Stadttempo letzte Meile": "Last-mile city speed",
    "Stau Zufahrt": "Congestion on the approach",
    "Stoppzeit LKW": "Truck stop time",
    "Stoppzeit letzte Meile": "Last-mile stop time",
    "Strasse bündelt ebenfalls (Kooperation der Grosshändler)": "Road bundles too (wholesalers cooperate)",
    "Teilnahme Läden": "Shop participation",
    "Teilnahme Restaurants": "Restaurant participation",
    "Tempo LKW Autobahn": "Truck motorway speed",
    "Umschlagkosten (Spanne)": "Handling costs (range)",
    "Umwegfaktor Strasse": "Road detour factor",
    "Vermietung von Hubflächen": "Hub space rental",
    "Verzicht auf Lager in der Stadt": "No storage in the city",
    "Zufahrtsverbot > 3,5 t im Quartier (LKW muss Lieferwagen nehmen)": "Access ban > 3.5 t in the quarter (truck must use vans)",
}


def en(text: str) -> str:
    """English label for a chart; model labels and scale names stay German in the data."""
    if text.endswith(" +20 %"):
        return en(text[:-6]) + " +20 %"
    return EN.get(text, text).replace("Kreis ", "District ")


def chf(v, d=2):
    return "—" if v is None else f"{v:,.{d}f}".replace(",", "'")


def subtitle(fig, text):
    fig.text(0.01, 0.005, text, color=MUTED, fontsize=8.5, ha="left", va="bottom")


def save(fig, name):
    IMG.mkdir(exist_ok=True)
    fig.savefig(IMG / name)
    plt.close(fig)
    return f"img/{name}"


def delta(x, base):
    return None if x is None or base is None else x - base


# ---------------------------------------------------------------- charts
def chart_kpis(k: dict) -> str:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4))
    fig.subplots_adjust(left=0.01, right=0.99, wspace=0.04, top=0.88, bottom=0.06)
    for ax, (name, kp) in zip(axes, k.items()):
        ax.axis("off")
        ax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0.0,rounding_size=0.04",
                                    transform=ax.transAxes, color=NAVY))
        ax.text(0.05, 0.88, en(name).upper(), color=PRO, fontsize=12, weight="bold", transform=ax.transAxes)
        ax.text(0.05, 0.6, f"{chf(kp['x_max'], 0)}", color="white", fontsize=54, weight="bold",
                transform=ax.transAxes)
        ax.text(0.05, 0.5, "CHF/EUP margin for the main run", color=LIGHT, fontsize=11,
                transform=ax.transAxes)
        tiles = [
            (f"{chf(kp['x_total'], 0)}", "CHF/EUP incl. surcharges and extra revenue"),
            (f"{chf(kp['x_per_year'] / 1e6, 1)} M", "CHF/year budget for the main run"),
            (f"−{kp['heavy_road_tours']}", "heavy truck trips per day"),
            (f"−{chf((kp['road_co2'] - kp['hub_co2']) / 1000, 1)} t", "CO₂e per day (operations)"),
        ]
        for i, (big, small) in enumerate(tiles):
            x, y = 0.05 + (i % 2) * 0.47, 0.3 - (i // 2) * 0.18
            ax.text(x, y, big, color=GOLD, fontsize=18, weight="bold", transform=ax.transAxes)
            ax.text(x, y - 0.055, small, color=LIGHT, fontsize=9, transform=ax.transAxes)
    fig.suptitle("How much may the main run cost for CST to beat the truck?",
                 color=NAVY, fontsize=16, weight="bold", x=0.5, ha="center")
    subtitle(fig, f"Härkingen → distribution hub, full costs, base case. EUP/day: District 7 "
                  f"{chf(k['Kreis 7']['eup_day'], 1)}, all of Zurich {chf(k['Ganz Zürich']['eup_day'], 1)}.")
    return save(fig, "01_kpis.png")


def chart_waterfall(name: str, kp: dict) -> str:
    hub = kp["hub_items"]
    steps = [("Road today", kp["road"], "abs")]
    for item, v in sorted(hub.items(), key=lambda kv: -kv[1]):
        if v > 0.01:
            steps.append((en(item), -v, "rel"))
    steps.append(("Margin", kp["x_max"], "total"))
    steps += [("+ Willingness\nto pay", kp["wtp"], "rel"), ("+ Extra\nrevenue", kp["extras"], "rel"),
              ("Total", kp["x_total"], "total")]
    fig, ax = plt.subplots(figsize=(13, 5.6))
    level = 0.0
    for i, (lab, v, kind) in enumerate(steps):
        if kind in ("abs", "total"):
            bottom, height, color = 0, v, ROAD if kind == "abs" else (NAVY if lab == "Margin" else CST)
            level = v
        else:
            bottom, height = (level + v, -v) if v < 0 else (level, v)
            color = CON if v < 0 else PRO
            level += v
        ax.bar(i, height, bottom=bottom, color=color, width=0.62, zorder=3)
        txt = chf(v, 1) if kind != "rel" else (f"−{chf(-v, 1)}" if v < 0 else f"+{chf(v, 1)}")
        ax.text(i, bottom + height + 2, txt, ha="center", va="bottom", fontsize=10, weight="bold", color=INK)
    ax.set_xticks(range(len(steps)), [s[0] if "\n" in s[0] else textwrap.fill(s[0], 13) for s in steps], fontsize=9)
    ax.set_ylabel("CHF per EUP")
    ax.set_title(f"{en(name)}: where the margin comes from", loc="center")
    ax.grid(axis="x", visible=False)
    fig.subplots_adjust(bottom=0.2)
    subtitle(fig, "Road cost today minus every cost item of the CST chain (without main run) = margin. "
                  "Plus surcharges from willingness to pay and extra revenue (returns, empties, space).")
    return save(fig, f"02_wasserfall_{'kreis7' if name == 'Kreis 7' else 'zuerich'}.png")


def chart_pros_cons(findings: list[dict]) -> str:
    bad = [f for f in findings if f["d_k4"] is None]
    rows = sorted((f for f in findings if f["d_k4"] is not None and abs(f["d_k4"]) >= 0.5), key=lambda f: f["d_k4"])
    rows = bad + rows
    fig, ax = plt.subplots(figsize=(13, 0.42 * len(rows) + 1.6))
    y = range(len(rows))
    ax.barh(y, [f["d_k4"] or 0 for f in rows], color=[PRO if (f["d_k4"] or 0) > 0 else CON for f in rows], height=0.62, zorder=3,
            label=en("Kreis 7"))
    ax.scatter([f["d_zh"] for f in rows], y, marker="D", s=26, color=SCALE_COLORS["Ganz Zürich"], zorder=4,
               label=en("Ganz Zürich"))
    ax.set_yticks(list(y), [en(f["label"]) for f in rows], fontsize=9.5)
    ax.axvline(0, color=INK, lw=1)
    for i, f in enumerate(rows):
        if f["d_k4"] is None:
            ax.text(-2.5, i, f"{en(list(SCALE_COLORS)[0])} cannot deliver", va="center", ha="right", fontsize=8.5,
                    color=CON, weight="bold")
            continue
        pos = f["d_k4"] > 0
        edge = max(f["d_k4"], f["d_zh"] or 0) if pos else min(f["d_k4"], f["d_zh"] or 0)
        ax.text(edge + (2.5 if pos else -2.5), i, f"{f['d_k4']:+.1f}", va="center",
                ha="left" if pos else "right", fontsize=8.5, color=INK)
    ax.set_xlabel("Change in margin, CHF/EUP (bars: District 7, diamonds: all of Zurich)")
    ax.set_title("Pros and cons: what widens ▶ or narrows ◀ the room for CST", loc="center")
    ax.legend(loc="lower right", frameon=False)
    ax.grid(axis="y", visible=False)
    subtitle(fig, "Each row changes one assumption against the base case (numbers: +20 %, otherwise as described).")
    return save(fig, "03_pro_contra.png")


def chart_tornado(name: str, rows: list[dict]) -> str:
    rows = [r for r in rows if r["low"] is not None and r["high"] is not None]
    rows.sort(key=lambda r: abs(r["high"] - r["low"]))
    base = rows[0]["base"]
    fig, ax = plt.subplots(figsize=(12, 0.4 * len(rows) + 1.6))
    for i, r in enumerate(rows):
        lo, hi = r["low"] - base, r["high"] - base
        ax.barh(i, lo, color=CON if lo < 0 else PRO, alpha=0.55, height=0.6, zorder=3)
        ax.barh(i, hi, color=PRO if hi > 0 else CON, height=0.6, zorder=3)
    ax.set_yticks(range(len(rows)), [en(r["label"]) for r in rows], fontsize=9.5)
    ax.axvline(0, color=INK, lw=1)
    ax.set_xlabel(f"Change in margin, CHF/EUP (base {chf(base, 1)})")
    ax.set_title(f"{en(name)}: impact of the variables (−20 % light · +20 % strong)", loc="center")
    ax.grid(axis="y", visible=False)
    subtitle(fig, "One variable at a time, everything else at base case. Green = more room for CST.")
    return save(fig, f"04_impact_{'kreis7' if name == 'Kreis 7' else 'zuerich'}.png")


def chart_scale_compare(k: dict) -> str:
    fig, ax = plt.subplots(figsize=(11, 5))
    groups = [("Road", "road", ROAD), ("CST chain\n(without main run)", "hub", CST), ("Margin", "x_max", NAVY),
              ("Margin incl.\nextra revenue", "x_total", PRO)]
    w = 0.36
    for j, (scale, kp) in enumerate(k.items()):
        for i, (_, key, _) in enumerate(groups):
            v = kp[key]
            ax.bar(i + (j - 0.5) * w, v, w * 0.95, color=SCALE_COLORS[scale], alpha=1 if j else 0.85, zorder=3,
                   label=en(scale) if i == 0 else None)
            ax.text(i + (j - 0.5) * w, v + 2, chf(v, 0), ha="center", fontsize=9.5, weight="bold", color=INK)
    ax.set_xticks(range(len(groups)), [g[0] for g in groups])
    ax.set_ylabel("CHF per EUP")
    ax.set_title("Economies of scale: District 7 vs. all of Zurich", loc="center")
    ax.legend(frameon=False)
    ax.grid(axis="x", visible=False)
    a, b = k["Kreis 7"], k["Ganz Zürich"]
    subtitle(fig, f"All of Zurich: {chf(b['eup_day'], 0)} instead of {chf(a['eup_day'], 0)} EUP/day, "
                  f"{b['customers']} instead of {a['customers']} customers. The truck gets more expensive per EUP "
                  "(more area, more city driving), the CST chain stays almost the same.")
    return save(fig, "05_kreis7_vs_zuerich.png")


def chart_districts(rows: list[dict], whole: dict) -> str:
    rows = sorted(rows, key=lambda r: -(r["x_max"] or 0))
    fig, ax = plt.subplots(figsize=(12, 5))
    xs = range(len(rows))
    ax.bar(xs, [r["x_max"] or 0 for r in rows], color=MUTED, zorder=3)
    for i, r in enumerate(rows):
        ax.text(i, (r["x_max"] or 0) + 2, chf(r["x_max"], 0), ha="center", fontsize=9, color=INK)
    ax.axhline(whole["x_max"], color=SCALE_COLORS["Ganz Zürich"], lw=2.2, ls="--")
    ax.text(len(rows) - 0.5, whole["x_max"] + 3, f"all of Zurich {chf(whole['x_max'], 0)}", ha="right",
            color=SCALE_COLORS["Ganz Zürich"], weight="bold")
    ax.set_xticks(list(xs), [f"District {r['district']}" for r in rows], rotation=0, fontsize=9)
    ax.set_ylabel("Margin CHF/EUP")
    ax.set_title("Margin for every district in Zurich", loc="center")
    ax.grid(axis="x", visible=False)
    subtitle(fig, "Each district with its own optimal distribution hub on the ring.")
    return save(fig, "06_kreise.png")


def chart_volume(curves: dict) -> str:
    fig, ax = plt.subplots(figsize=(11, 5))
    for scale, rows in curves.items():
        ax.plot([r["share"] for r in rows], [r["x_max"] for r in rows], "o-", lw=2.6, color=SCALE_COLORS[scale],
                label=en(scale), zorder=3)
    ax.set_xlabel("Participation of shops and restaurants (%)")
    ax.set_ylabel("Margin CHF/EUP")
    ax.set_title("More customers in the same area: how the margin changes", loc="center")
    ax.legend(frameon=False)
    subtitle(fig, "More participation = denser tours for both chains. The advantage grows mainly with area.")
    return save(fig, "07_volumen.png")


def chart_shippers(curves: dict) -> str:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, (scale, rows) in zip(axes, curves.items()):
        n = [r["n"] for r in rows]
        ax.plot(n, [r["x_separate"] for r in rows], "o-", lw=2.8, color=PRO, label="Road runs separately (today)")
        ax.plot(n, [r["x_pooled"] for r in rows], "o--", lw=2.2, color=CON, label="Road bundles too")
        ax.fill_between(n, [r["x_pooled"] for r in rows], [r["x_separate"] for r in rows], color=PRO, alpha=0.08)
        ax.set_title(en(scale), loc="center")
        ax.set_xlabel("Shippers on the same addresses")
        ax.set_xticks(n)
    axes[0].set_ylabel("Margin CHF/EUP")
    axes[0].legend(frameon=False, loc="center right")
    fig.suptitle("Bundling is the biggest lever, but only as long as wholesalers drive separately today",
                 color=NAVY, fontsize=15, weight="bold", x=0.5, ha="center")
    subtitle(fig, "Each additional shipper brings the same volume to the same addresses (cst/bundling.py).")
    return save(fig, "08_versender.png")


def chart_policy(rows: dict) -> str:
    k4, zh = rows["Kreis 7"], rows["Ganz Zürich"]
    order = sorted(range(len(k4)), key=lambda i: delta(k4[i]["x"], k4[i]["base"]) or 0)
    fig, ax = plt.subplots(figsize=(13, 0.62 * len(order) + 1.6))
    w = 0.38
    for j, (scale, data) in enumerate((("Kreis 7", k4), ("Ganz Zürich", zh))):
        vals = [delta(data[i]["x"], data[i]["base"]) for i in order]
        ys = [y + (0.5 - j) * w for y in range(len(order))]
        ax.barh(ys, [v or 0 for v in vals], w * 0.95, color=SCALE_COLORS[scale], zorder=3, label=en(scale))
        for y, v in zip(ys, vals):
            ax.text((v or 0) + (2 if (v or 0) >= 0 else -2), y, "cannot deliver" if v is None else ("±0" if abs(v) < 0.5 else f"{v:+.0f}"),
                    va="center", ha="left" if (v or 0) >= 0 else "right", fontsize=8.5, color=INK)
    ax.set_yticks(range(len(order)), [en(k4[i]["label"]) for i in order], fontsize=9.5)
    ax.axvline(0, color=INK, lw=1)
    ax.set_xlabel("Change in margin, CHF/EUP")
    ax.set_title("City policy as a lever: regulations and their effect on the margin", loc="center")
    ax.legend(frameon=False, loc="lower right")
    ax.grid(axis="y", visible=False)
    subtitle(fig, "Each measure on its own against the base case. Effects beyond ±50 are threshold effects "
                  "(time window tips over) and should be read as orders of magnitude.")
    return save(fig, "09_politik.png")


def chart_package(rows: dict) -> str:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, (scale, data) in zip(axes, rows.items()):
        xs = range(len(data))
        vals = [r["x"] or 0 for r in data]
        ax.bar(xs, vals, color=[NAVY] + [PRO] * (len(data) - 1), zorder=3, width=0.65)
        for i, (r, v) in enumerate(zip(data, vals)):
            if r["x"] is None:
                ax.text(i, 8, "cannot\ndeliver", ha="center", va="bottom", weight="bold", color=CON, fontsize=9)
            else:
                ax.text(i, v + 3, chf(v, 0), ha="center", weight="bold", color=INK)
        ax.set_xticks(list(xs), [textwrap.fill(en(r["label"]), 14) for r in data], fontsize=8.5)
        ax.set_title(en(scale), loc="center")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Margin CHF/EUP")
    fig.suptitle("Combining levers: the city's policy package step by step",
                 color=NAVY, fontsize=15, weight="bold", x=0.5, ha="center")
    fig.subplots_adjust(bottom=0.24)
    subtitle(fig, "Cumulative from left to right. The delivery window until 06:30 is a threshold effect.")
    return save(fig, "10_massnahmenpaket.png")


def chart_levers(el: dict) -> str:
    """Which levers to push: effect of +20 % in the favourable direction, ranked."""
    rows = []
    for (key, label), r4, rz in zip(A.ELASTIC, el["Kreis 7"], el["Ganz Zürich"]):
        best4 = max((r4["high"] or r4["base"]) - r4["base"], (r4["low"] or r4["base"]) - r4["base"])
        bestz = max((rz["high"] or rz["base"]) - rz["base"], (rz["low"] or rz["base"]) - rz["base"])
        up4 = (r4["high"] or 0) - r4["base"] >= (r4["low"] or 0) - r4["base"]
        rows.append((label, best4, bestz, "increase" if up4 else "decrease"))
    rows = [r for r in rows if max(r[1], r[2]) > 0.3]
    rows.sort(key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(12, 0.45 * len(rows) + 1.6))
    y = range(len(rows))
    ax.barh([i + 0.2 for i in y], [r[1] for r in rows], 0.38, color=SCALE_COLORS["Kreis 7"], label=en("Kreis 7"), zorder=3)
    ax.barh([i - 0.2 for i in y], [r[2] for r in rows], 0.38, color=SCALE_COLORS["Ganz Zürich"], label=en("Ganz Zürich"),
            zorder=3)
    ax.set_yticks(list(y), [f"{en(r[0])}  ({r[3]})" for r in rows], fontsize=9.5)
    ax.set_xlabel("Margin gain for a 20 % move in the favourable direction (CHF/EUP)")
    ax.set_title("What to maximise? Levers ranked by effect", loc="center")
    ax.legend(frameon=False, loc="lower right")
    ax.grid(axis="y", visible=False)
    subtitle(fig, "Favourable direction in brackets. Big levers on the road side are context (congestion, truck stop time), "
                  "on the CST side they can be steered (stop time, loading, vehicle).")
    return save(fig, "11_hebel.png")


def chart_retail_volume(rt: dict, small: dict) -> str:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), gridspec_kw={"width_ratios": [1.1, 1]})
    chains = sorted(rt["chains"].items(), key=lambda kv: -kv[1]["eup"])
    bottom = 0.0
    palette = ["#227C70", "#E5826C", "#A64C38", "#38B7A5", "#292D2E", "#616969", "#8FD3C8", "#F0B2A4", "#B9C4C1"]
    ax1.bar(0, small["eup_day"], 0.6, color=SCALE_COLORS["Ganz Zürich"], zorder=3)
    ax1.text(0, small["eup_day"] + 40, f"{chf(small['eup_day'], 0)}", ha="center", weight="bold", color=INK)
    for i, (name, c) in enumerate(chains):
        ax1.bar(1, c["eup"], 0.6, bottom=bottom, color=palette[i % len(palette)], zorder=3,
                label=f"{name} ({c['stores']} store{'s' if c['stores'] > 1 else ''})")
        bottom += c["eup"]
    ax1.text(1, bottom + 40, f"{chf(bottom, 0)}", ha="center", weight="bold", color=INK)
    ax1.set_xticks([0, 1], ["Small customers\n(shops, restaurants)", "Retail chains\n(stores)"])
    ax1.set_ylabel("EUP per delivery day")
    ax1.set_ylim(0, bottom * 1.15)
    ax1.set_title(f"× {rt['eup_day'] / small['eup_day']:.0f} more pallets", loc="center")
    ax1.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax1.grid(axis="x", visible=False)
    labels = ["Margin\nCHF/EUP", "Main-run budget\nk CHF/day"]
    sv = [small["x_max"], small["x_max"] * small["eup_day"] / 1000]
    rv = [rt["x_max"], rt["budget_day"] / 1000]
    w = 0.36
    for i in range(2):
        ax2.bar(i - w / 2, sv[i], w * 0.95, color=SCALE_COLORS["Ganz Zürich"], zorder=3,
                label="Small customers" if i == 0 else None)
        ax2.bar(i + w / 2, rv[i], w * 0.95, color=CST, zorder=3, label="Retail chains" if i == 0 else None)
        ax2.text(i - w / 2, sv[i] + 1.5, chf(sv[i], 0), ha="center", fontsize=10, weight="bold", color=INK)
        ax2.text(i + w / 2, rv[i] + 1.5, chf(rv[i], 0), ha="center", fontsize=10, weight="bold", color=INK)
    ax2.set_xticks([0, 1], labels)
    ax2.set_title("Low margin per pallet, largest budget", loc="center")
    ax2.legend(frameon=False)
    ax2.grid(axis="x", visible=False)
    fig.suptitle("New customer group: retail chains (Coop, Migros, Denner, Aldi, Lidl …)", color=NAVY,
                 fontsize=15, weight="bold", x=0.5, ha="center")
    r = rt["inputs"]
    fig.subplots_adjust(bottom=0.2)
    subtitle(fig, f"Demand = {chf(r['population'], 0)} residents × {1 + r['present_extra'] / 100:.2f} × "
                  f"{r['kg_person_day']:.1f} kg/day × {r['chain_share']:.0f} % ÷ {r['kg_per_eup']:.0f} kg/EUP × "
                  f"7/{r['delivery_days']:.0f}. Stores: OpenStreetMap. Road baseline 18 t truck, all of Zurich, base case.")
    return save(fig, "12_grossverteiler_volumen.png")


def chart_retail_hubs(rt: dict) -> str:
    from cst.geo import ZURICH_DISTRICTS, district_boundary

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6), gridspec_kw={"width_ratios": [1.15, 1]})
    for d in ZURICH_DISTRICTS:
        b = district_boundary(d)
        for ring in (b if isinstance(b[0][0], (list, tuple)) else [b]):
            ax1.plot([q[1] for q in ring], [q[0] for q in ring], color="#B9C4C1", lw=0.8, zorder=1)
    hub_names = [h[2] for h in rt["hub_points"]]
    colors = dict(zip(hub_names, (CST, ROAD, PRO, CON)))
    for lon, lat, e, hub in rt["points"]:
        ax1.scatter(lon, lat, s=8 + 9 * e, color=colors[hub], alpha=0.55, edgecolor="white", lw=0.4, zorder=3)
    for lon, lat, name, e in rt["hub_points"]:
        ax1.scatter(lon, lat, s=260, marker="s", color=NAVY, zorder=4)
        ax1.annotate(f"{en(name)}\n{chf(e, 0)} EUP/day", (lon, lat), xytext=(8, -26), textcoords="offset points",
                     fontsize=9, color=NAVY, weight="bold")
    ax1.set_aspect(1 / 0.674)
    ax1.set_xticks([])
    ax1.set_yticks([])
    ax1.grid(False)
    for side in ("left", "bottom"):
        ax1.spines[side].set_visible(False)
    n_best = len(rt["hub_points"])
    ax1.set_title(f"{rt['stores']} stores, {'one central hub is enough' if n_best == 1 else f'{n_best} hubs'}",
                  loc="center")
    lims = rt["limits"]
    xs = range(len(lims))
    ax2.bar(xs, [lim["x_max"] or 0 for lim in lims], color=[CST, PRO, "#8FD3C8"][:len(lims)], zorder=3)
    for i, lim in enumerate(lims):
        n = len(lim["hubs"])
        ax2.text(i, (lim["x_max"] or 0) + 0.4, f"{chf(lim['x_max'], 1)}\n{n} Hub{'s' if n > 1 else ''}",
                 ha="center", fontsize=10, weight="bold", color=INK)
    ax2.set_xticks(list(xs), ["Area\nunlimited" if lim["limit"] == 0 else f"max.\n{chf(lim['limit'], 0)} m²"
                              for lim in lims])
    ax2.set_ylabel("Margin CHF/EUP")
    ax2.set_ylim(0, max(lim["x_max"] or 0 for lim in lims) * 1.3)
    ax2.set_title("More hubs only when space is scarce", loc="center")
    ax2.grid(axis="x", visible=False)
    fig.subplots_adjust(bottom=0.14)
    fig.suptitle("Retail chains: optimal distribution hubs", color=NAVY, fontsize=15, weight="bold", x=0.5,
                 ha="center")
    subtitle(fig, f"All combinations of 1–4 candidates on the ring checked, store → nearest hub, fixed costs "
                  f"{chf(rt['inputs']['hub_fixed_chf_day'], 0)} CHF/day per extra site. Best plan: "
                  f"{chf(sum(rt['area_m2']), 0)} m², {sum(rt['vehicles'])} e-trucks. Circle size ∝ pallets/day.")
    return save(fig, "13_grossverteiler_hubs.png")


def hhmm(t):
    return f"{int(t):02d}:{int(round((t % 1) * 60)):02d}"


def chart_start_time(curves: dict, base_t: float) -> str:
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.4), sharey=True)
    for ax, (scale, rows) in zip(axes, curves.items()):
        ts = [r["t"] for r in rows]
        ok = [r for r in rows if r["feasible"]]
        ax.plot(ts, [r["road"] for r in rows], color=ROAD, lw=2.6, label="Road (direct truck)", zorder=3)
        ax.plot([r["t"] for r in ok], [r["hub"] for r in ok], "o-", color=CST, lw=2.6, ms=4,
                label="CST chain without main run", zorder=3)
        ax.fill_between([r["t"] for r in ok], [r["hub"] for r in ok], [r["road"] for r in ok], color=PRO,
                        alpha=0.15, zorder=2, label="Margin = room for the main run")
        last = ok[-1]
        bad = [r["t"] for r in rows if not r["feasible"]]
        if bad:
            ax.axvspan(min(bad) - 0.125, max(ts) + 0.125, color=CON, alpha=0.12, zorder=1)
            ax.text(min(bad) - 0.05, 12, "cannot\ndeliver", color=CON, weight="bold", fontsize=10)
        ax.axvline(base_t, color=MUTED, ls=":", lw=1.2)
        ax.text(base_t + 0.04, 5, "today", color=MUTED, fontsize=9)
        #ax.annotate(f"letzte Startzeit {hhmm(last['t'])}\nMargin {chf(last['x_max'], 0)} CHF/EUP",
        #            (last["t"], (last["hub"] + last["road"]) / 2), xytext=(4.2, last["road"] - 25), textcoords="data",
        #            fontsize=9.5, color=NAVY, weight="bold", arrowprops=dict(arrowstyle="->", color=NAVY))
        first = ok[0]
        ax.text(first["t"] + 0.05, (first["hub"] + first["road"]) / 2, f"Margin {chf(first['x_max'], 0)}",
                color=PRO, weight="bold", fontsize=11)
        ax.set_xticks([t for t in ts if t == int(t)], [hhmm(t) for t in ts if t == int(t)])
        ax.set_xlim(min(ts) - 0.125, max(ts) + 0.125)
        ax.set_ylim(0, max(r["road"] for rs in curves.values() for r in rs) * 1.15)
        ax.set_title(en(scale), loc="center")
        ax.set_xlabel("Earliest loading start at the distribution hub")
    axes[0].set_ylabel("CHF per EUP")
    axes[0].legend(frameon=False, loc="lower left", fontsize=9)
    fig.suptitle("When does CST stop paying off? Cost per EUP by start time at the hub", color=NAVY,
                 fontsize=15, weight="bold", x=0.5, ha="center")
    fig.subplots_adjust(bottom=0.17)
    subtitle(fig, "Starting later = fewer rounds in the early window = more vehicles. Once the early window (until "
                  "07:00) tips over, the CST chain can no longer serve all customers on time. Road unchanged.")
    return save(fig, "14_startzeit.png")


INCOME_COLORS = {
    "Enge Zeitfenster": "#227C70", "Emissionsfreie Lieferung": "#38B7A5", "Nacht-/Frühlieferung (vor 07:00)": "#8FD3C8",
    "Verzicht auf Lager in der Stadt": "#C9EBE5", "Retouren": "#A64C38", "Leergut- und Ladungsträgermanagement": "#E5826C",
    "Vermietung von Hubflächen": "#F0B2A4", "Dienstleistungen für Gemeinden": "#F8DAD3",
}


def chart_income(inc: dict) -> str:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5.8), gridspec_kw={"width_ratios": [1.35, 1]})
    names = list(inc)
    for y, scale in enumerate(names):
        d = inc[scale]
        left = 0.0
        parts = [("Covers the CST chain", d["chain"], LIGHT), ("Cost edge over the truck (margin)", d["edge"], NAVY)]
        parts += [(k, v, INCOME_COLORS[k]) for k, v in d["services"].items()]
        parts += [(k, v, INCOME_COLORS[k]) for k, v in d["extras"].items()]
        for label, v, color in parts:
            if v <= 0.01:
                continue
            ax1.barh(y, v, left=left, color=color, height=0.55, zorder=3, label=en(label) if y == 0 else None)
            if v > 8:
                ax1.text(left + v / 2, y, chf(v, 0), ha="center", va="center", fontsize=10, weight="bold",
                         color="white" if color == NAVY else INK)
            left += v
        ax1.text(left + 2, y, f"{chf(left, 0)} CHF/EUP", va="center", fontsize=10, weight="bold", color=INK)
        ax1.axvline(d["road"], ymin=0, ymax=1, color=ROAD, lw=0)  # keeps scale
        ax1.plot([d["road"]] * 2, [y - 0.38, y + 0.38], color=ROAD, lw=2.2, zorder=4)
        ax1.text(d["road"], y + 0.42, "Truck price today", ha="center", fontsize=8, color=ROAD)
    ax1.set_yticks(range(len(names)), [en(n) for n in names])
    ax1.invert_yaxis()
    ax1.set_xlabel("CHF per EUP")
    ax1.set_xlim(0, max(i["road"] + sum(i["services"].values()) + sum(i["extras"].values()) for i in inc.values()) * 1.18)
    ax1.set_title("What one pallet earns", loc="center")
    ax1.grid(axis="y", visible=False)
    ax1.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3)

    # yearly CHF above the chain cost, grouped by source
    groups = [("Cost edge\nover the truck", lambda d: d["edge"]),
              ("Services\n(willingness\nto pay)", lambda d: sum(d["services"].values())),
              ("Extra\nrevenue", lambda d: sum(d["extras"].values()))]
    w = 0.38
    for j, scale in enumerate(names):
        d = inc[scale]
        vals = [f(d) * d["eup_day"] * d["days"] / 1e6 for _, f in groups]
        xs = [i + (j - 0.5) * w for i in range(len(groups))]
        ax2.bar(xs, vals, w * 0.95, color=SCALE_COLORS[scale], zorder=3, label=en(scale))
        for x, v in zip(xs, vals):
            ax2.text(x, v + 0.12, f"{v:.1f}" if v >= 0.95 else f"{v * 1000:.0f} k", ha="center", fontsize=9,
                     weight="bold", color=INK)
    ax2.set_xticks(range(len(groups)), [g[0] for g in groups], fontsize=9)
    ax2.set_ylabel("M CHF per year")
    ax2.set_title("Per year: the edge over the truck carries it", loc="center")
    ax2.legend(frameon=False)
    ax2.grid(axis="x", visible=False)
    fig.suptitle("What generates income? Cost edge, services and extra revenue", color=NAVY, fontsize=15,
                 weight="bold", x=0.5, ha="center")
    fig.subplots_adjust(bottom=0.28, wspace=0.18)
    z = inc[names[-1]]
    subtitle(fig, f"Price at road level: shippers pay what the truck costs today. Not charged: benefit "
                  f"to receivers (shops, restaurants) of {chf(z['benefit'], 1)} CHF/EUP. "
                  "Zero-emission delivery: no price anchor yet, base value 0.")
    return save(fig, "15_einkommen.png")


def chart_volume_total(vt: dict, base: dict, rt: dict | None) -> str:
    ncols = 3 if rt else 2
    fig, axes = plt.subplots(1, ncols, figsize=(16, 5.6), gridspec_kw={"width_ratios": [1, 1, 0.9][:ncols]})
    for ax, (scale, rows) in zip(axes, vt.items()):
        xs = range(len(rows))
        ax.bar(xs, [r["revenue_year"] / 1e6 for r in rows], 0.68, color=LIGHT, zorder=2,
               label="Revenue at truck price")
        ax.bar(xs, [r["budget_year"] / 1e6 for r in rows], 0.68, color=SCALE_COLORS[scale], zorder=3,
               label="of which main-run budget")
        for i, r in enumerate(rows):
            ax.text(i + 0.36, r["revenue_year"] / 1e6, f"{r['revenue_year'] / 1e6:.1f}", ha="left", va="center",
                    fontsize=8, color=MUTED, rotation=90)
            ax.text(i, r["budget_year"] / 1e6 / 2, f"{r['budget_year'] / 1e6:.1f}", ha="center", fontsize=8.5,
                    color="white", weight="bold")
        ax.set_xticks(list(xs), [f"{r['share']} %" for r in rows])
        ax.set_xlabel("Participation of shops and restaurants")
        ax.set_ylim(0, max(r["revenue_year"] for r in rows) / 1e6 * 1.15)
        ax.grid(axis="x", visible=False)
        tw = ax.twinx()
        tw.plot(list(xs), [r["x_max"] for r in rows], "o-", color=CON, lw=2.4, zorder=5, label="Margin CHF/EUP")
        for i in (0, len(rows) - 1):
            tw.annotate(f"{chf(rows[i]['x_max'], 0)}", (i, rows[i]["x_max"]), xytext=(0, 9),
                        textcoords="offset points", ha="center", color=CON, weight="bold", fontsize=10)
        tw.set_ylim(0, max(r["x_max"] for r in rows) * 1.35)
        tw.grid(False)
        tw.spines["right"].set_visible(True)
        tw.tick_params(axis="y", colors=CON)
        if ax is axes[len(vt) - 1]:
            tw.set_ylabel("Margin CHF/EUP", color=CON)
        k = base[scale]
        ax.set_title(f"{en(scale)}: today {chf(k['eup_day'], 0)} EUP/day", loc="center")
        if ax is axes[0]:
            ax.set_ylabel("M CHF per year")
            h1, l1 = ax.get_legend_handles_labels()
            h2, l2 = tw.get_legend_handles_labels()
            ax.legend(h1 + h2, l1 + l2, frameon=False, fontsize=8.5, loc="upper left")
    if rt:
        ax = axes[-1]
        small = base["Ganz Zürich"]
        days = rt["budget_year"] / rt["budget_day"]
        sb = small["x_max"] * small["eup_day"] * days / 1e6
        rb = rt["budget_year"] / 1e6
        bars = [("Small\ncustomers", small["x_max"], sb, SCALE_COLORS["Ganz Zürich"]),
                ("Retail\nchains", rt["x_max"], rb, CST),
                ("Combined", (sb + rb) * 1e6 / days / (small["eup_day"] + rt["eup_day"]), sb + rb, NAVY)]
        for i, (lab, x, b, c) in enumerate(bars):
            ax.bar(i, b, 0.62, color=c, zorder=3)
            ax.text(i, b + 0.3, f"{b:.1f} M", ha="center", weight="bold", color=INK, fontsize=10)
            ax.text(i, b / 2, f"{chf(x, 0)}\nCHF/EUP", ha="center", va="center", color="white", fontsize=9.5,
                    weight="bold")
        ax.set_xticks(range(3), [b[0] for b in bars])
        ax.set_ylim(0, (sb + rb) * 1.15)
        ax.set_title("New customer group: all of Zurich", loc="center")
        ax.set_ylabel("Main-run budget, M CHF per year")
        ax.grid(axis="x", visible=False)
    fig.suptitle("More customers: margin per EUP falls, revenue and budget per year rise", color=NAVY, fontsize=15,
                 weight="bold", x=0.5, ha="center")
    fig.subplots_adjust(bottom=0.17, wspace=0.42)
    subtitle(fig, "Revenue = road cost per EUP × EUP/day × operating days (price at today's truck level). "
                  "Main-run budget = margin × EUP/day × operating days. Customer groups: chart 18.")
    return save(fig, "16_mehr_kunden_umsatz.png")




def chart_revenue_groups(base: dict, rt: dict) -> str:
    small = base["Ganz Zürich"]
    days = rt["budget_year"] / rt["budget_day"]
    groups = [("Small customers\n(shops, restaurants)", small["road"], small["hub"], small["x_max"], small["eup_day"],
               SCALE_COLORS["Ganz Zürich"]),
              ("Retail chains\n(stores)", rt["road"], rt["hub"], rt["x_max"], rt["eup_day"], CST)]
    rows = [(lab, road * e * days / 1e6, hub * e * days / 1e6, x * e * days / 1e6, x, e, c)
            for lab, road, hub, x, e, c in groups]
    tot = tuple(sum(r[i] for r in rows) for i in (1, 2, 3))
    e_all = sum(r[5] for r in rows)
    rows.append(("Combined", *tot, tot[2] * 1e6 / days / e_all, e_all, NAVY))
    fig, ax = plt.subplots(figsize=(11, 6))
    for i, (lab, umsatz, chain, margin, x, e, c) in enumerate(rows):
        ax.bar(i, chain, 0.6, bottom=margin, color=LIGHT, zorder=3, label="Covers the CST chain" if i == 0 else None)
        ax.bar(i, margin, 0.6, color=c, zorder=3)
        ax.text(i, umsatz + 0.6, f"{chf(umsatz, 1)} M", ha="center", weight="bold", color=INK, fontsize=12)
        ax.text(i, margin / 2, f"Margin\n{chf(margin, 1)} M\n{chf(x, 0)} CHF/EUP", ha="center", va="center",
                color="white", weight="bold", fontsize=10)
    ax.set_xticks(range(len(rows)), [f"{r[0]}\n{chf(r[5], 0)} EUP/day" for r in rows])
    fig.subplots_adjust(bottom=0.2)
    ax.set_ylabel("M CHF per year")
    ax.set_ylim(0, tot[0] * 1.12)
    ax.set_title("Revenue by customer group", loc="center")
    ax.legend(frameon=False, loc="upper left")
    ax.grid(axis="x", visible=False)
    subtitle(fig, f"All of Zurich. Revenue = road cost per EUP × EUP/day × {days:.0f} days (price at today's truck level). "
                  "Margin = road − CST chain without main run =\nbudget for the main run. Retail chains: own hub planning (chart 12).")
    return save(fig, "18_umsatz_kundengruppe.png")


def _crossing(rows: list[dict]):
    """First x where the CST chain gets as expensive as today's truck (linear interpolation)."""
    ok = [r for r in rows if r["feasible"]]
    for a, b in zip(ok, ok[1:]):
        da, db = a["hub"] - a["road"], b["hub"] - b["road"]
        if da < 0 <= db:
            return a["x"] + (b["x"] - a["x"]) * (-da) / (db - da)
    return None


def slug(scale: str) -> str:
    return "zuerich" if "Zürich" in scale else scale.lower().replace(" ", "")


def chart_income_pie(inc: dict, only: str | None = None) -> str:
    scales = [only] if only else list(inc)
    fig, axes = plt.subplots(1, len(scales), figsize=(7.5 * len(scales) - (1 if only is None else 0), 6.2),
                             squeeze=False)
    for ax, scale in zip(axes[0], scales):
        d = inc[scale]
        services = sum(d["services"].values())
        slices = [("Delivery", d["road"] + services, NAVY)]
        colors = {"Retouren": GOLD, "Leergut- und Ladungsträgermanagement": CON, "Vermietung von Hubflächen": PRO}
        slices += [(en(k), v, colors.get(k, MUTED)) for k, v in d["extras"].items() if v > 0.005]
        total = sum(v for _, v, _ in slices)
        wedges, _ = ax.pie([v for _, v, _ in slices], colors=[c for _, _, c in slices], startangle=90,
                           counterclock=False, wedgeprops=dict(width=0.36, edgecolor="white", linewidth=2))
        ax.text(0, 0.08, f"{chf(total, 0)}", ha="center", va="center", fontsize=30, weight="bold", color=NAVY)
        ax.text(0, -0.17, "CHF per EUP", ha="center", va="center", fontsize=11, color=MUTED)
        ax.set_title(en(scale), loc="center")
        ax.legend(wedges, [f"{lab}: {chf(v, 2)} CHF ({v / total:.1%})" for lab, v, _ in slices],
                  loc="upper center", bbox_to_anchor=(0.5, 0.02), frameon=False, fontsize=10)
        extra = sum(d["extras"].values())
        ax.annotate(f"Extra revenue\n{chf(extra, 2)} CHF ({extra / total:.1%})", xy=(0.12, 0.99), xytext=(0.75, 1.12),
                    fontsize=10, weight="bold", color=CON, arrowprops=dict(arrowstyle="->", color=CON))
    fig.suptitle("Income sources per Euro pallet", color=NAVY, fontsize=15, weight="bold", x=0.5, ha="center")
    fig.subplots_adjust(bottom=0.2, top=0.86)
    subtitle(fig, "Delivery = price at today's truck level plus surcharges for services (time windows, early delivery). "
                  "Extra revenue net: revenue minus extra costs. Services for municipalities: base value 0."
             if only is None else
             "Delivery = price at today's truck level plus surcharges for services.\n"
             "Extra revenue net: revenue minus extra costs. Services for municipalities: base value 0.")
    return save(fig, "17_einkommen_pie.png" if only is None else f"17{'ab'[list(inc).index(only)]}_einkommen_pie_{slug(only)}.png")


SWEEP_CFG = {
    "stop_time_min": dict(xlabel="Fixed time per stop on the last mile (min)", file="19_stoppzeit", unit="min",
                          title="Effect of the stop time",
                          note="Slider range 2–30 min, computed here up to 60 min. The truck has its own stop time and stays the same."),
    "load_time_lm": dict(xlabel="Loading per tour at the hub (min)", file="20_beladen", unit="min",
                         title="Effect of loading time",
                         note="Loading per tour lengthens every round; beyond the limit not all tours fit into the early window."),
    "__eup_factor": dict(xlabel="Pallets per customer and day (EUP)", file="21_paletten_je_kunde", unit="EUP",
                         title="Pallets per customer",
                         note="Shops and restaurants scaled together; truck costs change with the volume. "
                              "Y axis cut at 300."),
}
EUP_XMAX = {"Ganz Zürich": 10}  # every other (small) area: 8
LOAD_TEXT_Y = {"Ganz Zürich": 130}  # height of the "cannot deliver" text in chart 20; others 150


def chart_sweep(curves: dict, base_x: dict, key: str, only: str | None = None) -> str:
    cfg = SWEEP_CFG[key]
    scales = [only] if only else list(curves)
    fig, axes = plt.subplots(1, len(scales), figsize=(15, 5.8) if only is None else (8.5, 5.8), sharey=True,
                             squeeze=False)
    axes = list(axes[0])
    ymax = 0
    for ax, scale in zip(axes, scales):
        rows = curves[scale]
        ok = [r for r in rows if r["feasible"]]
        xs, hub = [r["x"] for r in ok], [r["hub"] for r in ok]
        bx = base_x[scale]
        if key == "__eup_factor":
            road_today = next(r["road"] for r in rows if r["v"] == 1.0)
            ax.plot([r["x"] for r in rows], [r["road"] for r in rows], "-", color=ROAD, lw=2.6,
                    label="Truck at the same volume per customer", zorder=3)
            road_line = [r["road"] for r in ok]
        else:
            road_today = rows[0]["road"]
            road_line = [road_today] * len(ok)
            ax.axhline(road_today, color=ROAD, lw=2.6, zorder=3, label="Truck today")
            ax.text(0.01, road_today + 4, f"Truck today {chf(road_today, 0)} CHF/EUP", transform=ax.get_yaxis_transform(),
                    ha="left", va="bottom", color=ROAD, weight="bold", fontsize=10)
        ax.plot(xs, hub, "o-", color=CST, lw=2.6, ms=3.5, zorder=4, label="CST chain without main run")
        ax.fill_between(xs, hub, road_line, where=[h <= r for h, r in zip(hub, road_line)], color=PRO, alpha=0.15,
                        interpolate=True, label="Margin (CST cheaper)", zorder=2)
        if any(h > r for h, r in zip(hub, road_line)):
            ax.fill_between(xs, hub, road_line, where=[h > r for h, r in zip(hub, road_line)], color=CON,
                            alpha=0.18, interpolate=True, label="CST more expensive than truck", zorder=2)
        if key == "stop_time_min":
            ax.axvline(bx, color=MUTED, ls=":", lw=1.3)
            ax.text(bx + 0.8, 0.97, f"{chf(bx, 0)} min: fixed value\nused for all calculations", va="top",
                    transform=ax.get_xaxis_transform(), color=MUTED, fontsize=9, weight="bold")
        elif key == "__eup_factor":
            ax.axvline(bx, color=MUTED, ls=":", lw=1.3)
            ax.text(bx + 0.12, 6, f"today: {chf(bx, 2)} EUP per customer", va="bottom", color=NAVY, fontsize=9,
                    weight="bold")
            knee = next((a for a, c in zip(ok, ok[1:]) if (a["hub"] - c["hub"]) / (c["x"] - a["x"]) < 2), None)
            if knee:
                ax.axvspan(knee["x"], max(xs) * 1.05, color=GRID, alpha=0.6, zorder=1,
                           label="< 2 CHF/EUP saving per additional pallet")
        if key != "__eup_factor":
            cross = _crossing(rows)
            if cross:
                ax.axvline(cross, color=CON, lw=1.8)
                ax.text(cross, 8, f"from {chf(cross, 0)} {cfg['unit']} more expensive than truck ", color=CON, weight="bold",
                        fontsize=9.5, ha="right")
            bad = [r["x"] for r in rows if not r["feasible"]]
            if bad:
                right = 120 if key == "load_time_lm" else max(r["x"] for r in rows) + 2.5
                ax.axvspan(min(bad) - 2.5, right, color=CON, alpha=0.12, zorder=1)
                if key == "load_time_lm":
                    narrow = right - min(bad) < 25
                    ax.text((min(bad) - 2.5 + right) / 2, LOAD_TEXT_Y.get(scale, 150), "cannot\ndeliver\nanymore",
                            ha="center", va="center", rotation=90 if narrow else 0,
                            color=CON, weight="bold", fontsize=9.5)
                else:
                    ax.text(min(bad), 45, f" from {chf(min(bad), 0)} {cfg['unit']}\n cannot\n deliver",
                            color=CON, weight="bold", fontsize=9.5)
        ax.set_title(en(scale), loc="center")
        ax.set_xlabel(cfg["xlabel"])
        ymax = max(ymax, road_today * 1.35)
        if key == "load_time_lm":
            ax.set_xlim(0, 120)
        elif key == "__eup_factor":
            ax.set_xlim(0, EUP_XMAX.get(scale, 8))
            ymax = 300
        else:
            ax.set_xlim(left=0)
    axes[0].set_ylim(0, ymax)
    axes[0].set_ylabel("CHF per EUP")
    handles = {}
    for ax in axes:
        for h, lab in zip(*ax.get_legend_handles_labels()):
            handles.setdefault(lab, h)
    fig.legend(list(handles.values()), list(handles), loc="lower center", ncol=3 if only else 4, frameon=False,
               fontsize=9, bbox_to_anchor=(0.5, 0.06))
    fig.suptitle(cfg["title"], color=NAVY, fontsize=15, weight="bold", x=0.5, ha="center")
    fig.subplots_adjust(bottom=0.3 if only else 0.27, top=0.86)
    note = cfg["note"] + " CST chain without main run; difference to the truck = margin for the main run."
    subtitle(fig, textwrap.fill(note, 110) if only else note)
    if only is None:
        return save(fig, f"{cfg['file']}.png")
    num, rest = cfg["file"].split("_", 1)
    return save(fig, f"{num}{'ab'[list(curves).index(only)]}_{rest}_{slug(only)}.png")




# ---------------------------------------------------------------- page and numbers
def findings(sw: dict, po: dict, el: dict) -> list[dict]:
    out = []
    for a, b in zip(sw["Kreis 7"], sw["Ganz Zürich"]):
        out.append({"label": a["label"], "d_k4": delta(a["x"], a["base"]), "d_zh": delta(b["x"], b["base"])})
    for a, b in zip(po["Kreis 7"], po["Ganz Zürich"]):
        out.append({"label": a["label"], "d_k4": delta(a["x"], a["base"]), "d_zh": delta(b["x"], b["base"])})
    for (key, label), a, b in zip(A.ELASTIC, el["Kreis 7"], el["Ganz Zürich"]):
        out.append({"label": f"{label} +20 %", "d_k4": delta(a["high"], a["base"]),
                    "d_zh": delta(b["high"], b["base"])})
    return out


def write_numbers(data: dict) -> None:
    def clean(o):
        if isinstance(o, float):
            return round(o, 3)
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        return o

    (OUT / "kennzahlen.json").write_text(json.dumps(clean(data), ensure_ascii=False, indent=1) + "\n",
                                         encoding="utf-8")
    k = data["kpis"]
    lines = ["# Kennzahlen (generiert mit `python -m pitch.build_pitch`, nicht von Hand ändern)", "",
             "| Kennzahl | Kreis 7 | Ganz Zürich |", "|---|---:|---:|"]
    for key, label, d in (("eup_day", "EUP/Tag", 1), ("customers", "Kunden", 0), ("road", "Strasse CHF/EUP", 2),
                          ("hub", "CST-Kette ohne Hauptlauf CHF/EUP", 2), ("x_max", "Margin CHF/EUP", 2),
                          ("wtp", "+ Zahlungsbereitschaft CHF/EUP", 2), ("extras", "+ Zusatzerträge CHF/EUP", 2),
                          ("x_total", "Margin inkl. Mehrerlös und Zusatzerträgen", 2),
                          ("x_per_year", "Budget Hauptlauf CHF/Jahr", 0), ("hub_tours", "Touren CST/Tag", 0),
                          ("road_tours", "Touren Strasse/Tag", 0), ("heavy_road_tours", "Schwere LKW-Fahrten/Tag", 0),
                          ("road_co2", "CO₂e Strasse kg/Tag", 0), ("hub_co2", "CO₂e CST letzte Meile kg/Tag", 1),
                          ("hub_lead", "Durchlaufzeit CST h", 2), ("road_lead", "Durchlaufzeit Strasse h", 2)):
        lines.append(f"| {label} | {chf(k['Kreis 7'][key], d)} | {chf(k['Ganz Zürich'][key], d)} |")
    lines += ["", "## Pro und Contra (ΔMargin CHF/EUP)", "", "| Änderung | Kreis 7 | Ganz Zürich |", "|---|---:|---:|"]
    for f in sorted(data["findings"], key=lambda f: -(f["d_k4"] or 0)):
        lines.append(f"| {f['label']} | {chf(f['d_k4'], 2)} | {chf(f['d_zh'], 2)} |")
    lines += ["", "## Politische Hebel (ΔMargin CHF/EUP)", "", "| Massnahme | Begründung | Kreis 7 | Ganz Zürich |",
              "|---|---|---:|---:|"]
    for a, b in zip(data["policy"]["Kreis 7"], data["policy"]["Ganz Zürich"]):
        lines.append(f"| {a['label']} | {a['why']} | {chf(delta(a['x'], a['base']))} | {chf(delta(b['x'], b['base']))} |")
    lines += ["", "## Versender auf denselben Adressen (Margin CHF/EUP)", "",
              "| Versender | Kreis 7 getrennt | Kreis 7 Strasse gebündelt | Zürich getrennt | Zürich Strasse gebündelt |",
              "|---:|---:|---:|---:|---:|"]
    for a, b in zip(data["shippers"]["Kreis 7"], data["shippers"]["Ganz Zürich"]):
        lines.append(f"| {a['n']} | {chf(a['x_separate'])} | {chf(a['x_pooled'])} | {chf(b['x_separate'])} | "
                     f"{chf(b['x_pooled'])} |")
    lines += ["", "## Kreise einzeln", "", "| Kreis | Kunden | EUP/Tag | Strasse | CST | Margin |",
              "|---:|---:|---:|---:|---:|---:|"]
    for r in data["districts"]:
        lines.append(f"| {r['district']} | {r['customers']} | {chf(r['eup_day'], 1)} | {chf(r['road'])} | "
                     f"{chf(r['hub'])} | {chf(r['x_max'])} |")
    rt = data.get("retail")
    if rt:
        lines += ["", "## Grossverteiler (ganz Zürich)", "", "| Kennzahl | Wert |", "|---|---:|",
                  f"| Filialen | {rt['stores']} |", f"| EUP/Liefertag | {chf(rt['eup_day'], 0)} |",
                  f"| Strasse CHF/EUP | {chf(rt['road'])} |", f"| CST-Kette ohne Hauptlauf CHF/EUP | {chf(rt['hub'])} |",
                  f"| Margin CHF/EUP | {chf(rt['x_max'])} |", f"| Budget Hauptlauf CHF/Liefertag | {chf(rt['budget_day'], 0)} |",
                  f"| CO₂e Strasse kg/Tag | {chf(rt['road_co2'], 0)} |", f"| CO₂e CST letzte Meile kg/Tag | {chf(rt['hub_co2'], 0)} |",
                  "", "| Max. Fläche je Hub | Beste Lösung | Hub CHF/EUP | Margin CHF/EUP |", "|---|---|---:|---:|"]
        for lim in rt["limits"]:
            lines.append(f"| {'unbegrenzt' if lim['limit'] == 0 else chf(lim['limit'], 0) + ' m²'} | "
                         f"{' + '.join(lim['hubs'])} | {chf(lim['hub'])} | {chf(lim['x_max'])} |")
    if "start_time" in data:
        lines += ["", "## Ladebeginn am Distributionshub (Margin CHF/EUP)", "", "| Start | Kreis 7 | Ganz Zürich |",
                  "|---|---:|---:|"]
        for a, b in zip(data["start_time"]["Kreis 7"], data["start_time"]["Ganz Zürich"]):
            fmt = lambda r: chf(r["x_max"]) if r["feasible"] else "nicht lieferfähig"
            lines.append(f"| {hhmm(a['t'])} | {fmt(a)} | {fmt(b)} |")
        lines += ["", "## Einkommen je EUP (CHF/EUP)", "", "| Quelle | Kreis 7 | Ganz Zürich |", "|---|---:|---:|"]
        a, b = data["income"]["Kreis 7"], data["income"]["Ganz Zürich"]
        for label, key in (("Deckt die CST-Kette", "chain"), ("Kostenvorsprung zum LKW (Margin)", "edge")):
            lines.append(f"| {label} | {chf(a[key])} | {chf(b[key])} |")
        for grp in ("services", "extras"):
            for k_ in a[grp]:
                lines.append(f"| {k_} | {chf(a[grp][k_])} | {chf(b[grp][k_])} |")
        lines.append(f"| Nutzen Empfänger (nicht verrechnet) | {chf(a['benefit'])} | {chf(b['benefit'])} |")
        lines += ["", "## Mehr Kunden: pro EUP gegen pro Jahr", "",
                  "| Gebiet | Teilnahme | EUP/Tag | Margin CHF/EUP | Umsatz Mio. CHF/Jahr | Budget Hauptlauf Mio. CHF/Jahr |",
                  "|---|---:|---:|---:|---:|---:|"]
        for scale, rows in data["volume_totals"].items():
            for r in rows:
                lines.append(f"| {scale} | {r['share']} % | {chf(r['eup_day'], 0)} | {chf(r['x_max'])} | "
                             f"{chf(r['revenue_year'] / 1e6, 1)} | {chf(r['budget_year'] / 1e6, 1)} |")
    (OUT / "KENNZAHLEN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_page(images: dict, k: dict) -> None:
    a, b = k["Kreis 7"], k["Ganz Zürich"]
    cards = "\n".join(
        f'<section class="card"><h2>{title}</h2><p>{text}</p><img src="{images[key]}" alt="{title}"></section>'
        for key, title, text in (
            ("kpis", "Das Ergebnis auf einen Blick", "Spielraum für den Hauptlauf in Kreis 7 und in ganz Zürich."),
            ("wf_k4", "Woher der Spielraum kommt · Kreis 7", "Strassenkosten minus jede Position der CST-Kette."),
            ("wf_zh", "Woher der Spielraum kommt · ganz Zürich", "Gleiche Rechnung für die ganze Stadt."),
            ("pros", "Pro und Contra", "Alle Erkenntnisse mit ihrem Effekt auf Margin."),
            ("imp_k4", "Impact der Variablen · Kreis 7", "±20 % je Variable."),
            ("imp_zh", "Impact der Variablen · ganz Zürich", "±20 % je Variable."),
            ("levers", "Was maximieren", "Die Hebel nach Wirkung, mit günstiger Richtung."),
            ("scale", "Skaleneffekt", "Kreis 7 gegen ganz Zürich."),
            ("districts", "Alle Kreise einzeln", "Wo CST am meisten Spielraum hat."),
            ("volume", "Mehr Kunden", "Margin über der Teilnahme."),
            ("shippers", "Bündelung mehrerer Versender", "Der grösste Hebel und sein grösstes Risiko."),
            ("policy", "Stadtpolitik als Hebel", "Regulierungen und ihr Effekt."),
            ("package", "Massnahmenpaket", "Hebel kombiniert."),
            ("retail_volume", "Neue Kundengruppe Grossverteiler", "Paletten pro Tag und Budget für den Hauptlauf."),
            ("retail_hubs", "Grossverteiler: optimale Hubs", "Standorte, Zuordnung der Filialen und Flächengrenze."),
            ("start", "Ab wann lohnt es sich nicht mehr?", "Kosten je EUP nach Ladebeginn am Distributionshub."),
            ("income", "Was generiert Einkommen?", "Kostenvorsprung zum LKW, Services und Zusatzerträge."),
            ("volume_total", "Mehr Kunden, mehr Umsatz", "Margin pro EUP sinkt, das Jahresbudget steigt."),
            ("income_pie", "Einkommensquellen pro Europalette", "Lieferung und Zusatzerträge."),
            *((f"income_pie_{slug(sc)}", f"Einkommensquellen pro Europalette · {sc}", "Einzeln.") for sc in A.SCALES),
            ("revenue_groups", "Umsatz nach Kundengruppe", "Kleinkunden und Grossverteiler, ganz Zürich."),
            ("sweep_stop_time_min", "Stoppzeit letzte Meile", "Kosten je EUP über der Stoppzeit, mit LKW als Grenze."),
            *((f"sweep_stop_time_min_{slug(sc)}", f"Stoppzeit · {sc}", "Einzeln.") for sc in A.SCALES),
            ("sweep_load_time_lm", "Beladen am Hub", "Kosten je EUP über der Beladezeit, mit LKW als Grenze."),
            ("sweep___eup_factor", "Paletten je Kunde", "Kosten je EUP über der Menge je Kunde, CST und LKW."),
            *((f"sweep_load_time_lm_{slug(sc)}", f"Beladen am Hub · {sc}", "Einzeln.") for sc in A.SCALES),
            *((f"sweep___eup_factor_{slug(sc)}", f"Paletten je Kunde · {sc}", "Einzeln.") for sc in A.SCALES),
        ) if key in images)
    html = f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CST Pitch · Erkenntnisse</title>
<style>
 body{{margin:0;font-family:Arial,"Liberation Sans",sans-serif;background:{PAPER};color:{INK}}}
 header{{background:linear-gradient(120deg,{NAVY},{CST});color:#fff;padding:48px 6vw 40px}}
 header h1{{margin:0 0 8px;font-size:clamp(26px,4vw,44px)}} header p{{margin:0;color:{LIGHT};max-width:70ch}}
 .hero{{display:flex;flex-wrap:wrap;gap:16px;margin-top:28px}}
 .tile{{background:rgba(255,255,255,.08);border-radius:14px;padding:16px 20px;min-width:180px}}
 .tile b{{display:block;font-size:34px;color:{GOLD}}} .tile span{{color:{LIGHT};font-size:13px}}
 main{{padding:28px 6vw 60px;display:grid;gap:22px}}
 .card{{background:#fff;border-radius:16px;box-shadow:0 6px 24px rgba(11,31,58,.08);padding:22px 24px}}
 .card h2{{margin:0 0 4px;color:{NAVY};font-size:20px}} .card p{{margin:0 0 12px;color:{MUTED}}}
 .card img{{width:100%;height:auto;display:block}}
 footer{{padding:0 6vw 40px;color:{MUTED};font-size:13px}}
</style></head><body>
<header><h1>CST letzte Meile: was der Hauptlauf kosten darf</h1>
<p>Alle Zahlen kommen direkt aus dem Modell (Härkingen → Distributionshub, Vollkosten, Startwerte).
Details und Begründungen: README.md, alle Werte: KENNZAHLEN.md.</p>
<div class="hero">
 <div class="tile"><b>{chf(a['x_max'], 0)}</b><span>CHF/EUP Margin · Kreis 7</span></div>
 <div class="tile"><b>{chf(b['x_max'], 0)}</b><span>CHF/EUP Margin · ganz Zürich</span></div>
 <div class="tile"><b>{chf(b['x_total'], 0)}</b><span>CHF/EUP inkl. Erträgen · ganz Zürich</span></div>
 <div class="tile"><b>{chf(b['x_per_year'] / 1e6, 1)} Mio.</b><span>CHF/Jahr Budget Hauptlauf · ganz Zürich</span></div>
</div></header>
<main>
{cards}
</main>
<footer>Generiert mit <code>python -m pitch.build_pitch</code>. CST-Daten nur für den Hack.</footer>
</body></html>
"""
    (OUT / "index.html").write_text(html, encoding="utf-8")


def main() -> None:
    s = A.setup()
    kp, el, sw, po, pk, sh, vol, dhs = {}, {}, {}, {}, {}, {}, {}, {}
    for scale, districts in A.SCALES.items():
        p = A.scale_params(s, districts)
        dh = dhs[scale] = A.best_dh(s, p)
        r = A.run(s, p, dh)
        kp[scale] = A.kpis(s, p, r)
        el[scale] = A.elasticities(s, p, dh)
        sw[scale] = A.switches(s, p, dh)
        po[scale] = A.policy(s, p, dh)
        pk[scale] = A.package(s, p, dh)
        sh[scale] = A.shipper_curve(s, p, dh)
        vol[scale] = A.volume_curve(s, districts)
    districts = A.per_district(s)
    found = findings(sw, po, el)
    rt = A.retail(s)
    st_, inc, vt = {}, {}, {}
    sweeps = {k: {} for k in A.SWEEPS}
    sweep_base = {k: {} for k in A.SWEEPS}
    for scale, districts_ in A.SCALES.items():
        p = A.scale_params(s, districts_)
        st_[scale] = A.start_curve(s, p, dhs[scale])
        inc[scale] = A.income(s, p, A.run(s, p, dhs[scale]))
        vt[scale] = A.volume_totals(s, districts_)
        for k in A.SWEEPS:
            sweeps[k][scale] = A.variable_sweep(s, p, dhs[scale], k)
            sweep_base[k][scale] = (p["load_time_lm"] * 60 if k == "load_time_lm" else
                                    kp[scale]["eup_day"] / kp[scale]["customers"] if k == "__eup_factor" else p[k])

    images = {
        "kpis": chart_kpis(kp),
        "wf_k4": chart_waterfall("Kreis 7", kp["Kreis 7"]),
        "wf_zh": chart_waterfall("Ganz Zürich", kp["Ganz Zürich"]),
        "pros": chart_pros_cons(found),
        "imp_k4": chart_tornado("Kreis 7", el["Kreis 7"]),
        "imp_zh": chart_tornado("Ganz Zürich", el["Ganz Zürich"]),
        "scale": chart_scale_compare(kp),
        "districts": chart_districts(districts, kp["Ganz Zürich"]),
        "volume": chart_volume(vol),
        "shippers": chart_shippers(sh),
        "policy": chart_policy(po),
        "package": chart_package(pk),
        "levers": chart_levers(el),
        "retail_volume": chart_retail_volume(rt, kp["Ganz Zürich"]),
        "retail_hubs": chart_retail_hubs(rt),
        "start": chart_start_time(st_, s.base["ops_start"]),
        "income": chart_income(inc),
        "volume_total": chart_volume_total(vt, kp, None),
        "income_pie": chart_income_pie(inc),
        **{f"income_pie_{slug(sc)}": chart_income_pie(inc, sc) for sc in inc},
        "revenue_groups": chart_revenue_groups(kp, rt),
        **{f"sweep_{k}": chart_sweep(sweeps[k], sweep_base[k], k) for k in A.SWEEPS},
        **{f"sweep_{k}_{slug(sc)}": chart_sweep(sweeps[k], sweep_base[k], k, sc)
           for k in A.SWEEPS for sc in sweeps[k]},
    }
    write_numbers({"kpis": kp, "elasticities": el, "switches": sw, "policy": po, "package": pk, "shippers": sh,
                   "volume": vol, "districts": districts, "findings": found,
                   "dh": {k: v.name for k, v in dhs.items()},
                   "retail": {k: v for k, v in rt.items() if k not in ("points", "hub_points")},
                   "start_time": st_, "income": inc, "volume_totals": vt,
                   "variable_sweeps": sweeps})
    write_page(images, kp)
    print("ok:", ", ".join(images.values()))


if __name__ == "__main__":
    main()
