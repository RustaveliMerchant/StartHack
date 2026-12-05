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
NAVY, INK, MUTED, GRID = "#0B1F3A", "#1B2B44", "#6B7A90", "#E6EAF0"
PRO, CON, CST, ROAD, GOLD = "#12A07A", "#E4572E", "#1F6FEB", "#B5651D", "#F2B705"
SCALE_COLORS = {"Kreis 7": "#1F6FEB", "Ganz Zürich": "#8B5CF6"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": GRID, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": INK, "axes.titleweight": "bold", "axes.titlesize": 15,
    "axes.titlecolor": NAVY, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.facecolor": "white", "savefig.dpi": 200, "savefig.bbox": "tight",
})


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
        ax.text(0.05, 0.88, name.upper(), color="#9FB3D1", fontsize=12, weight="bold", transform=ax.transAxes)
        ax.text(0.05, 0.6, f"{chf(kp['x_max'], 0)}", color="white", fontsize=54, weight="bold",
                transform=ax.transAxes)
        ax.text(0.05, 0.5, "CHF/EUP Margin für den Hauptlauf", color="#C9D6EA", fontsize=11,
                transform=ax.transAxes)
        tiles = [
            (f"{chf(kp['x_total'], 0)}", "CHF/EUP inkl. Mehrerlös und Erträgen"),
            (f"{chf(kp['x_per_year'] / 1e6, 1)} Mio.", "CHF/Jahr Budget für den Hauptlauf"),
            (f"−{kp['heavy_road_tours']}", "schwere LKW-Fahrten pro Tag"),
            (f"−{chf((kp['road_co2'] - kp['hub_co2']) / 1000, 1)} t", "CO₂e pro Tag (Betrieb)"),
        ]
        for i, (big, small) in enumerate(tiles):
            x, y = 0.05 + (i % 2) * 0.47, 0.3 - (i // 2) * 0.18
            ax.text(x, y, big, color=GOLD, fontsize=18, weight="bold", transform=ax.transAxes)
            ax.text(x, y - 0.055, small, color="#C9D6EA", fontsize=9, transform=ax.transAxes)
    fig.suptitle("Wie viel darf der Hauptlauf kosten, damit CST günstiger ist als der LKW?",
                 color=NAVY, fontsize=16, weight="bold", x=0.01, ha="left")
    subtitle(fig, f"Härkingen → Distributionshub, Vollkosten, Startwerte. EUP/Tag: Kreis 7 "
                  f"{chf(k['Kreis 7']['eup_day'], 1)}, ganz Zürich {chf(k['Ganz Zürich']['eup_day'], 1)}.")
    return save(fig, "01_kpis.png")


def chart_waterfall(name: str, kp: dict) -> str:
    hub = kp["hub_items"]
    steps = [("Strasse heute", kp["road"], "abs")]
    labels = {"Letzte Meile: Fahrt & Stunden": "Letzte Meile", "Hubfläche": "Hubfläche"}
    for item, v in sorted(hub.items(), key=lambda kv: -kv[1]):
        if v > 0.01:
            steps.append((labels.get(item, item.replace("DH: ", "").replace("Kommissionieren und letzte Meile beladen",
                                                                            "Kommissionieren")), -v, "rel"))
    steps.append(("Margin", kp["x_max"], "total"))
    steps += [("+ Zahlungs-\nbereitschaft", kp["wtp"], "rel"), ("+ Zusatz-\nerträge", kp["extras"], "rel"),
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
    ax.set_ylabel("CHF pro EUP")
    ax.set_title(f"{name}: Woher die Margin kommt", loc="left")
    ax.grid(axis="x", visible=False)
    fig.subplots_adjust(bottom=0.2)
    subtitle(fig, "Strassenkosten heute minus jede Kostenposition der CST-Kette (ohne Hauptlauf) = Margin. "
                  "Dazu Mehrerlös aus der Zahlungsbereitschaft und Zusatzerträge (Retouren, Leergut, Fläche).")
    return save(fig, f"02_wasserfall_{'kreis7' if name == 'Kreis 7' else 'zuerich'}.png")


def chart_pros_cons(findings: list[dict]) -> str:
    bad = [f for f in findings if f["d_k4"] is None]
    rows = sorted((f for f in findings if f["d_k4"] is not None and abs(f["d_k4"]) >= 0.5), key=lambda f: f["d_k4"])
    rows = bad + rows
    fig, ax = plt.subplots(figsize=(13, 0.42 * len(rows) + 1.6))
    y = range(len(rows))
    ax.barh(y, [f["d_k4"] or 0 for f in rows], color=[PRO if (f["d_k4"] or 0) > 0 else CON for f in rows], height=0.62, zorder=3,
            label="Kreis 7")
    ax.scatter([f["d_zh"] for f in rows], y, marker="D", s=26, color=SCALE_COLORS["Ganz Zürich"], zorder=4,
               label="Ganz Zürich")
    ax.set_yticks(list(y), [f["label"] for f in rows], fontsize=9.5)
    ax.axvline(0, color=INK, lw=1)
    for i, f in enumerate(rows):
        if f["d_k4"] is None:
            ax.text(-2.5, i, f"{list(SCALE_COLORS)[0]} nicht lieferfähig", va="center", ha="right", fontsize=8.5,
                    color=CON, weight="bold")
            continue
        pos = f["d_k4"] > 0
        edge = max(f["d_k4"], f["d_zh"] or 0) if pos else min(f["d_k4"], f["d_zh"] or 0)
        ax.text(edge + (2.5 if pos else -2.5), i, f"{f['d_k4']:+.1f}", va="center",
                ha="left" if pos else "right", fontsize=8.5, color=INK)
    ax.set_xlabel("Änderung von Margin in CHF/EUP (Balken: Kreis 7, Raute: ganz Zürich)")
    ax.set_title("Pro und Contra: was den Spielraum für CST vergrössert ▶ oder verkleinert ◀", loc="left")
    ax.legend(loc="lower right", frameon=False)
    ax.grid(axis="y", visible=False)
    subtitle(fig, "Jede Zeile ändert eine Annahme gegenüber den Startwerten (Zahlen: ±20 % aufwärts, sonst wie beschrieben).")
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
    ax.set_yticks(range(len(rows)), [r["label"] for r in rows], fontsize=9.5)
    ax.axvline(0, color=INK, lw=1)
    ax.set_xlabel(f"Änderung von Margin in CHF/EUP (Basis {chf(base, 1)})")
    ax.set_title(f"{name}: Impact der Variablen (−20 % hell · +20 % kräftig)", loc="left")
    ax.grid(axis="y", visible=False)
    subtitle(fig, "Eine Variable nach der anderen, Rest auf Startwerten. Grün = mehr Spielraum für CST.")
    return save(fig, f"04_impact_{'kreis7' if name == 'Kreis 7' else 'zuerich'}.png")


def chart_scale_compare(k: dict) -> str:
    fig, ax = plt.subplots(figsize=(11, 5))
    groups = [("Strasse", "road", ROAD), ("CST-Kette\n(ohne Hauptlauf)", "hub", CST), ("Margin", "x_max", NAVY),
              ("Margin inkl.\nErträgen", "x_total", PRO)]
    w = 0.36
    for j, (scale, kp) in enumerate(k.items()):
        for i, (_, key, _) in enumerate(groups):
            v = kp[key]
            ax.bar(i + (j - 0.5) * w, v, w * 0.95, color=SCALE_COLORS[scale], alpha=1 if j else 0.85, zorder=3,
                   label=scale if i == 0 else None)
            ax.text(i + (j - 0.5) * w, v + 2, chf(v, 0), ha="center", fontsize=9.5, weight="bold", color=INK)
    ax.set_xticks(range(len(groups)), [g[0] for g in groups])
    ax.set_ylabel("CHF pro EUP")
    ax.set_title("Skaleneffekt: Kreis 7 gegen ganz Zürich", loc="left")
    ax.legend(frameon=False)
    ax.grid(axis="x", visible=False)
    a, b = k["Kreis 7"], k["Ganz Zürich"]
    subtitle(fig, f"Ganz Zürich: {chf(b['eup_day'], 0)} statt {chf(a['eup_day'], 0)} EUP/Tag, "
                  f"{b['customers']} statt {a['customers']} Kunden. Der LKW wird pro EUP teurer (mehr Fläche, "
                  "mehr Stadtfahrt), die CST-Kette bleibt fast gleich.")
    return save(fig, "05_kreis7_vs_zuerich.png")


def chart_districts(rows: list[dict], whole: dict) -> str:
    rows = sorted(rows, key=lambda r: -(r["x_max"] or 0))
    fig, ax = plt.subplots(figsize=(12, 5))
    xs = range(len(rows))
    ax.bar(xs, [r["x_max"] or 0 for r in rows], color="#94A3B8", zorder=3)
    for i, r in enumerate(rows):
        ax.text(i, (r["x_max"] or 0) + 2, chf(r["x_max"], 0), ha="center", fontsize=9, color=INK)
    ax.axhline(whole["x_max"], color=SCALE_COLORS["Ganz Zürich"], lw=2.2, ls="--")
    ax.text(len(rows) - 0.5, whole["x_max"] + 3, f"ganz Zürich {chf(whole['x_max'], 0)}", ha="right",
            color=SCALE_COLORS["Ganz Zürich"], weight="bold")
    ax.set_xticks(list(xs), [f"Kreis {r['district']}" for r in rows], rotation=0, fontsize=9)
    ax.set_ylabel("Margin CHF/EUP")
    ax.set_title("Margin für jeden Kreis in Zürich", loc="left")
    ax.grid(axis="x", visible=False)
    subtitle(fig, "Pro Kreis eigener optimaler Distributionshub im Ring.")
    return save(fig, "06_kreise.png")


def chart_volume(curves: dict) -> str:
    fig, ax = plt.subplots(figsize=(11, 5))
    for scale, rows in curves.items():
        ax.plot([r["share"] for r in rows], [r["x_max"] for r in rows], "o-", lw=2.6, color=SCALE_COLORS[scale],
                label=scale, zorder=3)
    ax.set_xlabel("Teilnahme der Läden und Restaurants (%)")
    ax.set_ylabel("Margin CHF/EUP")
    ax.set_title("Mehr Kunden im selben Gebiet: wie sich der Spielraum verändert", loc="left")
    ax.legend(frameon=False)
    subtitle(fig, "Mehr Teilnahme = dichtere Touren für beide Ketten. Der Vorteil wächst vor allem mit der Fläche.")
    return save(fig, "07_volumen.png")


def chart_shippers(curves: dict) -> str:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, (scale, rows) in zip(axes, curves.items()):
        n = [r["n"] for r in rows]
        ax.plot(n, [r["x_separate"] for r in rows], "o-", lw=2.8, color=PRO, label="Strasse fährt getrennt (heute)")
        ax.plot(n, [r["x_pooled"] for r in rows], "o--", lw=2.2, color=CON, label="Strasse bündelt ebenfalls")
        ax.fill_between(n, [r["x_pooled"] for r in rows], [r["x_separate"] for r in rows], color=PRO, alpha=0.08)
        ax.set_title(scale, loc="left")
        ax.set_xlabel("Versender auf denselben Adressen")
        ax.set_xticks(n)
    axes[0].set_ylabel("Margin CHF/EUP")
    axes[0].legend(frameon=False, loc="center right")
    fig.suptitle("Bündelung ist der grösste Hebel, aber nur, solange die Grosshändler heute getrennt fahren",
                 color=NAVY, fontsize=15, weight="bold", x=0.01, ha="left")
    subtitle(fig, "Jeder weitere Versender bringt dieselbe Menge auf dieselben Adressen (cst/bundling.py).")
    return save(fig, "08_versender.png")


def chart_policy(rows: dict) -> str:
    k4, zh = rows["Kreis 7"], rows["Ganz Zürich"]
    order = sorted(range(len(k4)), key=lambda i: delta(k4[i]["x"], k4[i]["base"]) or 0)
    fig, ax = plt.subplots(figsize=(13, 0.62 * len(order) + 1.6))
    w = 0.38
    for j, (scale, data) in enumerate((("Kreis 7", k4), ("Ganz Zürich", zh))):
        vals = [delta(data[i]["x"], data[i]["base"]) for i in order]
        ys = [y + (0.5 - j) * w for y in range(len(order))]
        ax.barh(ys, [v or 0 for v in vals], w * 0.95, color=SCALE_COLORS[scale], zorder=3, label=scale)
        for y, v in zip(ys, vals):
            ax.text((v or 0) + (2 if (v or 0) >= 0 else -2), y, "nicht lieferfähig" if v is None else ("±0" if abs(v) < 0.5 else f"{v:+.0f}"),
                    va="center", ha="left" if (v or 0) >= 0 else "right", fontsize=8.5, color=INK)
    ax.set_yticks(range(len(order)), [k4[i]["label"] for i in order], fontsize=9.5)
    ax.axvline(0, color=INK, lw=1)
    ax.set_xlabel("Änderung von Margin in CHF/EUP")
    ax.set_title("Stadtpolitik als Hebel: Regulierungen und ihr Effekt auf den Spielraum", loc="left")
    ax.legend(frameon=False, loc="lower right")
    ax.grid(axis="y", visible=False)
    subtitle(fig, "Jede Massnahme einzeln gegenüber den Startwerten. Effekte über ±50 sind Schwelleneffekte "
                  "(Zeitfenster kippt) und als Grössenordnung zu lesen.")
    return save(fig, "09_politik.png")


def chart_package(rows: dict) -> str:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, (scale, data) in zip(axes, rows.items()):
        xs = range(len(data))
        vals = [r["x"] or 0 for r in data]
        ax.bar(xs, vals, color=[NAVY] + [PRO] * (len(data) - 1), zorder=3, width=0.65)
        for i, (r, v) in enumerate(zip(data, vals)):
            if r["x"] is None:
                ax.text(i, 8, "nicht\nlieferfähig", ha="center", va="bottom", weight="bold", color=CON, fontsize=9)
            else:
                ax.text(i, v + 3, chf(v, 0), ha="center", weight="bold", color=INK)
        ax.set_xticks(list(xs), [textwrap.fill(r["label"], 14) for r in data], fontsize=8.5)
        ax.set_title(scale, loc="left")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Margin CHF/EUP")
    fig.suptitle("Hebel kombinieren: Massnahmenpaket der Stadt Schritt für Schritt",
                 color=NAVY, fontsize=15, weight="bold", x=0.01, ha="left")
    fig.subplots_adjust(bottom=0.24)
    subtitle(fig, "Kumuliert von links nach rechts. Das Lieferfenster bis 06:30 ist ein Schwelleneffekt.")
    return save(fig, "10_massnahmenpaket.png")


def chart_levers(el: dict) -> str:
    """Which levers to push: effect of +20 % in the favourable direction, ranked."""
    rows = []
    for (key, label), r4, rz in zip(A.ELASTIC, el["Kreis 7"], el["Ganz Zürich"]):
        best4 = max((r4["high"] or r4["base"]) - r4["base"], (r4["low"] or r4["base"]) - r4["base"])
        bestz = max((rz["high"] or rz["base"]) - rz["base"], (rz["low"] or rz["base"]) - rz["base"])
        up4 = (r4["high"] or 0) - r4["base"] >= (r4["low"] or 0) - r4["base"]
        rows.append((label, best4, bestz, "erhöhen" if up4 else "senken"))
    rows = [r for r in rows if max(r[1], r[2]) > 0.3]
    rows.sort(key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(12, 0.45 * len(rows) + 1.6))
    y = range(len(rows))
    ax.barh([i + 0.2 for i in y], [r[1] for r in rows], 0.38, color=SCALE_COLORS["Kreis 7"], label="Kreis 7", zorder=3)
    ax.barh([i - 0.2 for i in y], [r[2] for r in rows], 0.38, color=SCALE_COLORS["Ganz Zürich"], label="Ganz Zürich",
            zorder=3)
    ax.set_yticks(list(y), [f"{r[0]}  ({r[3]})" for r in rows], fontsize=9.5)
    ax.set_xlabel("Gewinn an Margin bei 20 % Bewegung in die günstige Richtung (CHF/EUP)")
    ax.set_title("Was maximieren? Die Hebel nach Wirkung", loc="left")
    ax.legend(frameon=False, loc="lower right")
    ax.grid(axis="y", visible=False)
    subtitle(fig, "In Klammern die günstige Richtung. Grosse Hebel auf der Strassenseite sind Umfeld (Stau, Stoppzeit LKW), "
                  "auf der CST-Seite steuerbar (Stoppzeit, Beladen, Fahrzeug).")
    return save(fig, "11_hebel.png")


def chart_retail_volume(rt: dict, small: dict) -> str:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), gridspec_kw={"width_ratios": [1.1, 1]})
    chains = sorted(rt["chains"].items(), key=lambda kv: -kv[1]["eup"])
    bottom = 0.0
    palette = ["#1F6FEB", "#F2B705", "#E4572E", "#12A07A", "#8B5CF6", "#B5651D", "#6B7A90", "#0EA5E9", "#94A3B8"]
    ax1.bar(0, small["eup_day"], 0.6, color=SCALE_COLORS["Ganz Zürich"], zorder=3)
    ax1.text(0, small["eup_day"] + 40, f"{chf(small['eup_day'], 0)}", ha="center", weight="bold", color=INK)
    for i, (name, c) in enumerate(chains):
        ax1.bar(1, c["eup"], 0.6, bottom=bottom, color=palette[i % len(palette)], zorder=3,
                label=f"{name} ({c['stores']} Filiale{'n' if c['stores'] > 1 else ''})")
        bottom += c["eup"]
    ax1.text(1, bottom + 40, f"{chf(bottom, 0)}", ha="center", weight="bold", color=INK)
    ax1.set_xticks([0, 1], ["Kleinkunden\n(Läden, Restaurants)", "Grossverteiler\n(Filialen)"])
    ax1.set_ylabel("EUP pro Liefertag")
    ax1.set_ylim(0, bottom * 1.15)
    ax1.set_title(f"× {rt['eup_day'] / small['eup_day']:.0f} mehr Paletten", loc="left")
    ax1.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax1.grid(axis="x", visible=False)
    labels = ["Margin\nCHF/EUP", "Budget Hauptlauf\nTsd. CHF/Tag"]
    sv = [small["x_max"], small["x_max"] * small["eup_day"] / 1000]
    rv = [rt["x_max"], rt["budget_day"] / 1000]
    w = 0.36
    for i in range(2):
        ax2.bar(i - w / 2, sv[i], w * 0.95, color=SCALE_COLORS["Ganz Zürich"], zorder=3,
                label="Kleinkunden" if i == 0 else None)
        ax2.bar(i + w / 2, rv[i], w * 0.95, color=CST, zorder=3, label="Grossverteiler" if i == 0 else None)
        ax2.text(i - w / 2, sv[i] + 1.5, chf(sv[i], 0), ha="center", fontsize=10, weight="bold", color=INK)
        ax2.text(i + w / 2, rv[i] + 1.5, chf(rv[i], 0), ha="center", fontsize=10, weight="bold", color=INK)
    ax2.set_xticks([0, 1], labels)
    ax2.set_title("Wenig Marge pro Palette, grösstes Budget", loc="left")
    ax2.legend(frameon=False)
    ax2.grid(axis="x", visible=False)
    fig.suptitle("Neue Kundengruppe Grossverteiler (Coop, Migros, Denner, Aldi, Lidl …)", color=NAVY,
                 fontsize=15, weight="bold", x=0.01, ha="left")
    r = rt["inputs"]
    fig.subplots_adjust(bottom=0.2)
    subtitle(fig, f"Bedarf = {chf(r['population'], 0)} Einwohner × {1 + r['present_extra'] / 100:.2f} × "
                  f"{r['kg_person_day']:.1f} kg/Tag × {r['chain_share']:.0f} % ÷ {r['kg_per_eup']:.0f} kg/EUP × "
                  f"7/{r['delivery_days']:.0f}. Filialen: OpenStreetMap. Strassenbaseline 18-t-LKW, ganz Zürich, Startwerte.")
    return save(fig, "12_grossverteiler_volumen.png")


