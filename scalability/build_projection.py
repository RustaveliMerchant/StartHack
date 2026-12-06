"""Build the Zürich electronics expansion chart from the pitch baseline."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator


OUTPUT = Path(__file__).resolve().parent
PITCH_DATA = OUTPUT.parent / "pitch" / "kennzahlen.json"

# NIQ Swiss home electronics market and BFS STATPOP, 2025.
SWISS_MARKET_CHF = 5_300_000_000
SWISS_POPULATION = 9_127_125
ZURICH_POPULATION = 440_935

# Scenario inputs. Sales value per EUP translates sales into freight units.
SALES_PER_EUP_LOW = 10_000
SALES_PER_EUP_CENTRAL = 20_000
SALES_PER_EUP_HIGH = 40_000
MAIN_HAUL_CHF_PER_EUP = 60
SHARES = (0, 0.25, 0.50, 0.75, 1)


def load_zurich_baseline():
    zurich = json.loads(PITCH_DATA.read_text(encoding="utf-8"))["kpis"]["Ganz Zürich"]
    margin_per_eup = zurich["x_max"]
    # Recover the operating-day factor used for the exported baseline.
    operating_days = round(zurich["x_per_year"] / (margin_per_eup * zurich["eup_day"]))
    return zurich["eup_day"], operating_days, margin_per_eup


def main():
    baseline_eup_day, operating_days, margin_per_eup = load_zurich_baseline()
    baseline_eup = baseline_eup_day * operating_days
    zurich_market_chf = SWISS_MARKET_CHF * ZURICH_POPULATION / SWISS_POPULATION
    electronics_eup = zurich_market_chf / SALES_PER_EUP_CENTRAL

    savings_per_eup = margin_per_eup - MAIN_HAUL_CHF_PER_EUP
    baseline_millions = baseline_eup * savings_per_eup / 1e6
    electronics_millions = [
        electronics_eup * share * savings_per_eup / 1e6 for share in SHARES
    ]
    totals = [baseline_millions + savings for savings in electronics_millions]
    full_market_volumes = [
        zurich_market_chf / sales_per_eup
        for sales_per_eup in (SALES_PER_EUP_LOW, SALES_PER_EUP_HIGH)
    ]
    full_market_totals = sorted(
        baseline_millions + volume * savings_per_eup / 1e6
        for volume in full_market_volumes
    )

    navy, blue, teal, muted = "#162A41", "#345C80", "#007D73", "#526479"
    fig, ax = plt.subplots(figsize=(12.8, 7.2), facecolor="white")
    fig.subplots_adjust(left=0.16, right=0.95, bottom=0.25, top=0.70)

    fig.text(0.06, 0.91, "Scaling CST into Zürich’s home electronics market",
             fontsize=25, color=navy, weight="bold")
    electronics_delta = electronics_millions[-1]
    fig.text(
        0.06, 0.845,
        f"Full market coverage adds {electronics_delta:+.2f} million CHF per year"
        f" at CHF {MAIN_HAUL_CHF_PER_EUP}/pallet for the tunnel.",
        fontsize=12.5, color=muted,
    )

    percentages = [f"{share:.0%}" for share in SHARES]
    ax.barh(percentages, [baseline_millions] * len(SHARES), height=0.58,
            color=blue, label="Food retail & restaurants")
    ax.barh(percentages, electronics_millions, left=baseline_millions, height=0.58,
            color=teal, label="Additional electronics savings")

    label_offset = 0.10 if savings_per_eup >= 0 else -0.10
    label_alignment = "left" if savings_per_eup >= 0 else "right"
    for index, total in enumerate(totals):
        ax.text(total + label_offset, index, f"{total:.2f}", va="center", ha=label_alignment,
                color=navy, fontsize=11, weight="bold")

    ax.invert_yaxis()
    padding = max(abs(total) for total in totals) * 0.18 + 0.5
    ax.set_xlim(totals[-1] - padding if savings_per_eup < 0 else 0,
                totals[-1] + padding if savings_per_eup >= 0 else 0)
    ax.xaxis.set_major_locator(MultipleLocator(1))
    ax.set_xlabel("Annual transport savings vs. road  ·  CHF million",
                  color=muted, fontsize=11, labelpad=11)
    fig.text(0.06, 0.738, "Share of Zürich’s electronics volume carried by CST",
             color=muted, fontsize=11)
    ax.tick_params(axis="both", length=0, pad=8, colors=navy, labelsize=11)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#E2E9F0")
    for spine in ax.spines.values():
        spine.set_visible(False)

    fig.legend(loc="lower left", bbox_to_anchor=(0.055, 0.116), frameon=False,
               ncol=2, fontsize=10.5, labelcolor=navy)
    fig.text(
        0.06, 0.085,
        f"Full-market scenario: ~{electronics_eup / operating_days:.0f} additional"
        f" pallets/day. Volume sensitivity: CHF {full_market_totals[0]:.2f}–"
        f"{full_market_totals[1]:.2f}m total savings/year"
        f" (CHF {SALES_PER_EUP_LOW / 1e3:g}k–{SALES_PER_EUP_HIGH / 1e3:g}k"
        " in sales per pallet).",
        fontsize=9.5, color=muted,
    )
    fig.text(0.06, 0.05, "Sources: NIQ and BFS STATPOP (2025), CST pitch model. "
             "Electronics shipment volumes and costs are scenario assumptions.",
             fontsize=9.5, color=muted)
    fig.savefig(OUTPUT / "zurich_electronics_savings.png", dpi=180)
    plt.close(fig)

    print(f"Zürich market proxy: CHF {zurich_market_chf:,.0f}")
    print(f"Baseline: {baseline_eup:,.0f} EUP/year")
    print(f"Electronics at full coverage: {electronics_eup:,.0f} EUP/year")
    print("Share   Electronics EUP/day   Electronics CHF m/yr   Total CHF m/yr")
    for share, savings, total in zip(SHARES, electronics_millions, totals):
        print(f"{share:>5.0%} {electronics_eup * share / operating_days:>21.1f}"
              f"{savings:>23.3f}{total:>17.3f}")


if __name__ == "__main__":
    main()
