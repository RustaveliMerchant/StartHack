"""Chart «Was die Stadt davon hat» (handbook: public benefit in figures cities can use).

Heavy-truck trips, heavy-truck km, km in the delivery area and CO2e per day and per year, today's direct
truck vs. CST, for District 4 and all of Zürich. Noise is shown through heavy vehicles, the category the
Swiss road-noise model (sonROAD18, BAFU) treats separately; no dB figure is invented.
Output: docs/img/nutzen_stadt.png

    PYTHONPATH=. python scripts/chart_nutzen.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from pitch.analysis import best_dh, run, scale_params, setup  # noqa: E402

NAVY, BLUE, RED, GREEN, GREY = "#0f1f3a", "#1f6feb", "#c0532b", "#16a34a", "#64748b"


def figures(s, districts):
    p = scale_params(s, districts)
    r = run(s, p, best_dh(s, p))
    heavy = [b for b in r.road.blocks if "Lieferwagen" not in b.label]
    vans = r.hub.blocks
    return {
        "days": p["operating_days"],
        "trips": (sum(b.tours for b in heavy), 0),
        "early": (sum(b.tours for b in heavy if b.window == "early"), 0),
        "heavy_km": (sum(b.km for b in heavy), 0.0),
        "area_km": (sum(b.km_local for b in heavy), sum(b.km_local for b in vans)),
        "co2": (r.road.co2_kg_day / 1000, r.hub.co2_kg_day / 1000),
        "van_tours": r.hub.city_tours_day,
    }


def fmt(v, digits=0):
    return f"{v:,.{digits}f}".replace(",", "'")


def main() -> Path:
    s = setup()
    scopes = [("Kreis 4", figures(s, (4,))), ("Ganz Zürich", figures(s, tuple(range(1, 13))))]
    rows = [
        ("Schwere LKW-Fahrten pro Tag", "trips", 0, "Fahrten", "ersetzt durch E-Lieferwagen ≤ 3.5 t"),
        ("davon im Frühfenster vor 07:00", "early", 0, "Fahrten", "wenn die Quartiere noch schlafen"),
        ("Schwere LKW-km pro Tag (ab Härkingen)", "heavy_km", 0, "km", "Autobahn A1 und Stadt"),
        ("Fahrzeug-km im Liefergebiet pro Tag", "area_km", 0, "km", "LKW heute → E-Van mit CST"),
        ("CO₂e pro Tag", "co2", 1, "t", "Diesel-LKW vs. E-Van (ewz-Strom)"),
    ]

    fig = plt.figure(figsize=(16, 8.2), dpi=150)
    ax = fig.add_axes((0, 0.07, 1, 0.84))
    ax.set_xlim(0, 16)
    ax.set_ylim(len(rows) + 0.9, -0.6)
    ax.axis("off")
    cols = [5.8, 11.3]
    for (name, d), x in zip(scopes, cols):
        ax.text(x + 1.9, -0.25, name, ha="center", fontsize=14, fontweight="bold", color=NAVY)
    for i, (label, key, digits, unit, note) in enumerate(rows):
        y = i + 0.55
        ax.add_patch(FancyBboxPatch((0.2, y - 0.4), 15.6, 0.8, boxstyle="round,pad=0.02,rounding_size=0.1",
                                    color="#f8fafc" if i % 2 else "white", zorder=0))
        ax.text(0.4, y - 0.1, label, va="center", fontsize=12, color=NAVY, fontweight="bold")
        ax.text(0.4, y + 0.2, note, va="center", fontsize=9.5, color=GREY)
        for (name, d), x in zip(scopes, cols):
            today, cst = d[key]
            ax.text(x, y, fmt(today, digits), ha="right", va="center", fontsize=17, color=RED, fontweight="bold")
            ax.text(x + 0.35, y, "→", ha="center", va="center", fontsize=16, color=GREY)
            ax.text(x + 0.7, y, fmt(cst, digits if cst else 0), ha="left", va="center", fontsize=17, color=GREEN,
                    fontweight="bold")
            ax.text(x + 1.85, y, unit, ha="left", va="center", fontsize=10.5, color=GREY)
            if key in ("trips", "heavy_km", "co2"):
                per_year = (today - cst) * d["days"]
                ax.text(x + 2.75, y, f"−{fmt(per_year, 0)}\n{unit} / Jahr", ha="left", va="center", fontsize=9.5,
                        color=NAVY)
    import textwrap
    ax.text(0.4, len(rows) + 0.45, "\n".join(textwrap.wrap(
            f"Lärm: Schwere Fahrzeuge zählen im Schweizer Strassenlärmmodell (sonROAD18, BAFU) als eigene, laute "
            f"Kategorie. Mit CST fahren keine schweren LKW mehr ins Quartier. Dafür sind {scopes[0][1]['van_tours']} "
            f"(Kreis 4) bzw. {scopes[1][1]['van_tours']} (Zürich) E-Van-Touren unterwegs.", 170)),
            fontsize=10, color=NAVY, va="center")

    fig.suptitle("Was die Stadt davon hat: keine schweren LKW im Quartier, fast kein CO₂",
                 fontsize=18, fontweight="bold", color=NAVY, x=0.01, ha="left")
    fig.text(0.01, 0.02,
             "Rot: direkter LKW 18 t Diesel heute, grün: CST mit E-Lieferwagen ab dem Hub. CO₂e mit CST-Faktoren "
             "(mobitool, ewz-Strom, Datenpaket Blatt 8), ohne Strom für den Funicular. Jahr = 260 Liefertage.\n"
             "Modell v1.6.1, gleiche Kunden und Zeitfenster in beiden Ketten.", fontsize=9, color=GREY)
    out = Path("docs/img/nutzen_stadt.png")
    fig.savefig(out, facecolor="white")
    print(out, {n: {k: v for k, v in d.items()} for n, d in scopes})
    return out


if __name__ == "__main__":
    main()