def chart_retail_hubs(rt: dict) -> str:
    from cst.geo import ZURICH_DISTRICTS, district_boundary

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6), gridspec_kw={"width_ratios": [1.15, 1]})
    for d in ZURICH_DISTRICTS:
        b = district_boundary(d)
        for ring in (b if isinstance(b[0][0], (list, tuple)) else [b]):
            ax1.plot([q[1] for q in ring], [q[0] for q in ring], color="#B8C2D0", lw=0.8, zorder=1)
    hub_names = [h[2] for h in rt["hub_points"]]
    colors = dict(zip(hub_names, (CST, CON, PRO, "#8B5CF6")))
    for lon, lat, e, hub in rt["points"]:
        ax1.scatter(lon, lat, s=8 + 9 * e, color=colors[hub], alpha=0.55, edgecolor="white", lw=0.4, zorder=3)
    for lon, lat, name, e in rt["hub_points"]:
        ax1.scatter(lon, lat, s=260, marker="s", color=NAVY, zorder=4)
        ax1.annotate(f"{name}\n{chf(e, 0)} EUP/Tag", (lon, lat), xytext=(8, -26), textcoords="offset points",
                     fontsize=9, color=NAVY, weight="bold")
    ax1.set_aspect(1 / 0.674)
    ax1.set_xticks([])
    ax1.set_yticks([])
    ax1.grid(False)
    for side in ("left", "bottom"):
        ax1.spines[side].set_visible(False)
    n_best = len(rt["hub_points"])
    ax1.set_title(f"{rt['stores']} Filialen, {'ein zentraler Hub reicht' if n_best == 1 else f'{n_best} Hubs'}",
                  loc="left")
    lims = rt["limits"]
    xs = range(len(lims))
    ax2.bar(xs, [lim["x_max"] or 0 for lim in lims], color=[CST, "#5B8FEF", "#9DBBF5"][:len(lims)], zorder=3)
    for i, lim in enumerate(lims):
        n = len(lim["hubs"])
        ax2.text(i, (lim["x_max"] or 0) + 0.4, f"{chf(lim['x_max'], 1)}\n{n} Hub{'s' if n > 1 else ''}",
                 ha="center", fontsize=10, weight="bold", color=INK)
    ax2.set_xticks(list(xs), ["Fläche\nunbegrenzt" if lim["limit"] == 0 else f"max.\n{chf(lim['limit'], 0)} m²"
                              for lim in lims])
    ax2.set_ylabel("Margin CHF/EUP")
    ax2.set_ylim(0, max(lim["x_max"] or 0 for lim in lims) * 1.3)
    ax2.set_title("Mehr Hubs nur bei knapper Fläche", loc="left")
    ax2.grid(axis="x", visible=False)
    fig.subplots_adjust(bottom=0.14)
    fig.suptitle("Grossverteiler: optimale Distributionshubs", color=NAVY, fontsize=15, weight="bold", x=0.01,
                 ha="left")
    subtitle(fig, f"Alle Kombinationen von 1–4 Kandidaten im Ring geprüft, Filiale → nächster Hub, Fixkosten "
                  f"{chf(rt['inputs']['hub_fixed_chf_day'], 0)} CHF/Tag je weiterem Standort. Bester Plan: "
                  f"{chf(sum(rt['area_m2']), 0)} m², {sum(rt['vehicles'])} E-LKW. Kreisgrösse ∝ Paletten/Tag.")
    return save(fig, "13_grossverteiler_hubs.png")


