"""Chart «Ein typischer Tag» (operational concept) for the pitch deck.

Every number comes from the model (cst.model.evaluate) and the hub simulation (cst.sim);
nothing is typed in by hand. Output: docs/img/betriebskonzept_kreis4.png

    PYTHONPATH=. python scripts/chart_betriebskonzept.py [district]
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from cst.model import fmt_h  # noqa: E402
from cst.sim import simulate_day  # noqa: E402
from pitch.analysis import best_dh, run, scale_params, setup  # noqa: E402

NAVY, BLUE, LIGHT, TRUCK, GREY = "#0f1f3a", "#1f6feb", "#9ec5fe", "#c0532b", "#94a3b8"
WINDOW_NAMES = {"early": "Frühfenster", "morning": "Morgenfenster", "day": "Tagfenster"}


def shifts(blocks):
    """Driver shifts: vans of a window that ends before the next starts keep their driver."""
    order = sorted(blocks, key=lambda b: b.t_dep)
    out, current = [], None
    for b in order:
        if current and b.t_dep - current["end"] <= 0.5 and b.vehicles <= current["drivers"]:
            current["end"] = b.t_end
            current["windows"].append(b.window)
        else:
            current = {"start": b.t_dep, "end": b.t_end, "drivers": b.vehicles, "windows": [b.window]}
            out.append(current)
    return out


def main(district: int = 4) -> Path:
    s = setup()
    p = scale_params(s, (district,))
    dh = best_dh(s, p)
    r = run(s, p, dh)
    hub, road = r.hub, r.road
    sim = simulate_day(p, s.cst, r)
    busy = [x.minute / 60 for x in sim.samples if x.staff_util > 0]
    peak = [x.minute / 60 for x in sim.samples if x.staff_util >= 0.5]
    staff = sim.available_staff
    ready = p["kh_ready_h"]
    blocks = sorted((b for b in hub.blocks if b.tours), key=lambda b: b.t_dep)
    plan = shifts(blocks)
    peak_vans = max(b.vehicles for b in blocks)
    drivers = sum(sh["drivers"] for sh in plan)

    fig, ax = plt.subplots(figsize=(16, 7.6), dpi=150)
    t0, t1 = 2.0, 17.0
    # background: night ban and delivery windows
    ax.axvspan(t0, 5.0, color="#e2e8f0", alpha=0.7, lw=0)
    ax.text(3.5, -0.85, "Nachtfahrverbot > 3.5 t bis 05:00", ha="center", va="center", fontsize=10, color="#475569")
    for (a, b), name in zip(((p["early_start"], p["early_end"]), (p["early_end"], p["morning_end"]),
                             (p["morning_end"], p["day_end"])), WINDOW_NAMES.values()):
        ax.axvline(a, color="#cbd5e1", lw=1, ls="--", zorder=0)
        ax.text((a + b) / 2, -0.85, f"{name} {fmt_h(a)}–{fmt_h(b)}", ha="center", va="center", fontsize=10,
                color="#475569")

    rows = []

    def bar(y, a, b, color, label, text_color="white", sub=None):
        ax.barh(y, b - a, left=a, height=0.72, color=color, edgecolor="white", lw=1.5, zorder=3)
        need = 0.105 * max(len(label), len(sub or "") * 0.8)  # hours of x-axis the text needs
        if b - a >= need:
            x, ha, c = (a + b) / 2, "center", text_color
        else:
            x, ha, c = b + 0.08, "left", NAVY
        ax.text(x, y - (0.12 if sub else 0), label, ha=ha, va="center", fontsize=10.5, color=c,
                fontweight="bold", zorder=4)
        if sub:
            ax.text(x, y + 0.2, sub, ha=ha, va="center", fontsize=8.5, color=c, zorder=4)

    y = 0
    rows.append("Konsolidierungshub\nHärkingen")
    ax.plot([ready], [y], marker="D", ms=11, color=NAVY, zorder=4)
    ax.text(ready + 0.12, y, f"Ware bereit {fmt_h(ready)}", va="center", fontsize=10.5, color=NAVY,
            fontweight="bold")
    y += 1
    rows.append("Funicular\n(unterirdisch)")
    bar(y, hub.extra["t_funicular_dep"], hub.extra["t_funicular_arr"], NAVY,
        f"{hub.extra['L_main_km']:.0f} km · {hub.extra['t_main_h']:.1f} h",
        sub=f"{hub.extra['containers']} Behälter")
    y += 1
    rows.append(f"Hub-Team\n{dh.name.split('–')[-1].strip()}")
    bar(y, min(busy), max(peak), BLUE, f"{staff} Personen", sub="entladen, kommissionieren, beladen")
    bar(y, max(peak), max(busy), LIGHT, "1 Person", text_color=NAVY, sub="Nachschub Tagestouren")
    for b in blocks:
        y += 1
        rows.append(f"E-Vans\n{WINDOW_NAMES[b.window]}")
        bar(y, b.t_dep, b.t_end, BLUE, f"{b.vehicles} {'Fahrzeug' if b.vehicles == 1 else 'Fahrzeuge'} · {b.tours} Touren",
            sub=f"{b.n_stops} Stopps · {b.eup:.1f} EUP")
    y += 1
    rows.append("Fahrer\nSchichten")
    for i, sh in enumerate(plan):
        bar(y, sh["start"] - 0.25, sh["end"] + 0.25, LIGHT, f"Schicht {i + 1}: {sh['drivers']} Fahrer",
            text_color=NAVY, sub=f"{fmt_h(sh['start'] - 0.25)}–{fmt_h(sh['end'] + 0.25)}")
    y += 1.4
    rows.append("Heute: LKW 18 t\nab Härkingen")
    early = next(b for b in road.blocks if b.window == "early")
    last_early = early.t_end - (early.t_arr - early.t_dep)
    bar(y, early.t_dep, early.t_arr, TRUCK, "Anfahrt A1", sub=f"{early.vehicles} LKW")
    ax.barh(y, last_early - early.t_arr, left=early.t_arr, height=0.72, color="#e4572e", edgecolor="white",
            lw=1.5, zorder=3)
    cst_early = next(b for b in blocks if b.window == "early")
    cst_last = cst_early.t_end - (cst_early.t_arr - cst_early.t_dep)  # last drop, same rule as the truck
    gain = round((last_early - cst_last) * 60)
    ax.text(last_early + 0.08, y, f"Frühfenster fertig {fmt_h(last_early)}", va="center", fontsize=10.5,
            color=TRUCK, fontweight="bold")
    y_early = 3
    ax.text(cst_early.t_end + 0.08, y_early + 0.48, f"fertig {fmt_h(cst_last)} · {gain} min früher",
            va="center", fontsize=10, color=BLUE, fontweight="bold")

    ax.set_yticks([0, 1, 2, *range(3, 3 + len(blocks)), 3 + len(blocks), 4.4 + len(blocks)], rows, fontsize=10.5)
    ax.invert_yaxis()
    ax.set_xlim(t0, t1)
    ax.set_ylim(y + 0.7, -1.2)
    ax.set_xticks(range(int(t0), int(t1) + 1), [f"{h:02d}:00" for h in range(int(t0), int(t1) + 1)], fontsize=9.5)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color="#f1f5f9", zorder=0)
    ax.set_title(f"Ein typischer Tag in Kreis {district}: {hub.eup_day:.1f} Paletten, "
                 f"{hub.extra['stops']} Stopps, {sum(b.tours for b in blocks)} Touren",
                 fontsize=17, fontweight="bold", color=NAVY, loc="left", pad=14)
    note = (f"Flotte: {peak_vans} E-Lieferwagen 3.5 t (kein Nachtfahrverbot), {drivers} Fahrer in {len(plan)} Schichten, "
            f"Pausen nach Arbeitsgesetz. Hub-Team aus der Simulation: {staff} Personen, "
            f"{sim.metrics.on_time_stops} von {sim.metrics.planned_stops} Stopps pünktlich "
            f"(Minimum {sim.minimum_staff} Personen). Personalzeit Umschlag {hub.extra['staff_h']:.1f} h/Tag. "
            f"Modell v1.6.1, CST-Kostensätze, Vollkosten.")
    import textwrap
    fig.text(0.01, 0.012, "\n".join(textwrap.wrap(note, 190)), fontsize=9, color="#64748b")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    out = Path("docs/img") / f"betriebskonzept_kreis{district}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor="white")
    print(out, "| shifts:", [(fmt_h(sh["start"]), fmt_h(sh["end"]), sh["drivers"], sh["windows"]) for sh in plan],
          "| staff", staff, "min", sim.minimum_staff, "busy", fmt_h(min(busy)), fmt_h(max(peak)), fmt_h(max(busy)))
    return out


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
