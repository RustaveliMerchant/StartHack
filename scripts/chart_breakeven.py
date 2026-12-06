"""Chart «Wann lohnt sich der zusätzliche Umschlag?» (handbook business question «Break-even»).

Margin (the most the main haul may cost per pallet) for District 4 as one condition changes at a time:
pallets per stop, distance between stops, distance hub -> delivery area, daily volume.
Model v1.6.1, CST cost rates. Output: docs/img/breakeven_kreis4.png

    PYTHONPATH=. python scripts/chart_breakeven.py [main_haul_example_chf]
"""
from __future__ import annotations

import math
import sys
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import cst.model as model  # noqa: E402
from cst.geo import centroid  # noqa: E402
from pitch.analysis import best_dh, run, scale_params, setup  # noqa: E402

NAVY, BLUE, RED, GREY = "#0f1f3a", "#1f6feb", "#c0532b", "#94a3b8"


def stop_spacing_km(r, area_km2: float, p: dict) -> float:
    """Average distance between stops on the CST tours (Daganzo: k * sqrt(A / n) * detour)."""
    blocks = [b for b in r.hub.blocks if b.n_stops]
    return sum(b.n_stops * p["k_tsp"] * math.sqrt(area_km2 / b.n_stops) * p["city_detour"] for b in blocks) / sum(
        b.n_stops for b in blocks)


def crossing(xs, ys, level):
    """First x where the curve falls to `level` (linear interpolation), else None."""
    for (x0, y0), (x1, y1) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        if y0 is not None and y1 is not None and (y0 - level) * (y1 - level) <= 0 and y0 != y1:
            return x0 + (level - y0) * (x1 - x0) / (y1 - y0)
    return None


