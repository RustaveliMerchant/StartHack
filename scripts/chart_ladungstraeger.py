"""Chart «Welcher Ladungsträger auf der letzten Meile?» (handbook business question «Load carriers»).

Left: cost to transfer one unit out of the CST container (CST data sheet 4: unload rate per container,
full-cost handling range, chilled surcharge). Right: Margin for District 4 per last-mile carrier concept.
Model v1.6.1, CST cost rates. Output: docs/img/ladungstraeger_kreis4.png

    PYTHONPATH=. python scripts/chart_ladungstraeger.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from cst.model import container_unload_components, handling_rate  # noqa: E402
from pitch.analysis import best_dh, run, scale_params, setup  # noqa: E402

NAVY, BLUE, LIGHT, RED, GREY = "#0f1f3a", "#1f6feb", "#9ec5fe", "#c0532b", "#e2e8f0"


def main() -> Path:
    s = setup()
    cst = s.cst
    p = scale_params(s, (4,))
    dh = best_dh(s, p)
    base = run(s, p, dh)

    labour, equipment = container_unload_components(cst)
    unload = p.get("cst_unload_per_container", round(labour + equipment, 2))
    rate = handling_rate(p, cst)
    chilled = p["chilled_handling"] / 100
    box_eup, box_cost = p["cst_box_eup"], p["cst_box_cost"]
    rc_eup = cst.container_eup / cst.rc_per_container
    units = [  # label, EUP per unit, units per CST container, extra cost per unit
        ("Europalette\n(Läden)", 1.0, cst.container_eup, 0.0),
        ("Rollcontainer\n(Restaurants)", rc_eup, cst.rc_per_container, 0.0),
        ("Kühlbox im Rollcontainer\n(Frischware)", box_eup, cst.rc_per_container, box_cost),
    ]

    variants = [
        ("Grundfall: Palette + Rollcontainer,\nE-Van, ohne Kühlfahrzeug-Kosten", {}),
        ("Kühlboxen für Frischware\n(in beiden Ketten)", {"cst_cooling_mode": "boxes", "road_cooling_mode": "boxes"}),
        ("Mehrkammer-Fahrzeuge\n(in beiden Ketten)", {"cst_cooling_mode": "chamber", "road_cooling_mode": "chamber"}),
        ("Zusätzlicher Mikro-Hub\n(3. Umschlag)", {"handling_steps": 3}),
        ("E-Cargo-Bike statt E-Van\n(1 Rollcontainer pro Fahrt)", {"lm_vehicle": "cargo_bike"}),
    ]
    results = [(label, run(s, dict(p, **change), dh)) for label, change in variants]

    fig, (ax, bx) = plt.subplots(1, 2, figsize=(16, 7.2), dpi=150, gridspec_kw={"width_ratios": [1, 1.25]})
    # left: transfer cost per unit
    for i, (label, eup, per_container, extra) in enumerate(units):
        u = unload / per_container
        h = rate * eup
        k = (u + h) * chilled if extra else 0.0
        parts = [(u, NAVY, "CST-Behälter entladen"), (h, BLUE, "Kommissionieren + E-Van beladen"),
                 (k, LIGHT, "Kühlaufschlag 20 %"), (extra, RED, "Kühlbox (Einsatz)")]
        left = 0.0
        for v, c, _ in parts:
            if v:
                ax.barh(i, v, left=left, color=c, edgecolor="white", height=0.6)
                left += v
        ax.text(left + 0.15, i, f"{left:.2f} CHF pro Stück\n= {left / eup:.2f} CHF pro EUP", va="center",
                fontsize=10, color=NAVY)
    ax.set_yticks(range(len(units)), [u[0] for u in units], fontsize=10.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 16)
    ax.set_xlabel("CHF pro Ladungsträger", fontsize=10.5)
    ax.set_title("Was kostet das Umladen aus dem CST-Behälter?", fontsize=12.5, fontweight="bold", color=NAVY,
                 loc="left")
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in (NAVY, BLUE, LIGHT, RED)],
              ["CST-Behälter entladen", "Kommissionieren + E-Van beladen", "Kühlaufschlag 20 %", "Kühlbox (Einsatz)"],
              loc="upper left", bbox_to_anchor=(0.0, -0.11), ncol=2, frameon=False, fontsize=9.5)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)

    # right: Margin per concept
    xs = [r.x_max if r.x_max is not None else 0.0 for _, r in results]
    colors = [NAVY] + [BLUE if x >= xs[0] - 1e-6 else LIGHT for x in xs[1:]]
    bx.barh(range(len(results)), xs, color=colors, height=0.6)
    for i, ((_, r), x) in enumerate(zip(results, xs)):
        bx.text(x + 1, i, f"Margin {x:.0f}  ·  CST {r.hub.per_eup:.0f} / LKW {r.road.per_eup:.0f} CHF", va="center",
                fontsize=10, color=NAVY)
    bx.set_yticks(range(len(results)), [label for label, _ in results], fontsize=10)
    bx.invert_yaxis()
    bx.set_xlim(0, max(xs) * 1.75)
    bx.set_xlabel("Margin, CHF pro Palette", fontsize=10.5)
    bx.set_title("Welches Konzept lässt am meisten Spielraum?", fontsize=12.5, fontweight="bold", color=NAVY,
                 loc="left")
    for side in ("top", "right"):
        bx.spines[side].set_visible(False)

    fig.suptitle("Ladungsträger: Palette für Läden, Rollcontainer für Restaurants, Kühlboxen für Frischware",
                 fontsize=16, fontweight="bold", color=NAVY, x=0.01, ha="left")
    fig.text(0.01, 0.012,
             f"CST-Daten: 1 Behälter = 1 EUP oder {cst.rc_per_container:.0f} Rollcontainer (Blatt 5). Entladen "
             f"{unload:.2f} CHF/Behälter (Personal + Geräte, Blatt 4). Umschlag {rate:.2f} CHF/EUP (Mitte der "
             f"Vollkosten-Spanne, Blatt 4). Kühlaufschlag analog Citytrans +20 % (Blatt 1).\nKühlbox {box_cost:.0f} CHF "
             f"pro Einsatz für {box_eup} EUP (Annahme). Kreis 4, Modell v1.6.1, Vollkosten. Grundfall heute: "
             f"{base.hub.items_per_eup()['DH: CST-Behälter entladen'] + base.hub.items_per_eup()['DH: Kommissionieren und letzte Meile beladen']:.2f} "
             f"CHF/EUP Umschlag am Hub.", fontsize=9, color="#64748b")
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    out = Path("docs/img/ladungstraeger_kreis4.png")
    fig.savefig(out, facecolor="white")
    print(out)
    for label, r in results:
        print(f"  {label.replace(chr(10), ' '):70} Margin {r.x_max:.2f}  CST {r.hub.per_eup:.2f}  LKW {r.road.per_eup:.2f}")
    return out


if __name__ == "__main__":
    main()