def hhmm(t):
    return f"{int(t):02d}:{int(round((t % 1) * 60)):02d}"


def chart_start_time(curves: dict, base_t: float) -> str:
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.4), sharey=True)
    for ax, (scale, rows) in zip(axes, curves.items()):
        ts = [r["t"] for r in rows]
        ok = [r for r in rows if r["feasible"]]
        ax.plot(ts, [r["road"] for r in rows], color=ROAD, lw=2.6, label="Strasse (LKW direkt)", zorder=3)
        ax.plot([r["t"] for r in ok], [r["hub"] for r in ok], "o-", color=CST, lw=2.6, ms=4,
                label="CST-Kette ohne Hauptlauf", zorder=3)
        ax.fill_between([r["t"] for r in ok], [r["hub"] for r in ok], [r["road"] for r in ok], color=PRO,
                        alpha=0.15, zorder=2, label="Margin = Spielraum Hauptlauf")
        last = ok[-1]
        bad = [r["t"] for r in rows if not r["feasible"]]
        if bad:
            ax.axvspan(min(bad) - 0.125, max(ts) + 0.125, color=CON, alpha=0.12, zorder=1)
            ax.text(min(bad) - 0.05, 12, "nicht\nlieferfähig", color=CON, weight="bold", fontsize=10)
        ax.axvline(base_t, color=MUTED, ls=":", lw=1.2)
        ax.text(base_t + 0.04, 5, "heute", color=MUTED, fontsize=9)
        #ax.annotate(f"letzte Startzeit {hhmm(last['t'])}\nMargin {chf(last['x_max'], 0)} CHF/EUP",
        #            (last["t"], (last["hub"] + last["road"]) / 2), xytext=(4.2, last["road"] - 25), textcoords="data",
        #            fontsize=9.5, color=NAVY, weight="bold", arrowprops=dict(arrowstyle="->", color=NAVY))
        first = ok[0]
        ax.text(first["t"] + 0.05, (first["hub"] + first["road"]) / 2, f"Margin {chf(first['x_max'], 0)}",
                color=PRO, weight="bold", fontsize=11)
        ax.set_xticks([t for t in ts if t == int(t)], [hhmm(t) for t in ts if t == int(t)])
        ax.set_xlim(min(ts) - 0.125, max(ts) + 0.125)
        ax.set_ylim(0, max(r["road"] for rs in curves.values() for r in rs) * 1.15)
        ax.set_title(scale, loc="left")
        ax.set_xlabel("Frühester Ladebeginn am Distributionshub")
    axes[0].set_ylabel("CHF pro EUP")
    axes[0].legend(frameon=False, loc="lower left", fontsize=9)
    fig.suptitle("Ab wann lohnt sich CST nicht mehr? Kosten je EUP nach Startzeit am Hub", color=NAVY,
                 fontsize=15, weight="bold", x=0.01, ha="left")
    fig.subplots_adjust(bottom=0.17)
    subtitle(fig, "Später starten = weniger Runden im Frühfenster = mehr Fahrzeuge. Kippt das Frühfenster (bis "
                  "07:00), kann die CST-Kette nicht mehr alle Kunden rechtzeitig beliefern. Strasse unverändert.")
    return save(fig, "14_startzeit.png")


