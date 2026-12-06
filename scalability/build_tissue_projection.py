"""Plot the effect of adding professional tissue deliveries to Zürich's CST baseline."""

from .build_projection import (
    MAIN_HAUL_CHF_PER_EUP,
    OUTPUT,
    SHARES,
    SWISS_POPULATION,
    ZURICH_POPULATION,
    load_zurich_baseline,
    plt,
)

# Swiss consumption of household and hygiene paper (RP+K, 2025).
SWISS_TISSUE_TONNES = 161_637

# Each case pairs the professional share by mass with net kg per Euro pallet.
# The central share uses the European 2024 volume split as a proxy for Zürich.
VOLUME_CASES = {
    "Low": (0.15, 270),
    "Central": (0.25, 235),
    "High": (0.35, 200),
}


def main():
    baseline_eup_day, operating_days, margin_per_eup = load_zurich_baseline()
    savings_per_eup = margin_per_eup - MAIN_HAUL_CHF_PER_EUP
    baseline_chf = baseline_eup_day * operating_days * savings_per_eup

    city_tissue_kg = SWISS_TISSUE_TONNES * 1_000 * ZURICH_POPULATION / SWISS_POPULATION
    volume_cases = {
        case: city_tissue_kg * professional_share / kg_per_eup
        for case, (professional_share, kg_per_eup) in VOLUME_CASES.items()
    }
    tissue_eup = volume_cases["Central"]
    penetration_pct = [share * 100 for share in SHARES]
    savings_thousands = {
        case: [volume * share * savings_per_eup / 1_000 for share in SHARES]
        for case, volume in volume_cases.items()
    }
    central = savings_thousands["Central"]
    total_chf = baseline_chf + central[-1] * 1_000

    navy, teal, muted = "#162A41", "#007D73", "#526479"
    fig, ax = plt.subplots(figsize=(12.8, 7.2), facecolor="white")
    fig.subplots_adjust(left=0.11, right=0.71, bottom=0.20, top=0.76)
    fig.text(0.06, 0.914, "Scaling CST into Zürich’s professional tissue market",
             fontsize=25, color=navy, weight="bold")
    fig.text(
        0.06, 0.845,
        f"Toilet paper and paper towels for businesses and institutions"
        f"  ·  CHF {MAIN_HAUL_CHF_PER_EUP}/pallet assumed for tunnel transport",
        fontsize=11, color=muted,
    )

    ax.fill_between(
        penetration_pct, savings_thousands["Low"], savings_thousands["High"],
        color=teal, alpha=0.15, linewidth=0, label="Range of volume assumptions",
    )
    ax.plot(penetration_pct, central, color=teal, linewidth=2.6, marker="o",
            label="Central volume estimate")
    ax.axhline(0, color="#C6D3DF", linewidth=1)
    ax.set_xlim(-2, 105)
    ax.set_xticks(penetration_pct, [f"{pct:.0f}%" for pct in penetration_pct])
    ax.set_xlabel("Share of estimated Zürich professional tissue volume carried by CST",
                  color=muted, fontsize=11, labelpad=11)
    ax.set_ylabel("Additional annual savings  ·  CHF thousand",
                  color=muted, fontsize=11, labelpad=11)
    ax.tick_params(length=0, pad=7, colors=navy, labelsize=10)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#E2E9F0")
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.legend(loc="upper left", frameon=False, labelcolor=navy, fontsize=10)

    fig.text(0.75, 0.73, "AT FULL MARKET COVERAGE", fontsize=10, color=muted, weight="bold")
    fig.text(0.75, 0.65, f"≈{tissue_eup / operating_days:.0f} pallets/day",
             fontsize=19, color=navy, weight="bold")
    fig.text(0.75, 0.57, f"CHF {central[-1] / 1_000:.2f}m/year",
             fontsize=19, color=teal, weight="bold")
    fig.text(0.75, 0.538, "additional savings from tissue", fontsize=10, color=muted)
    fig.text(0.75, 0.45, f"CHF {total_chf / 1e6:.2f}m/year",
             fontsize=19, color=navy, weight="bold")
    fig.text(0.75, 0.418, "total savings incl. food retail & restaurants", fontsize=9, color=muted)
    fig.text(0.75, 0.335, f"Food baseline: CHF {baseline_chf / 1e6:.2f}m/year",
             fontsize=10, color=muted)

    fig.text(0.06, 0.085,
             "Sources: RP+K and BFS (2025), AFRY European market estimate, Tork packing data,"
             " CST pitch model.",
             fontsize=9.5, color=muted)
    fig.text(0.06, 0.05, "Volume and savings are scenario estimates. Full coverage assumes"
             " all modelled B2B volume can use the Härkingen–Zürich corridor.",
             fontsize=9.5, color=muted)
    fig.savefig(OUTPUT / "zurich_professional_tissue_savings.png", dpi=180)
    plt.close(fig)

    print(f"City tissue consumption proxy: {city_tissue_kg / 1_000:,.0f} tonnes/year")
    print("Volume case    EUP/year   EUP/day   Additional CHF/year   Total CHF/year")
    for case, volume in volume_cases.items():
        incremental_chf = volume * savings_per_eup
        print(f"{case:11} {volume:>11,.0f} {volume / operating_days:>9.1f}"
              f"{incremental_chf:>22,.0f} {baseline_chf + incremental_chf:>16,.0f}")

    print("\nCoverage   Tissue EUP/day   Additional CHF/year   Total CHF/year (central case)")
    for share, savings in zip(SHARES, central):
        print(f"{share:>8.0%} {tissue_eup * share / operating_days:>16.1f}"
              f"{savings * 1_000:>22,.0f} {baseline_chf + savings * 1_000:>16,.0f}")


if __name__ == "__main__":
    main()
