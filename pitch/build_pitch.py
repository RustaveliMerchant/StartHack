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
SCALE_COLORS = {"Kreis 4": "#1F6FEB", "Ganz Zürich": "#8B5CF6"}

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
        ax.text(0.05, 0.5, "CHF/EUP Spielraum für den Hauptlauf (X max)", color="#C9D6EA", fontsize=11,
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
    subtitle(fig, f"Härkingen → Distributionshub, Vollkosten, Startwerte. EUP/Tag: Kreis 4 "
                  f"{chf(k['Kreis 4']['eup_day'], 1)}, ganz Zürich {chf(k['Ganz Zürich']['eup_day'], 1)}.")
    return save(fig, "01_kpis.png")


def chart_waterfall(name: str, kp: dict) -> str:
    hub = kp["hub_items"]
    steps = [("Strasse heute", kp["road"], "abs")]
    labels = {"Letzte Meile: Fahrt & Stunden": "Letzte Meile", "Hubfläche": "Hubfläche"}
    for item, v in sorted(hub.items(), key=lambda kv: -kv[1]):
        if v > 0.01:
            steps.append((labels.get(item, item.replace("DH: ", "").replace("Kommissionieren und letzte Meile beladen",
                                                                            "Kommissionieren")), -v, "rel"))
    steps.append(("X max", kp["x_max"], "total"))
    steps += [("+ Zahlungs-\nbereitschaft", kp["wtp"], "rel"), ("+ Zusatz-\nerträge", kp["extras"], "rel"),
              ("Total", kp["x_total"], "total")]
    fig, ax = plt.subplots(figsize=(13, 5.6))
    level = 0.0
    for i, (lab, v, kind) in enumerate(steps):
        if kind in ("abs", "total"):
            bottom, height, color = 0, v, ROAD if kind == "abs" else (NAVY if lab == "X max" else CST)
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
    ax.set_title(f"{name}: Woher der Spielraum X max kommt", loc="left")
    ax.grid(axis="x", visible=False)
    subtitle(fig, "Strassenkosten heute minus jede Kostenposition der CST-Kette (ohne Hauptlauf) = X max. "
                  "Dazu Mehrerlös aus der Zahlungsbereitschaft und Zusatzerträge (Retouren, Leergut, Fläche).")
    return save(fig, f"02_wasserfall_{'kreis4' if name == 'Kreis 4' else 'zuerich'}.png")


def chart_pros_cons(findings: list[dict]) -> str:
    rows = [f for f in findings if f["d_k4"] is not None and abs(f["d_k4"]) >= 0.5]
    rows.sort(key=lambda f: f["d_k4"])
    fig, ax = plt.subplots(figsize=(13, 0.42 * len(rows) + 1.6))
    y = range(len(rows))
    ax.barh(y, [f["d_k4"] for f in rows], color=[PRO if f["d_k4"] > 0 else CON for f in rows], height=0.62, zorder=3,
            label="Kreis 4")
    ax.scatter([f["d_zh"] for f in rows], y, marker="D", s=26, color=SCALE_COLORS["Ganz Zürich"], zorder=4,
               label="Ganz Zürich")
    ax.set_yticks(list(y), [f["label"] for f in rows], fontsize=9.5)
    ax.axvline(0, color=INK, lw=1)
    for i, f in enumerate(rows):
        pos = f["d_k4"] > 0
        edge = max(f["d_k4"], f["d_zh"] or 0) if pos else min(f["d_k4"], f["d_zh"] or 0)
        ax.text(edge + (2.5 if pos else -2.5), i, f"{f['d_k4']:+.1f}", va="center",
                ha="left" if pos else "right", fontsize=8.5, color=INK)
    ax.set_xlabel("Änderung von X max in CHF/EUP (Balken: Kreis 4, Raute: ganz Zürich)")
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
    ax.set_xlabel(f"Änderung von X max in CHF/EUP (Basis {chf(base, 1)})")
    ax.set_title(f"{name}: Impact der Variablen (−20 % hell · +20 % kräftig)", loc="left")
    ax.grid(axis="y", visible=False)
    subtitle(fig, "Eine Variable nach der anderen, Rest auf Startwerten. Grün = mehr Spielraum für CST.")
    return save(fig, f"04_impact_{'kreis4' if name == 'Kreis 4' else 'zuerich'}.png")


def chart_scale_compare(k: dict) -> str:
    fig, ax = plt.subplots(figsize=(11, 5))
    groups = [("Strasse", "road", ROAD), ("CST-Kette\n(ohne Hauptlauf)", "hub", CST), ("X max", "x_max", NAVY),
              ("X max inkl.\nErträgen", "x_total", PRO)]
    w = 0.36
    for j, (scale, kp) in enumerate(k.items()):
        for i, (_, key, _) in enumerate(groups):
            v = kp[key]
            ax.bar(i + (j - 0.5) * w, v, w * 0.95, color=SCALE_COLORS[scale], alpha=1 if j else 0.85, zorder=3,
                   label=scale if i == 0 else None)
            ax.text(i + (j - 0.5) * w, v + 2, chf(v, 0), ha="center", fontsize=9.5, weight="bold", color=INK)
    ax.set_xticks(range(len(groups)), [g[0] for g in groups])
    ax.set_ylabel("CHF pro EUP")
    ax.set_title("Skaleneffekt: Kreis 4 gegen ganz Zürich", loc="left")
    ax.legend(frameon=False)
    ax.grid(axis="x", visible=False)
    a, b = k["Kreis 4"], k["Ganz Zürich"]
    subtitle(fig, f"Ganz Zürich: {chf(b['eup_day'], 0)} statt {chf(a['eup_day'], 0)} EUP/Tag, "
                  f"{b['customers']} statt {a['customers']} Kunden. Der LKW wird pro EUP teurer (mehr Fläche, "
                  "mehr Stadtfahrt), die CST-Kette bleibt fast gleich.")
    return save(fig, "05_kreis4_vs_zuerich.png")


def chart_districts(rows: list[dict], whole: dict) -> str:
    rows = sorted(rows, key=lambda r: -(r["x_max"] or 0))
    fig, ax = plt.subplots(figsize=(12, 5))
    xs = range(len(rows))
    colors = [SCALE_COLORS["Kreis 4"] if r["district"] == 4 else "#94A3B8" for r in rows]
    ax.bar(xs, [r["x_max"] or 0 for r in rows], color=colors, zorder=3)
    for i, r in enumerate(rows):
        ax.text(i, (r["x_max"] or 0) + 2, chf(r["x_max"], 0), ha="center", fontsize=9, color=INK)
    ax.axhline(whole["x_max"], color=SCALE_COLORS["Ganz Zürich"], lw=2.2, ls="--")
    ax.text(len(rows) - 0.5, whole["x_max"] + 3, f"ganz Zürich {chf(whole['x_max'], 0)}", ha="right",
            color=SCALE_COLORS["Ganz Zürich"], weight="bold")
    ax.set_xticks(list(xs), [f"Kreis {r['district']}" for r in rows], rotation=0, fontsize=9)
    ax.set_ylabel("X max CHF/EUP")
    ax.set_title("Jeder Kreis einzeln: wo CST den grössten Spielraum hat", loc="left")
    ax.grid(axis="x", visible=False)
    subtitle(fig, "Pro Kreis eigener optimaler Distributionshub im Ring. Grau = übrige Kreise, blau = Kreis 4.")
    return save(fig, "06_kreise.png")


def chart_volume(curves: dict) -> str:
    fig, ax = plt.subplots(figsize=(11, 5))
    for scale, rows in curves.items():
        ax.plot([r["share"] for r in rows], [r["x_max"] for r in rows], "o-", lw=2.6, color=SCALE_COLORS[scale],
                label=scale, zorder=3)
    ax.set_xlabel("Teilnahme der Läden und Restaurants (%)")
    ax.set_ylabel("X max CHF/EUP")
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
    axes[0].set_ylabel("X max CHF/EUP")
    axes[0].legend(frameon=False, loc="center right")
    fig.suptitle("Bündelung ist der grösste Hebel, aber nur, solange die Grosshändler heute getrennt fahren",
                 color=NAVY, fontsize=15, weight="bold", x=0.01, ha="left")
    subtitle(fig, "Jeder weitere Versender bringt dieselbe Menge auf dieselben Adressen (cst/bundling.py).")
    return save(fig, "08_versender.png")


def chart_policy(rows: dict) -> str:
    k4, zh = rows["Kreis 4"], rows["Ganz Zürich"]
    order = sorted(range(len(k4)), key=lambda i: delta(k4[i]["x"], k4[i]["base"]) or 0)
    fig, ax = plt.subplots(figsize=(13, 0.62 * len(order) + 1.6))
    w = 0.38
    for j, (scale, data) in enumerate((("Kreis 4", k4), ("Ganz Zürich", zh))):
        vals = [delta(data[i]["x"], data[i]["base"]) for i in order]
        ys = [y + (0.5 - j) * w for y in range(len(order))]
        ax.barh(ys, [v or 0 for v in vals], w * 0.95, color=SCALE_COLORS[scale], zorder=3, label=scale)
        for y, v in zip(ys, vals):
            ax.text((v or 0) + (2 if (v or 0) >= 0 else -2), y, "nicht lieferfähig" if v is None else ("±0" if abs(v) < 0.5 else f"{v:+.0f}"),
                    va="center", ha="left" if (v or 0) >= 0 else "right", fontsize=8.5, color=INK)
    ax.set_yticks(range(len(order)), [k4[i]["label"] for i in order], fontsize=9.5)
    ax.axvline(0, color=INK, lw=1)
    ax.set_xlabel("Änderung von X max in CHF/EUP")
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
        for i, v in enumerate(vals):
            ax.text(i, v + 3, chf(v, 0), ha="center", weight="bold", color=INK)
        ax.set_xticks(list(xs), [r["label"].replace(" ", "\n", 2) for r in data], fontsize=8.5)
        ax.set_title(scale, loc="left")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("X max CHF/EUP")
    fig.suptitle("Hebel kombinieren: Massnahmenpaket der Stadt Schritt für Schritt",
                 color=NAVY, fontsize=15, weight="bold", x=0.01, ha="left")
    subtitle(fig, "Kumuliert von links nach rechts. Das Lieferfenster bis 06:30 ist ein Schwelleneffekt.")
    return save(fig, "10_massnahmenpaket.png")


def chart_levers(el: dict) -> str:
    """Which levers to push: effect of +20 % in the favourable direction, ranked."""
    rows = []
    for (key, label), r4, rz in zip(A.ELASTIC, el["Kreis 4"], el["Ganz Zürich"]):
        best4 = max((r4["high"] or r4["base"]) - r4["base"], (r4["low"] or r4["base"]) - r4["base"])
        bestz = max((rz["high"] or rz["base"]) - rz["base"], (rz["low"] or rz["base"]) - rz["base"])
        up4 = (r4["high"] or 0) - r4["base"] >= (r4["low"] or 0) - r4["base"]
        rows.append((label, best4, bestz, "erhöhen" if up4 else "senken"))
    rows = [r for r in rows if max(r[1], r[2]) > 0.3]
    rows.sort(key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(12, 0.45 * len(rows) + 1.6))
    y = range(len(rows))
    ax.barh([i + 0.2 for i in y], [r[1] for r in rows], 0.38, color=SCALE_COLORS["Kreis 4"], label="Kreis 4", zorder=3)
    ax.barh([i - 0.2 for i in y], [r[2] for r in rows], 0.38, color=SCALE_COLORS["Ganz Zürich"], label="Ganz Zürich",
            zorder=3)
    ax.set_yticks(list(y), [f"{r[0]}  ({r[3]})" for r in rows], fontsize=9.5)
    ax.set_xlabel("Gewinn an X max bei 20 % Bewegung in die günstige Richtung (CHF/EUP)")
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
    labels = ["X max\nCHF/EUP", "Budget Hauptlauf\nTsd. CHF/Tag"]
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
    ax2.set_ylabel("X max CHF/EUP")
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


# ---------------------------------------------------------------- page and numbers
def findings(sw: dict, po: dict, el: dict) -> list[dict]:
    out = []
    for a, b in zip(sw["Kreis 4"], sw["Ganz Zürich"]):
        out.append({"label": a["label"], "d_k4": delta(a["x"], a["base"]), "d_zh": delta(b["x"], b["base"])})
    for a, b in zip(po["Kreis 4"], po["Ganz Zürich"]):
        out.append({"label": a["label"], "d_k4": delta(a["x"], a["base"]), "d_zh": delta(b["x"], b["base"])})
    for (key, label), a, b in zip(A.ELASTIC, el["Kreis 4"], el["Ganz Zürich"]):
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
             "| Kennzahl | Kreis 4 | Ganz Zürich |", "|---|---:|---:|"]
    for key, label, d in (("eup_day", "EUP/Tag", 1), ("customers", "Kunden", 0), ("road", "Strasse CHF/EUP", 2),
                          ("hub", "CST-Kette ohne Hauptlauf CHF/EUP", 2), ("x_max", "X max CHF/EUP", 2),
                          ("wtp", "+ Zahlungsbereitschaft CHF/EUP", 2), ("extras", "+ Zusatzerträge CHF/EUP", 2),
                          ("x_total", "X max inkl. Mehrerlös und Zusatzerträgen", 2),
                          ("x_per_year", "Budget Hauptlauf CHF/Jahr", 0), ("hub_tours", "Touren CST/Tag", 0),
                          ("road_tours", "Touren Strasse/Tag", 0), ("heavy_road_tours", "Schwere LKW-Fahrten/Tag", 0),
                          ("road_co2", "CO₂e Strasse kg/Tag", 0), ("hub_co2", "CO₂e CST letzte Meile kg/Tag", 1),
                          ("hub_lead", "Durchlaufzeit CST h", 2), ("road_lead", "Durchlaufzeit Strasse h", 2)):
        lines.append(f"| {label} | {chf(k['Kreis 4'][key], d)} | {chf(k['Ganz Zürich'][key], d)} |")
    lines += ["", "## Pro und Contra (ΔX max CHF/EUP)", "", "| Änderung | Kreis 4 | Ganz Zürich |", "|---|---:|---:|"]
    for f in sorted(data["findings"], key=lambda f: -(f["d_k4"] or 0)):
        lines.append(f"| {f['label']} | {chf(f['d_k4'], 2)} | {chf(f['d_zh'], 2)} |")
    lines += ["", "## Politische Hebel (ΔX max CHF/EUP)", "", "| Massnahme | Begründung | Kreis 4 | Ganz Zürich |",
              "|---|---|---:|---:|"]
    for a, b in zip(data["policy"]["Kreis 4"], data["policy"]["Ganz Zürich"]):
        lines.append(f"| {a['label']} | {a['why']} | {chf(delta(a['x'], a['base']))} | {chf(delta(b['x'], b['base']))} |")
    lines += ["", "## Versender auf denselben Adressen (X max CHF/EUP)", "",
              "| Versender | Kreis 4 getrennt | Kreis 4 Strasse gebündelt | Zürich getrennt | Zürich Strasse gebündelt |",
              "|---:|---:|---:|---:|---:|"]
    for a, b in zip(data["shippers"]["Kreis 4"], data["shippers"]["Ganz Zürich"]):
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
    (OUT / "KENNZAHLEN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_page(images: dict, k: dict) -> None:
    a, b = k["Kreis 4"], k["Ganz Zürich"]
    cards = "\n".join(
        f'<section class="card"><h2>{title}</h2><p>{text}</p><img src="{images[key]}" alt="{title}"></section>'
        for key, title, text in (
            ("kpis", "Das Ergebnis auf einen Blick", "Spielraum für den Hauptlauf in Kreis 4 und in ganz Zürich."),
            ("wf_k4", "Woher der Spielraum kommt · Kreis 4", "Strassenkosten minus jede Position der CST-Kette."),
            ("wf_zh", "Woher der Spielraum kommt · ganz Zürich", "Gleiche Rechnung für die ganze Stadt."),
            ("pros", "Pro und Contra", "Alle Erkenntnisse mit ihrem Effekt auf X max."),
            ("imp_k4", "Impact der Variablen · Kreis 4", "±20 % je Variable."),
            ("imp_zh", "Impact der Variablen · ganz Zürich", "±20 % je Variable."),
            ("levers", "Was maximieren", "Die Hebel nach Wirkung, mit günstiger Richtung."),
            ("scale", "Skaleneffekt", "Kreis 4 gegen ganz Zürich."),
            ("districts", "Alle Kreise einzeln", "Wo CST am meisten Spielraum hat."),
            ("volume", "Mehr Kunden", "X max über der Teilnahme."),
            ("shippers", "Bündelung mehrerer Versender", "Der grösste Hebel und sein grösstes Risiko."),
            ("policy", "Stadtpolitik als Hebel", "Regulierungen und ihr Effekt."),
            ("package", "Massnahmenpaket", "Hebel kombiniert."),
            ("retail_volume", "Neue Kundengruppe Grossverteiler", "Paletten pro Tag und Budget für den Hauptlauf."),
            ("retail_hubs", "Grossverteiler: optimale Hubs", "Standorte, Zuordnung der Filialen und Flächengrenze."),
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
 <div class="tile"><b>{chf(a['x_max'], 0)}</b><span>CHF/EUP X max · Kreis 4</span></div>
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

    images = {
        "kpis": chart_kpis(kp),
        "wf_k4": chart_waterfall("Kreis 4", kp["Kreis 4"]),
        "wf_zh": chart_waterfall("Ganz Zürich", kp["Ganz Zürich"]),
        "pros": chart_pros_cons(found),
        "imp_k4": chart_tornado("Kreis 4", el["Kreis 4"]),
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
    }
    write_numbers({"kpis": kp, "elasticities": el, "switches": sw, "policy": po, "package": pk, "shippers": sh,
                   "volume": vol, "districts": districts, "findings": found,
                   "dh": {k: v.name for k, v in dhs.items()},
                   "retail": {k: v for k, v in rt.items() if k not in ("points", "hub_points")}})
    write_page(images, kp)
    print("ok:", ", ".join(images.values()))


if __name__ == "__main__":
    main()