INCOME_COLORS = {
    "Enge Zeitfenster": "#12A07A", "Emissionsfreie Lieferung": "#34C39A", "Nacht-/Frühlieferung (vor 07:00)": "#5FD6B2",
    "Verzicht auf Lager in der Stadt": "#9BE6CF", "Retouren": "#F2B705", "Leergut- und Ladungsträgermanagement": "#F7CF4D",
    "Vermietung von Hubflächen": "#FBE39A", "Dienstleistungen für Gemeinden": "#FDF1CC",
}


def chart_income(inc: dict) -> str:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5.8), gridspec_kw={"width_ratios": [1.35, 1]})
    names = list(inc)
    for y, scale in enumerate(names):
        d = inc[scale]
        left = 0.0
        parts = [("Deckt die CST-Kette", d["chain"], "#CBD5E1"), ("Kostenvorsprung zum LKW (Margin)", d["edge"], NAVY)]
        parts += [(k, v, INCOME_COLORS[k]) for k, v in d["services"].items()]
        parts += [(k, v, INCOME_COLORS[k]) for k, v in d["extras"].items()]
        for label, v, color in parts:
            if v <= 0.01:
                continue
            ax1.barh(y, v, left=left, color=color, height=0.55, zorder=3, label=label if y == 0 else None)
            if v > 8:
                ax1.text(left + v / 2, y, chf(v, 0), ha="center", va="center", fontsize=10, weight="bold",
                         color="white" if color == NAVY else INK)
            left += v
        ax1.text(left + 2, y, f"{chf(left, 0)} CHF/EUP", va="center", fontsize=10, weight="bold", color=INK)
        ax1.axvline(d["road"], ymin=0, ymax=1, color=ROAD, lw=0)  # keeps scale
        ax1.plot([d["road"]] * 2, [y - 0.38, y + 0.38], color=ROAD, lw=2.2, zorder=4)
        ax1.text(d["road"], y + 0.42, "Preis LKW heute", ha="center", fontsize=8, color=ROAD)
    ax1.set_yticks(range(len(names)), names)
    ax1.invert_yaxis()
    ax1.set_xlabel("CHF pro EUP")
    ax1.set_xlim(0, max(i["road"] + sum(i["services"].values()) + sum(i["extras"].values()) for i in inc.values()) * 1.18)
    ax1.set_title("Was eine Palette einbringt", loc="left")
    ax1.grid(axis="y", visible=False)
    ax1.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3)

    # yearly CHF above the chain cost, grouped by source
    groups = [("Kostenvorsprung\nzum LKW", lambda d: d["edge"]),
              ("Services\n(Zahlungs-\nbereitschaft)", lambda d: sum(d["services"].values())),
              ("Zusatz-\nerträge", lambda d: sum(d["extras"].values()))]
    w = 0.38
    for j, scale in enumerate(names):
        d = inc[scale]
        vals = [f(d) * d["eup_day"] * d["days"] / 1e6 for _, f in groups]
        xs = [i + (j - 0.5) * w for i in range(len(groups))]
        ax2.bar(xs, vals, w * 0.95, color=SCALE_COLORS[scale], zorder=3, label=scale)
        for x, v in zip(xs, vals):
            ax2.text(x, v + 0.12, f"{v:.1f}" if v >= 0.95 else f"{v * 1000:.0f} Tsd.", ha="center", fontsize=9,
                     weight="bold", color=INK)
    ax2.set_xticks(range(len(groups)), [g[0] for g in groups], fontsize=9)
    ax2.set_ylabel("Mio. CHF pro Jahr")
    ax2.set_title("Pro Jahr: der Vorsprung zum LKW trägt", loc="left")
    ax2.legend(frameon=False)
    ax2.grid(axis="x", visible=False)
    fig.suptitle("Was generiert Einkommen? Kostenvorsprung, Services und Zusatzerträge", color=NAVY, fontsize=15,
                 weight="bold", x=0.01, ha="left")
    fig.subplots_adjust(bottom=0.28, wspace=0.18)
    z = inc[names[-1]]
    subtitle(fig, f"Preis auf Strassenniveau: Versender zahlen, was der LKW heute kostet. Nicht verrechnet: Nutzen "
                  f"der Empfänger (Läden, Restaurants) von {chf(z['benefit'], 1)} CHF/EUP. "
                  "Emissionsfreie Lieferung: noch ohne Preisanker, Startwert 0.")
    return save(fig, "15_einkommen.png")


