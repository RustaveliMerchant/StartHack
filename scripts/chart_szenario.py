"""Chart «Warum Frische und Gastro?» (handbook: justify why the chosen product groups suit the hub model).

Matrix of the five product groups from the CST handbook against the conditions under which CST wins
(team assessment, each criterion backed by a model result), plus the District 4 scenario in numbers.
Output: docs/img/szenario_kreis4.png

    PYTHONPATH=. python scripts/chart_szenario.py
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from pitch.analysis import best_dh, run, scale_params, setup  # noqa: E402

NAVY, BLUE, GREEN, AMBER, RED, GREY = "#0f1f3a", "#1f6feb", "#16a34a", "#f59e0b", "#dc2626", "#64748b"
MARK = {2: ("●", GREEN), 1: ("◐", AMBER), 0: ("○", RED)}

# Criteria: why CST wins (evidence from the model, see the other pitch charts).
CRITERIA = [
    ("Lieferung\nvor 07:00", "Nachtfahrverbot:\nLKW erst ab 05:00"),
    ("< 1 Palette\npro Stopp", "Break-even:\nkleine Anlieferungen"),
    ("Mehrere\nVersender", "gleiche Adressen:\nBündelung im Hub"),
    ("Passt in\nCST-Behälter", "1 EUP oder\n2 Rollcontainer"),
    ("Täglich,\nplanbar", "Grundlast für\nden Funicular"),
]
# Team assessment per product group (2 = fits well, 1 = partly, 0 = poorly).
GROUPS = [
    ("Frische Lebensmittel\n(temperaturgeführt)", [2, 2, 2, 2, 2], True),
    ("Gastrobedarf", [1, 2, 2, 2, 2], True),
    ("Pakete", [0, 2, 1, 1, 2], False),
    ("Hochwertige Elektronik", [0, 2, 0, 2, 1], False),
    ("Baumaterial", [1, 0, 0, 0, 1], False),
]


def main() -> Path:
    s = setup()
    p = scale_params(s, (4,))
    dh = best_dh(s, p)
    r = run(s, p, dh)
    segments = Counter(x.segment for x in r.ships)
    customers = Counter(x.customer for x in r.ships)
    shared = sum(1 for v in customers.values() if v > 1)
    early = sum(x.eup for x in r.ships if x.window == "early")
    stops = r.hub.extra["stops"]
    road_early = next(b for b in r.road.blocks if b.window == "early")
    hub_early = next(b for b in r.hub.blocks if b.window == "early")
    gain = round(((road_early.t_end - (road_early.t_arr - road_early.t_dep))
                  - (hub_early.t_end - (hub_early.t_arr - hub_early.t_dep))) * 60)

    fig = plt.figure(figsize=(16, 7.8), dpi=150)
    ax = fig.add_axes((0.0, 0.08, 0.66, 0.8))
    ax.set_xlim(0, 3.3 + len(CRITERIA))
    ax.set_ylim(len(GROUPS) + 1.3, -0.2)
    ax.axis("off")
    for j, (title, note) in enumerate(CRITERIA):
        x = 2.6 + j + 0.5
        ax.text(x, 0.3, title, ha="center", va="center", fontsize=10, fontweight="bold", color=NAVY)
        ax.text(x, 0.95, note, ha="center", va="center", fontsize=8.5, color=GREY)
    for i, (name, scores, chosen) in enumerate(GROUPS):
        y = i + 1.75
        if chosen:
            ax.add_patch(FancyBboxPatch((0.05, y - 0.42), 2.5 + len(CRITERIA) - 0.1, 0.84,
                                        boxstyle="round,pad=0.02,rounding_size=0.12", color="#eff6ff", zorder=0))
        ax.text(0.15, y, name, va="center", fontsize=11, color=NAVY, fontweight="bold" if chosen else "normal")
        for j, sc in enumerate(scores):
            sym, col = MARK[sc]
            ax.text(2.6 + j + 0.5, y, sym, ha="center", va="center", fontsize=22, color=col)
        ax.text(2.6 + len(CRITERIA) + 0.05, y, f"{sum(scores)}/{2 * len(scores)}", va="center", fontsize=11,
                color=NAVY, fontweight="bold" if chosen else "normal")
    ax.text(0.15, len(GROUPS) + 1.15, "● passt gut   ◐ teilweise   ○ kaum      Einschätzung des Teams, je Kriterium "
            "gestützt auf ein Modell-Ergebnis", fontsize=9, color=GREY)

    bx = fig.add_axes((0.69, 0.1, 0.3, 0.76))
    bx.axis("off")
    facts = [
        ("Gebiet", "Zürich Kreis 4 (Aussersihl)"),
        ("Versender", "Lebensmittel- und\nGastro-Grosshandel"),
        ("Empfänger", f"{segments['grocer']} kleine Läden, {segments['restaurant']} Restaurants\n"
                      f"= {len(customers)} Adressen, {shared} von beiden beliefert"),
        ("Menge", f"{r.hub.eup_day:.1f} Paletten pro Tag, {r.hub.eup_day / stops:.2f} pro Stopp"),
        ("Frühfenster", f"{early:.0f} Paletten vor 07:00\nCST {gain} min früher fertig"),
        ("Kühlware", f"{p['chilled_share']:.0f} % der Menge (Annahme)"),
        ("Hub", f"{dh.name.split('–')[-1].strip()}, {r.hub.extra['d_km']:.1f} km\nzu den Kunden"),
        ("Ergebnis", f"Margin {r.x_max:.0f} CHF pro Palette"),
    ]
    bx.text(0, 1.0, "Unser Szenario", fontsize=14, fontweight="bold", color=NAVY, va="top")
    y = 0.9
    for k, v in facts:
        bx.text(0, y, k, fontsize=10, color=GREY, va="top")
        bx.text(0.32, y, v, fontsize=10.5, color=NAVY, va="top", fontweight="bold" if k == "Ergebnis" else "normal")
        y -= 0.075 + 0.045 * v.count("\n")

    fig.suptitle("Warum Frische und Gastro? Genau dort, wo CST stark ist",
                 fontsize=18, fontweight="bold", color=NAVY, x=0.01, ha="left")
    fig.text(0.01, 0.02,
             "Produktgruppen aus dem CST-Handbuch. Frische Lebensmittel und Gastrobedarf erfüllen fast alle Bedingungen: "
             "früh, klein, viele Versender an denselben Adressen, palettierbar, täglich.\nPakete laufen bereits in "
             "gebündelten Paketnetzen, Baumaterial kommt in vollen, schweren Ladungen, Elektronik ist selten und "
             f"zeitlich flexibel. Restaurants: überwiegend Morgenfenster 07–10 Uhr. Modell v1.6.1.",
             fontsize=9, color=GREY)
    out = Path("docs/img/szenario_kreis4.png")
    fig.savefig(out, facecolor="white")
    print(out, segments, len(customers), shared, round(early, 1), gain)
    return out


if __name__ == "__main__":
    main()
