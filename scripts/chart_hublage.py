"""Chart «Hub in der Stadt oder am Stadtrand?» (handbook business question «Hub position»).

Every candidate distribution hub is evaluated with the same demand and settings (model v1.6.1,
CST cost rates). Output: docs/img/hublage_<scope>.png

    PYTHONPATH=. python scripts/chart_hublage.py [zuerich|4|7]
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from cst.location import evaluate_candidates  # noqa: E402
from cst.model import evaluate  # noqa: E402
from pitch.analysis import scale_params, setup  # noqa: E402

NAVY, BLUE, LIGHT, EDGE, EDGE_LIGHT, GREY = "#0f1f3a", "#1f6feb", "#9ec5fe", "#c0532b", "#f4b183", "#94a3b8"
LM, AREA = "Letzte Meile: Fahrt & Stunden", "Hubfläche"


def main(scope: str = "zuerich") -> Path:
    s = setup()
    districts = tuple(range(1, 13)) if scope == "zuerich" else (int(scope),)
    label = "ganz Zürich" if scope == "zuerich" else f"Kreis {scope}"
    p = scale_params(s, districts)
    rows = []
    for c in evaluate_candidates(p, s.cst, s.ch):
        if not c.feasible:
            continue
        r = evaluate(p, s.cst, s.ch, c.loc)
        items = r.hub.items_per_eup()
        rows.append({"name": c.loc.name.split("(")[0].strip(), "inner": c.loc.kind == "inner_city",
                     "ring": c.in_ring, "lm": items.get(LM, 0.0), "area": items.get(AREA, 0.0),
                     "rest": r.hub.per_eup - items.get(LM, 0.0) - items.get(AREA, 0.0),
                     "total": r.hub.per_eup, "x": r.x_max, "km": r.hub.city_vehicle_km_day,
                     "rent": r.hub.extra["m2_cost"], "road": r.road.per_eup})
    rows.sort(key=lambda d: d["total"])
    best_in = min((d for d in rows if d["inner"]), key=lambda d: d["total"])
    best_edge = min((d for d in rows if not d["inner"]), key=lambda d: d["total"])
    road = rows[0]["road"]

    fig, (ax, bx) = plt.subplots(1, 2, figsize=(16, 7.4), dpi=150, gridspec_kw={"width_ratios": [2.2, 1]})
    y = range(len(rows))
    for i, d in enumerate(rows):
        c1, c2 = (BLUE, LIGHT) if d["inner"] else (EDGE, EDGE_LIGHT)
        ax.barh(i, d["lm"], color=c1, edgecolor="white")
        ax.barh(i, d["area"], left=d["lm"], color=c2, edgecolor="white")
        ax.barh(i, d["rest"], left=d["lm"] + d["area"], color="#e2e8f0", edgecolor="white")
        x_txt = "Margin " + (f"{d['x']:.0f}" if d["x"] is not None else "–")
        ax.text(d["total"] + 1.5, i, f"{d['total']:.0f} CHF  ·  {x_txt}", va="center", fontsize=10,
                color=NAVY, fontweight="bold" if d is best_in or d is best_edge else "normal")
    ax.axvline(road, color=GREY, ls="--", lw=1.2)
    ax.text(road + 1.5, -0.45, f"LKW heute {road:.0f} CHF", ha="left", va="center", fontsize=10,
            color="#475569")
    ax.set_yticks(list(y), [d["name"] + ("" if d["ring"] else " *") for d in rows], fontsize=10.5)
    ax.invert_yaxis()
    ax.set_xlabel("CST-Kette ohne Hauptlauf, CHF pro Palette", fontsize=10.5)
    ax.set_xlim(0, max(max(d["total"] for d in rows), road) * 1.32)
    ax.set_title("Kosten pro Palette je Hub-Standort", fontsize=13, fontweight="bold", color=NAVY, loc="left")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (BLUE, EDGE, LIGHT, "#e2e8f0")]
    ax.legend(handles, ["Letzte Meile · Hub in der Stadt", "Letzte Meile · Hub am Stadtrand",
                        "Hubfläche (Miete)", "Umschlag, Off-Hours"], loc="upper right", bbox_to_anchor=(1.0, 0.93),
              frameon=False, fontsize=9.5)

    # right: what changes between the best inner and the best edge hub
    parts = [("Letzte Meile", best_in["lm"], best_edge["lm"]), ("Hubfläche", best_in["area"], best_edge["area"]),
             ("Total", best_in["total"], best_edge["total"])]
    labels = [p_[0] for p_ in parts]
    diffs = [e - i for _, i, e in parts]
    bx.barh(range(len(parts)), diffs, color=[EDGE if v > 0 else BLUE for v in diffs])
    for k, v in enumerate(diffs):
        bx.text(v + (0.3 if v >= 0 else -0.3), k, f"{v:+.1f}", va="center", ha="left" if v >= 0 else "right",
                fontsize=11, color=NAVY, fontweight="bold")
    bx.axvline(0, color=NAVY, lw=1)
    bx.set_yticks(range(len(parts)), labels, fontsize=10.5)
    bx.invert_yaxis()
    lo = min(diffs + [0]) - 2
    bx.set_xlim(lo, max(diffs) * 1.35)
    bx.set_xlabel("Mehrkosten Stadtrand, CHF pro Palette", fontsize=10.5)
    bx.set_title(f"Bester Stadtrand-Hub ({best_edge['name'].split('–')[-1].strip()})\nstatt bester Stadt-Hub",
                 fontsize=12, fontweight="bold", color=NAVY, loc="left")
    for side in ("top", "right"):
        bx.spines[side].set_visible(False)
    note = (f"Miete Stadt {best_in['rent']:.0f} vs. Stadtrand {best_edge['rent']:.0f} CHF/m²/Jahr\n"
            f"(CST-Daten, Mitte der Spanne)\n"
            f"E-Van-km pro Tag: {best_in['km']:.0f} vs. {best_edge['km']:.0f}")
    bx.text(0.0, -0.2, note, transform=bx.transAxes, fontsize=9.5, color="#475569", va="top")

    gap = best_edge["total"] - best_in["total"]
    fig.suptitle(f"Nähe zu den Kunden schlägt günstige Miete: Hub in der Stadt {gap:.0f} CHF pro Palette "
                 f"günstiger ({label})",
                 fontsize=17, fontweight="bold", color=NAVY, x=0.01, ha="left")
    fig.text(0.01, 0.012, "Gleiche Kunden, Zeitfenster und Einstellungen für jeden Standort. Höhere Miete in der Stadt "
                          "kostet wenig, kurze Wege der letzten Meile sparen viel. * ausserhalb des Rings 45–55 km "
                          "ab Härkingen. Modell v1.6.1, CST-Kostensätze, Vollkosten.", fontsize=9, color="#64748b")
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    out = Path("docs/img") / f"hublage_{'zuerich' if scope == 'zuerich' else 'kreis' + scope}.png"
    fig.savefig(out, facecolor="white")
    print(out, f"| inner {best_in['name']} {best_in['total']:.2f} | edge {best_edge['name']} {best_edge['total']:.2f}"
               f" | diffs {[round(v, 2) for v in diffs]} | km {best_in['km']:.0f} vs {best_edge['km']:.0f}")
    return out


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "zuerich")