def chart_volume_total(vt: dict, base: dict, rt: dict | None) -> str:
    ncols = 3 if rt else 2
    fig, axes = plt.subplots(1, ncols, figsize=(16, 5.6), gridspec_kw={"width_ratios": [1, 1, 0.9][:ncols]})
    for ax, (scale, rows) in zip(axes, vt.items()):
        xs = range(len(rows))
        ax.bar(xs, [r["revenue_year"] / 1e6 for r in rows], 0.68, color="#CBD5E1", zorder=2,
               label="Umsatz zum LKW-Preis")
        ax.bar(xs, [r["budget_year"] / 1e6 for r in rows], 0.68, color=SCALE_COLORS[scale], zorder=3,
               label="davon Budget Hauptlauf")
        for i, r in enumerate(rows):
            ax.text(i + 0.36, r["revenue_year"] / 1e6, f"{r['revenue_year'] / 1e6:.1f}", ha="left", va="center",
                    fontsize=8, color=MUTED, rotation=90)
            ax.text(i, r["budget_year"] / 1e6 / 2, f"{r['budget_year'] / 1e6:.1f}", ha="center", fontsize=8.5,
                    color="white", weight="bold")
        ax.set_xticks(list(xs), [f"{r['share']} %" for r in rows])
        ax.set_xlabel("Teilnahme Läden und Restaurants")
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
        ax.set_title(f"{scale}: heute {chf(k['eup_day'], 0)} EUP/Tag", loc="left")
        if ax is axes[0]:
            ax.set_ylabel("Mio. CHF pro Jahr")
            h1, l1 = ax.get_legend_handles_labels()
            h2, l2 = tw.get_legend_handles_labels()
            ax.legend(h1 + h2, l1 + l2, frameon=False, fontsize=8.5, loc="upper left")
    if rt:
        ax = axes[-1]
        small = base["Ganz Zürich"]
        days = rt["budget_year"] / rt["budget_day"]
        sb = small["x_max"] * small["eup_day"] * days / 1e6
        rb = rt["budget_year"] / 1e6
        bars = [("Kleinkunden", small["x_max"], sb, SCALE_COLORS["Ganz Zürich"]),
                ("Gross-\nverteiler", rt["x_max"], rb, CST),
                ("Zusammen", (sb + rb) * 1e6 / days / (small["eup_day"] + rt["eup_day"]), sb + rb, NAVY)]
        for i, (lab, x, b, c) in enumerate(bars):
            ax.bar(i, b, 0.62, color=c, zorder=3)
            ax.text(i, b + 0.3, f"{b:.1f} Mio.", ha="center", weight="bold", color=INK, fontsize=10)
            ax.text(i, b / 2, f"{chf(x, 0)}\nCHF/EUP", ha="center", va="center", color="white", fontsize=9.5,
                    weight="bold")
        ax.set_xticks(range(3), [b[0] for b in bars])
        ax.set_ylim(0, (sb + rb) * 1.15)
        ax.set_title("Neue Kundengruppe: ganz Zürich", loc="left")
        ax.set_ylabel("Budget Hauptlauf, Mio. CHF pro Jahr")
        ax.grid(axis="x", visible=False)
    fig.suptitle("Mehr Kunden: Margin pro EUP sinkt, Umsatz und Budget pro Jahr steigen", color=NAVY, fontsize=15,
                 weight="bold", x=0.01, ha="left")
    fig.subplots_adjust(bottom=0.17, wspace=0.42)
    subtitle(fig, "Umsatz = Strassenkosten je EUP × EUP/Tag × Betriebstage (Preis auf heutigem LKW-Niveau). "
                  "Budget Hauptlauf = Margin × EUP/Tag × Betriebstage. Kundengruppen: Grafik 18.")
    return save(fig, "16_mehr_kunden_umsatz.png")