def main(example: float = 60.0) -> Path:
    s = setup()
    p = scale_params(s, (4,))
    dh = best_dh(s, p)
    base = run(s, p, dh)
    area0 = model.delivery_area_km2((4,))
    base_pps = base.hub.eup_day / base.hub.extra["stops"]

    # 1 pallets per stop
    pps, x_pps = [], []
    for f in (0.25, 0.4, 0.5, 0.6, 0.8, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0):
        r = run(s, dict(p, eup_grocer=p["eup_grocer"] * f, eup_restaurant=p["eup_restaurant"] * f), dh)
        pps.append(r.hub.eup_day / r.hub.extra["stops"])
        x_pps.append(r.x_max)
    # 2 distance between stops (same customers spread over a larger area)
    spacing, x_sp = [], []
    original = model.delivery_area_km2
    try:
        for k in (0.5, 1, 2, 4, 8, 16, 32, 64):
            model.delivery_area_km2 = lambda d, k=k: original(d) * k
            r = run(s, p, dh)
            spacing.append(stop_spacing_km(r, area0 * k, p))
            x_sp.append(r.x_max)
    finally:
        model.delivery_area_km2 = original
    # 3 distance hub -> delivery area (hub moved west of the customers' centre)
    lat, lon = centroid([(x.lat, x.lon) for x in base.ships])
    dist, x_d = [], []
    for km in (0, 1, 2, 3, 4, 6, 8, 10, 12, 13, 14, 15, 16, 18):
        loc = replace(dh, lat=lat, lon=lon - km / (111.32 * math.cos(math.radians(lat))))
        r = model.evaluate(p, s.cst, s.ch, loc)
        dist.append(r.hub.extra["d_km"])
        x_d.append(r.x_max)
    # 4 daily volume (participation of shops and restaurants)
    vol, x_v = [], []
    for f in (0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.33, 1.66):
        q = dict(p, share_grocers=min(100, p["share_grocers"] * f),
                 share_restaurants=min(100, p["share_restaurants"] * f))
        r = run(s, q, dh)
        vol.append(r.hub.eup_day)
        x_v.append(r.x_max)

    fig, axes = plt.subplots(2, 2, figsize=(16, 9.6), dpi=150)
    panels = [
        (axes[0, 0], pps, x_pps, base_pps, "Paletten pro Stopp", "{:.1f} Paletten/Stopp",
         "Kleine Anlieferungen: CST gewinnt am meisten"),
        (axes[0, 1], spacing, x_sp, stop_spacing_km(base, area0, p), "Ø Abstand zwischen Stopps (km)", "{:.1f} km",
         "Weitere Wege zwischen Stopps schaden dem LKW mehr"),
        (axes[1, 0], dist, x_d, base.hub.extra["d_km"], "Strassendistanz Hub → Liefergebiet (km)", "{:.1f} km",
         "Der Hub muss nahe am Liefergebiet liegen"),
        (axes[1, 1], vol, x_v, base.hub.eup_day, "Tagesvolumen (Paletten/Tag)", "{:.0f} Paletten/Tag",
         "Spielraum pro Palette kaum abhängig vom Volumen"),
    ]
    found = {}
    offsets = [(-190, 22), (10, 14), (40, 4), (10, -32)]
    for (ax, xs, ys, x0, xlabel, fmt, title), off in zip(panels, offsets):
        pts = [(x, y) for x, y in zip(xs, ys) if y is not None]
        ax.plot([x for x, _ in pts], [y for _, y in pts], color=BLUE, lw=2.6, marker="o", ms=4, zorder=3)
        ax.axhline(0, color=NAVY, lw=1)
        ax.axhline(example, color=RED, lw=1.2, ls="--")
        ax.axvline(x0, color=GREY, lw=1, ls=":")
        y0 = base.x_max
        ax.plot([x0], [y0], marker="D", color=NAVY, ms=8, zorder=4)
        ax.annotate(f"Kreis 4 heute\n{fmt.format(x0)} · Margin {y0:.0f}", (x0, y0), xytext=off,
                    textcoords="offset points", fontsize=9.5, color=NAVY)
        for level, color in ((example, RED), (0, NAVY)):
            xc = crossing(xs, ys, level)
            found[(xlabel, level)] = xc
            if xc is not None:
                ax.plot([xc], [level], marker="o", color=color, ms=8, zorder=4)
                ax.annotate(fmt.format(xc), (xc, level), xytext=(6, 8 if level else -16), textcoords="offset points",
                            fontsize=10, color=color, fontweight="bold")
        ax.set_title(title, fontsize=12.5, fontweight="bold", color=NAVY, loc="left")
        ax.set_xlabel(xlabel, fontsize=10.5)
        ax.set_ylabel("Margin, CHF pro Palette", fontsize=10)
        ax.grid(color="#f1f5f9")
        ax.set_ylim(min(-30, min(y for _, y in pts) - 10), max(y for _, y in pts) * 1.12)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    from matplotlib.ticker import NullFormatter
    for ax in (axes[0, 0], axes[0, 1], axes[1, 1]):
        ax.set_xscale("log")
        ax.xaxis.set_minor_formatter(NullFormatter())
    axes[0, 0].set_xticks([0.2, 0.5, 1, 2], ["0.2", "0.5", "1", "2"])
    axes[0, 1].set_xticks([0.2, 0.5, 1, 2], ["0.2", "0.5", "1", "2"])
    axes[1, 1].set_xticks([5, 10, 20, 50], ["5", "10", "20", "50"])

    fig.suptitle("Wann lohnt sich der zusätzliche Umschlag? Break-even in Kreis 4",
                 fontsize=17, fontweight="bold", color=NAVY, x=0.01, ha="left")
    fig.text(0.01, 0.012,
             f"Margin = so viel darf der Hauptlauf pro Palette kosten, damit CST nicht teurer ist als der LKW. "
             f"Über 0: Der Umschlag ist kompensiert. Rot gestrichelt: Beispiel-Hauptlauf {example:.0f} CHF/Palette "
             f"(Annahme, CST liefert keinen Wert).\nJe Feld wird nur eine Bedingung verändert, alles andere wie im "
             f"Grundfall. Modell v1.6.1, CST-Kostensätze, Vollkosten.", fontsize=9, color="#64748b")
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    out = Path("docs/img/breakeven_kreis4.png")
    fig.savefig(out, facecolor="white")
    print(out)
    for (label, level), xc in found.items():
        print(f"  {label:42} Margin = {level:>4.0f}: {'–' if xc is None else round(xc, 2)}")
    return out


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 60.0)