def chart_revenue_groups(base: dict, rt: dict) -> str:
    small = base["Ganz Zürich"]
    days = rt["budget_year"] / rt["budget_day"]
    groups = [("Kleinkunden\n(Läden, Restaurants)", small["road"], small["hub"], small["x_max"], small["eup_day"],
               SCALE_COLORS["Ganz Zürich"]),
              ("Grossverteiler\n(Filialen)", rt["road"], rt["hub"], rt["x_max"], rt["eup_day"], CST)]
    rows = [(lab, road * e * days / 1e6, hub * e * days / 1e6, x * e * days / 1e6, x, e, c)
            for lab, road, hub, x, e, c in groups]
    tot = tuple(sum(r[i] for r in rows) for i in (1, 2, 3))
    e_all = sum(r[5] for r in rows)
    rows.append(("Zusammen", *tot, tot[2] * 1e6 / days / e_all, e_all, NAVY))
    fig, ax = plt.subplots(figsize=(11, 6))
    for i, (lab, umsatz, chain, margin, x, e, c) in enumerate(rows):
        ax.bar(i, chain, 0.6, bottom=margin, color="#CBD5E1", zorder=3, label="Deckt die CST-Kette" if i == 0 else None)
        ax.bar(i, margin, 0.6, color=c, zorder=3)
        ax.text(i, umsatz + 0.6, f"{chf(umsatz, 1)} Mio.", ha="center", weight="bold", color=INK, fontsize=12)
        ax.text(i, margin / 2, f"Margin\n{chf(margin, 1)} Mio.\n{chf(x, 0)} CHF/EUP", ha="center", va="center",
                color="white", weight="bold", fontsize=10)
    ax.set_xticks(range(len(rows)), [f"{r[0]}\n{chf(r[5], 0)} EUP/Tag" for r in rows])
    fig.subplots_adjust(bottom=0.2)
    ax.set_ylabel("Mio. CHF pro Jahr")
    ax.set_ylim(0, tot[0] * 1.12)
    ax.set_title("Umsatz nach Kundengruppe", loc="left")
    ax.legend(frameon=False, loc="upper left")
    ax.grid(axis="x", visible=False)
    subtitle(fig, f"Ganz Zürich. Umsatz = Strassenkosten je EUP × EUP/Tag × {days:.0f} Tage (Preis auf heutigem LKW-Niveau). "
                  "Margin = Strasse − CST-Kette ohne Hauptlauf =\nBudget für den Hauptlauf. Grossverteiler: eigene Hubplanung (Grafik 12).")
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
        slices = [("Lieferung", d["road"] + services, NAVY)]
        colors = {"Retouren": GOLD, "Leergut- und Ladungsträgermanagement": CON, "Vermietung von Hubflächen": PRO}
        slices += [(k, v, colors.get(k, MUTED)) for k, v in d["extras"].items() if v > 0.005]
        total = sum(v for _, v, _ in slices)
        wedges, _ = ax.pie([v for _, v, _ in slices], colors=[c for _, _, c in slices], startangle=90,
                           counterclock=False, wedgeprops=dict(width=0.36, edgecolor="white", linewidth=2))
        ax.text(0, 0.08, f"{chf(total, 0)}", ha="center", va="center", fontsize=30, weight="bold", color=NAVY)
        ax.text(0, -0.17, "CHF pro EUP", ha="center", va="center", fontsize=11, color=MUTED)
        ax.set_title(scale, loc="center")
        ax.legend(wedges, [f"{lab}: {chf(v, 2)} CHF ({v / total:.1%})" for lab, v, _ in slices],
                  loc="upper center", bbox_to_anchor=(0.5, 0.02), frameon=False, fontsize=10)
        extra = sum(d["extras"].values())
        ax.annotate(f"Zusatzerträge\n{chf(extra, 2)} CHF ({extra / total:.1%})", xy=(0.12, 0.99), xytext=(0.75, 1.12),
                    fontsize=10, weight="bold", color=CON, arrowprops=dict(arrowstyle="->", color=CON))
    fig.suptitle("Einkommensquellen pro Europalette", color=NAVY, fontsize=15, weight="bold", x=0.01, ha="left")
    fig.subplots_adjust(bottom=0.2, top=0.86)
    subtitle(fig, "Lieferung = Preis auf heutigem LKW-Niveau plus Aufpreise für Services (Zeitfenster, Frühlieferung). "
                  "Zusatzerträge netto: Ertrag minus Zusatzkosten. Dienstleistungen für Gemeinden: Startwert 0."
             if only is None else
             "Lieferung = Preis auf heutigem LKW-Niveau plus Aufpreise für Services.\n"
             "Zusatzerträge netto: Ertrag minus Zusatzkosten. Dienstleistungen für Gemeinden: Startwert 0.")
    return save(fig, "17_einkommen_pie.png" if only is None else f"17{'ab'[list(inc).index(only)]}_einkommen_pie_{slug(only)}.png")


SWEEP_CFG = {
    "stop_time_min": dict(xlabel="Fixe Zeit pro Stopp auf der letzten Meile (min)", file="19_stoppzeit", unit="min",
                          title="Einfluss der Stoppzeit",
                          note="Reglerbereich 2–30 min, hier bis 60 min gerechnet. Der LKW hat eine eigene Stoppzeit und bleibt gleich."),
    "load_time_lm": dict(xlabel="Beladen pro Tour am Hub (min)", file="20_beladen", unit="min",
                         title="Beladen am Hub: schneller ist besser, zu langsam kippt das Frühfenster",
                         note="Beladen pro Tour verlängert jede Runde; ab der Grenze passen nicht mehr alle Touren ins Frühfenster."),
    "__eup_factor": dict(xlabel="Paletten je Kunde und Tag (EUP)", file="21_paletten_je_kunde", unit="EUP",
                         title="Paletten je Kunde: mehr Menge senkt die CST-Kosten, hilft aber vor allem dem LKW",
                         note="Läden und Restaurants gemeinsam skaliert; die LKW-Kosten ändern sich mit der Menge. "
                              "Y-Achse bei 300 abgeschnitten."),
}
EUP_XMAX = {"Ganz Zürich": 10}  # every other (small) area: 8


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
                    label="LKW bei gleicher Menge je Kunde", zorder=3)
            road_line = [r["road"] for r in ok]
        else:
            road_today = rows[0]["road"]
            road_line = [road_today] * len(ok)
            ax.axhline(road_today, color=ROAD, lw=2.6, zorder=3, label="LKW heute")
            ax.text(0.01, road_today + 4, f"LKW heute {chf(road_today, 0)} CHF/EUP", transform=ax.get_yaxis_transform(),
                    ha="left", va="bottom", color=ROAD, weight="bold", fontsize=10)
        ax.plot(xs, hub, "o-", color=CST, lw=2.6, ms=3.5, zorder=4, label="CST-Kette ohne Hauptlauf")
        ax.fill_between(xs, hub, road_line, where=[h <= r for h, r in zip(hub, road_line)], color=PRO, alpha=0.15,
                        interpolate=True, label="Margin (CST günstiger)", zorder=2)
        if any(h > r for h, r in zip(hub, road_line)):
            ax.fill_between(xs, hub, road_line, where=[h > r for h, r in zip(hub, road_line)], color=CON,
                            alpha=0.18, interpolate=True, label="CST teurer als LKW", zorder=2)
        if key == "stop_time_min":
            ax.axvline(bx, color=MUTED, ls=":", lw=1.3)
            ax.text(bx + 0.8, 0.97, f"{chf(bx, 0)} min: festgelegter Wert\nfür alle Rechnungen", va="top",
                    transform=ax.get_xaxis_transform(), color=MUTED, fontsize=9, weight="bold")
        elif key == "__eup_factor":
            ax.axvline(bx, color=MUTED, ls=":", lw=1.3)
            ax.text(bx + 0.12, 6, f"heute: {chf(bx, 2)} EUP je Kunde", va="bottom", color=NAVY, fontsize=9,
                    weight="bold")
            knee = next((a for a, c in zip(ok, ok[1:]) if (a["hub"] - c["hub"]) / (c["x"] - a["x"]) < 2), None)
            if knee:
                ax.axvspan(knee["x"], max(xs) * 1.05, color=GRID, alpha=0.6, zorder=1,
                           label="< 2 CHF/EUP Ersparnis pro zusätzliche Palette")
        if key != "__eup_factor":
            cross = _crossing(rows)
            if cross:
                ax.axvline(cross, color=CON, lw=1.8)
                ax.text(cross, 8, f"ab {chf(cross, 0)} {cfg['unit']} teurer als LKW ", color=CON, weight="bold",
                        fontsize=9.5, ha="right")
            bad = [r["x"] for r in rows if not r["feasible"]]
            if bad:
                right = 120 if key == "load_time_lm" else max(r["x"] for r in rows) + 2.5
                ax.axvspan(min(bad) - 2.5, right, color=CON, alpha=0.12, zorder=1)
                if key == "load_time_lm":
                    narrow = right - min(bad) < 25
                    ax.text((min(bad) - 2.5 + right) / 2, 150 if narrow else 45, "nicht mehr\nlieferfähig",
                            ha="center", va="center" if narrow else "baseline", rotation=90 if narrow else 0,
                            color=CON, weight="bold", fontsize=9.5)
                else:
                    ax.text(min(bad), 45, f" ab {chf(min(bad), 0)} {cfg['unit']}\n nicht\n lieferfähig",
                            color=CON, weight="bold", fontsize=9.5)
        ax.set_title(scale, loc="left")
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
    axes[0].set_ylabel("CHF pro EUP")
    handles = {}
    for ax in axes:
        for h, lab in zip(*ax.get_legend_handles_labels()):
            handles.setdefault(lab, h)
    fig.legend(list(handles.values()), list(handles), loc="lower center", ncol=3 if only else 4, frameon=False,
               fontsize=9, bbox_to_anchor=(0.5, 0.06))
    fig.suptitle(cfg["title"], color=NAVY, fontsize=15, weight="bold", x=0.01, ha="left")
    fig.subplots_adjust(bottom=0.3 if only else 0.27, top=0.86)
    note = cfg["note"] + " CST-Kette ohne Hauptlauf; Differenz zum LKW = Margin für den Hauptlauf."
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
                          ("hub", "CST-Kette ohne Hauptlauf CHF/EUP", 2), ("x_max", "X max CHF/EUP", 2),
                          ("wtp", "+ Zahlungsbereitschaft CHF/EUP", 2), ("extras", "+ Zusatzerträge CHF/EUP", 2),
                          ("x_total", "X max inkl. Mehrerlös und Zusatzerträgen", 2),
                          ("x_per_year", "Budget Hauptlauf CHF/Jahr", 0), ("hub_tours", "Touren CST/Tag", 0),
                          ("road_tours", "Touren Strasse/Tag", 0), ("heavy_road_tours", "Schwere LKW-Fahrten/Tag", 0),
                          ("road_co2", "CO₂e Strasse kg/Tag", 0), ("hub_co2", "CO₂e CST letzte Meile kg/Tag", 1),
                          ("hub_lead", "Durchlaufzeit CST h", 2), ("road_lead", "Durchlaufzeit Strasse h", 2)):
        lines.append(f"| {label} | {chf(k['Kreis 7'][key], d)} | {chf(k['Ganz Zürich'][key], d)} |")
    lines += ["", "## Pro und Contra (ΔX max CHF/EUP)", "", "| Änderung | Kreis 7 | Ganz Zürich |", "|---|---:|---:|"]
    for f in sorted(data["findings"], key=lambda f: -(f["d_k4"] or 0)):
        lines.append(f"| {f['label']} | {chf(f['d_k4'], 2)} | {chf(f['d_zh'], 2)} |")
    lines += ["", "## Politische Hebel (ΔX max CHF/EUP)", "", "| Massnahme | Begründung | Kreis 7 | Ganz Zürich |",
              "|---|---|---:|---:|"]
    for a, b in zip(data["policy"]["Kreis 7"], data["policy"]["Ganz Zürich"]):
        lines.append(f"| {a['label']} | {a['why']} | {chf(delta(a['x'], a['base']))} | {chf(delta(b['x'], b['base']))} |")
    lines += ["", "## Versender auf denselben Adressen (X max CHF/EUP)", "",
              "| Versender | Kreis 7 getrennt | Kreis 7 Strasse gebündelt | Zürich getrennt | Zürich Strasse gebündelt |",
              "|---:|---:|---:|---:|---:|"]
    for a, b in zip(data["shippers"]["Kreis 7"], data["shippers"]["Ganz Zürich"]):
        lines.append(f"| {a['n']} | {chf(a['x_separate'])} | {chf(a['x_pooled'])} | {chf(b['x_separate'])} | "
                     f"{chf(b['x_pooled'])} |")
    lines += ["", "## Kreise einzeln", "", "| Kreis | Kunden | EUP/Tag | Strasse | CST | X max |",
              "|---:|---:|---:|---:|---:|---:|"]
    for r in data["districts"]:
        lines.append(f"| {r['district']} | {r['customers']} | {chf(r['eup_day'], 1)} | {chf(r['road'])} | "
                     f"{chf(r['hub'])} | {chf(r['x_max'])} |")
    rt = data.get("retail")
    if rt:
        lines += ["", "## Grossverteiler (ganz Zürich)", "", "| Kennzahl | Wert |", "|---|---:|",
                  f"| Filialen | {rt['stores']} |", f"| EUP/Liefertag | {chf(rt['eup_day'], 0)} |",
                  f"| Strasse CHF/EUP | {chf(rt['road'])} |", f"| CST-Kette ohne Hauptlauf CHF/EUP | {chf(rt['hub'])} |",
                  f"| X max CHF/EUP | {chf(rt['x_max'])} |", f"| Budget Hauptlauf CHF/Liefertag | {chf(rt['budget_day'], 0)} |",
                  f"| CO₂e Strasse kg/Tag | {chf(rt['road_co2'], 0)} |", f"| CO₂e CST letzte Meile kg/Tag | {chf(rt['hub_co2'], 0)} |",
                  "", "| Max. Fläche je Hub | Beste Lösung | Hub CHF/EUP | X max CHF/EUP |", "|---|---|---:|---:|"]
        for lim in rt["limits"]:
            lines.append(f"| {'unbegrenzt' if lim['limit'] == 0 else chf(lim['limit'], 0) + ' m²'} | "
                         f"{' + '.join(lim['hubs'])} | {chf(lim['hub'])} | {chf(lim['x_max'])} |")
    if "start_time" in data:
        lines += ["", "## Ladebeginn am Distributionshub (X max CHF/EUP)", "", "| Start | Kreis 7 | Ganz Zürich |",
                  "|---|---:|---:|"]
        for a, b in zip(data["start_time"]["Kreis 7"], data["start_time"]["Ganz Zürich"]):
            fmt = lambda r: chf(r["x_max"]) if r["feasible"] else "nicht lieferfähig"
            lines.append(f"| {hhmm(a['t'])} | {fmt(a)} | {fmt(b)} |")
        lines += ["", "## Einkommen je EUP (CHF/EUP)", "", "| Quelle | Kreis 7 | Ganz Zürich |", "|---|---:|---:|"]
        a, b = data["income"]["Kreis 7"], data["income"]["Ganz Zürich"]
        for label, key in (("Deckt die CST-Kette", "chain"), ("Kostenvorsprung zum LKW (X max)", "edge")):
            lines.append(f"| {label} | {chf(a[key])} | {chf(b[key])} |")
        for grp in ("services", "extras"):
            for k_ in a[grp]:
                lines.append(f"| {k_} | {chf(a[grp][k_])} | {chf(b[grp][k_])} |")
        lines.append(f"| Nutzen Empfänger (nicht verrechnet) | {chf(a['benefit'])} | {chf(b['benefit'])} |")
        lines += ["", "## Mehr Kunden: pro EUP gegen pro Jahr", "",
                  "| Gebiet | Teilnahme | EUP/Tag | X max CHF/EUP | Umsatz Mio. CHF/Jahr | Budget Hauptlauf Mio. CHF/Jahr |",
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
            ("pros", "Pro und Contra", "Alle Erkenntnisse mit ihrem Effekt auf X max."),
            ("imp_k4", "Impact der Variablen · Kreis 7", "±20 % je Variable."),
            ("imp_zh", "Impact der Variablen · ganz Zürich", "±20 % je Variable."),
            ("levers", "Was maximieren", "Die Hebel nach Wirkung, mit günstiger Richtung."),
            ("scale", "Skaleneffekt", "Kreis 7 gegen ganz Zürich."),
            ("districts", "Alle Kreise einzeln", "Wo CST am meisten Spielraum hat."),
            ("volume", "Mehr Kunden", "X max über der Teilnahme."),
            ("shippers", "Bündelung mehrerer Versender", "Der grösste Hebel und sein grösstes Risiko."),
            ("policy", "Stadtpolitik als Hebel", "Regulierungen und ihr Effekt."),
            ("package", "Massnahmenpaket", "Hebel kombiniert."),
            ("retail_volume", "Neue Kundengruppe Grossverteiler", "Paletten pro Tag und Budget für den Hauptlauf."),
            ("retail_hubs", "Grossverteiler: optimale Hubs", "Standorte, Zuordnung der Filialen und Flächengrenze."),
            ("start", "Ab wann lohnt es sich nicht mehr?", "Kosten je EUP nach Ladebeginn am Distributionshub."),
            ("income", "Was generiert Einkommen?", "Kostenvorsprung zum LKW, Services und Zusatzerträge."),
            ("volume_total", "Mehr Kunden, mehr Umsatz", "X max pro EUP sinkt, das Jahresbudget steigt."),
            ("income_pie", "Einkommensquellen pro Europalette", "Lieferung und Zusatzerträge."),
            *((f"income_pie_{slug(sc)}", f"Einkommensquellen pro Europalette · {sc}", "Einzeln.") for sc in A.SCALES),
            ("revenue_groups", "Umsatz nach Kundengruppe", "Kleinkunden und Grossverteiler, ganz Zürich."),
            ("sweep_stop_time_min", "Stoppzeit letzte Meile", "Kosten je EUP über der Stoppzeit, mit LKW als Grenze."),
            *((f"sweep_stop_time_min_{slug(sc)}", f"Stoppzeit · {sc}", "Einzeln.") for sc in A.SCALES),
            ("sweep_load_time_lm", "Beladen am Hub", "Kosten je EUP über der Beladezeit, mit LKW als Grenze."),
            ("sweep___eup_factor", "Paletten je Kunde", "Kosten je EUP über der Menge je Kunde, CST und LKW."),
            *((f"sweep___eup_factor_{slug(sc)}", f"Paletten je Kunde · {sc}", "Einzeln.") for sc in A.SCALES),
        ) if key in images)
    html = f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CST Pitch · Erkenntnisse</title>
<style>
 body{{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#F4F6FA;color:{INK}}}
 header{{background:linear-gradient(120deg,{NAVY},#1F3B6B);color:#fff;padding:48px 6vw 40px}}
 header h1{{margin:0 0 8px;font-size:clamp(26px,4vw,44px)}} header p{{margin:0;color:#C9D6EA;max-width:70ch}}
 .hero{{display:flex;flex-wrap:wrap;gap:16px;margin-top:28px}}
 .tile{{background:rgba(255,255,255,.08);border-radius:14px;padding:16px 20px;min-width:180px}}
 .tile b{{display:block;font-size:34px;color:{GOLD}}} .tile span{{color:#C9D6EA;font-size:13px}}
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
 <div class="tile"><b>{chf(a['x_max'], 0)}</b><span>CHF/EUP X max · Kreis 7</span></div>
 <div class="tile"><b>{chf(b['x_max'], 0)}</b><span>CHF/EUP X max · ganz Zürich</span></div>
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
           for k in ("stop_time_min", "__eup_factor") for sc in sweeps[k]},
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
