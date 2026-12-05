"""Registry of every adjustable variable of the model.

Each parameter carries its default, range, unit and *source* so the app can build
sliders automatically and show which values are CST data and which are our own
assumptions (rule 6 of the case handbook).

Sources:
    "CST"         value from the CST data pack (read at runtime, never committed)
    "CST-Spanne"  value chosen inside a range given by CST
    "Regel"       rule from the case handbook / Swiss driving rules
    "Team"        decision of our team (Overview CST.pdf)
    "Annahme"     our own labelled assumption
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from .cst_data import CSTData
from .demand import WINDOW_LABELS
from .wtp import FEATURES, SEGMENTS, WTP_GROUP

KH_READY_H = 2.5
MIN_DH_HANDLING_STEPS = 2


def container_unload_components(cst: CSTData) -> tuple[float, float]:
    """Assumed labour and equipment CHF per full container, from workbook midpoints."""
    labour = sum(cst.handling_cost_items["personnel"][:2]) / 2
    equipment = sum(cst.handling_cost_items["equipment"][:2]) / 2
    return labour * cst.container_eup, equipment * cst.container_eup


# Which chain may read a parameter. The road chain is today's direct delivery and must not
# depend on CST design choices; shared values are the customer side, law and cost rates.
SHARED_CHAIN, ROAD_CHAIN, CST_CHAIN = "gemeinsam", "strasse", "cst"
CHAIN_LABELS = {SHARED_CHAIN: "Beide Ketten", ROAD_CHAIN: "Nur Strasse (heute)", CST_CHAIN: "Nur CST-Kette"}
# Explicit lists, so the chain views work without building the registry.
# tests/test_chains.py checks them against the sidebar groups.
COOLING_SETTINGS = {
    "chamber_share": (40, "%", 5, 95, 5, "Verstellbare Trennwand, fester Anteil je Szenario an Platz und Nutzlast."),
    "chamber_cost": (15.0, "CHF/Tour", 0.0, 100.0, 1.0, "Pauschale für Trennwand, Kälteanlage und Betrieb."),
    "chilled_tour_cost": (10.0, "CHF/Tour", 0.0, 100.0, 1.0, "Pauschale für Kühlbetrieb auf reinen Kühltouren."),
    "box_cost": (4.0, "CHF/Einheit", 0.0, 50.0, 0.5, "Umlage für Behälter, Reinigung und Kühlmittel je Einsatz."),
    "box_eup": (0.5, "EUP/Einheit", 0.1, 2.0, 0.1, "Ein Kühlrollcontainer fasst modellhaft eine halbe EUP."),
}
ROAD_KEYS = frozenset({
    "road_vehicle", "road_cap_eup", "road_cap_eup_van", "road_departure_h", "road_shared", "road_fill",
    "road_detour", "v_motorway", "congestion_factor", "road_dep_wait", "load_time_road",
    "road_v_city", "road_city_detour", "road_k_tsp", "road_stop_time_min",
    "road_pooling", "road_cooling_mode", *(f"road_{key}" for key in COOLING_SETTINGS),
})
CST_KEYS = frozenset({
    # scenario, time and staff values of the CST design
    "bundling", "kh_ready_h", "ops_start", "wage_year", "social_rate", "paid_hours",
    "handling_min_per_eup", "routing_hub_fleet",
    # main haul
    "ring_min", "ring_max", "enforce_ring", "tunnel_factor", "funicular_speed",
    # distribution hub and handling
    "handling_level", "cst_unload_per_container", "handling_steps", "count_ch_loading",
    "chilled_handling", "unload_min", "dwell_h", "m2_per_eup", "fleet_m2", "rent_level",
    "build_instead_of_rent",
    # last mile from the hub
    "lm_vehicle", "cap_eup_van", "cap_eup_truck18", "cap_eup_bike", "cap_kg_bike", "v_city", "v_bike",
    "city_detour", "stop_time_min", "load_time_lm", "k_tsp",
    "cst_cooling_mode", *(f"cst_{key}" for key in COOLING_SETTINGS),
})


def chain_of(key: str) -> str:
    if key in ROAD_KEYS:
        return ROAD_CHAIN
    if key in CST_KEYS:
        return CST_CHAIN
    return SHARED_CHAIN


@dataclass
class Param:
    key: str
    label: str
    group: str
    default: Any
    unit: str = ""
    min: float | None = None
    max: float | None = None
    step: float | None = None
    source: str = "Annahme"
    note: str = ""
    kind: str = "slider"  # slider | select | toggle | multiselect
    options: dict[str, str] = field(default_factory=dict)  # select or multiselect: value -> label
    chain: str = SHARED_CHAIN  # which chain reads the value (see chain_of)


REVENUE_GROUP = "Zusatzerträge"

GROUPS = [
    "Kostenbasis",
    "Szenario & Nachfrage",
    "Warenweitergabe",
    "Zeitfenster",
    "Strasse (direkter LKW)",
    "Hauptlauf (Funicular)",
    "Distributionshub & Umschlag",
    "Letzte Meile",
    "Fahrzeugkostensätze",
    "Personal",
    "Emissionen",
    WTP_GROUP,
    REVENUE_GROUP,
]

VEHICLE_LABELS = {
    "van_diesel": "Lieferwagen 3,5 t Diesel",
    "van_electric": "E-Lieferwagen 3,5 t",
    "truck18_diesel": "LKW 18 t Diesel",
    "truck18_electric": "E-LKW 18 t",
    "cargo_bike": "E-Cargo-Bike",
}

TRANSFER_PARAMS = (
    Param("transfer_share", "Kunden mit Abgabe", "Warenweitergabe", 0, "%", 0, 100, 1, "Annahme",
          "Es gibt keine Abgabedaten. Das Szenario startet ohne Abgaben."),
    Param("transfer_eup", "Menge je Abgabe", "Warenweitergabe", 0.25, "EUP", 0.05, 2.0, 0.05, "Annahme",
          "Kleine Teilladung für Überbestände, Leergut oder Retouren. Gewicht nach Kundensegment."),
    Param("transfer_forward_share", "Weitergabe an ein anderes Geschäft", "Warenweitergabe", 50,
          "%", 0, 100, 1, "Annahme", "Szenariomix aus lokalen Weitergaben und Rückläufen an den Hub."),
    Param("transfer_pickup_window", "Abholfenster", "Warenweitergabe", "morning", kind="select",
          options=WINDOW_LABELS, note="Annahme zur Bereitstellung im Geschäft. Uhrzeiten unter Zeitfenster."),
    Param("transfer_delivery_window", "Zustellfenster", "Warenweitergabe", "day", kind="select",
          options=WINDOW_LABELS, note="Annahme zur Warenannahme beim Empfänger oder Distributionshub."),
)

ROUTING_PARAMS = {
    prm.key: prm for prm in (
        Param("routing_time_limit_s", "Solver-Zeitbudget gesamt", "Touren", 4,
              "s", 2, 30, 1, "Annahme", "Gemeinsames Suchbudget für alle Strassen- und Hub-Gruppen."),
        Param("routing_hub_fleet", "Fahrzeugtypen ab Hub", "Touren", [], kind="multiselect",
              options={k: VEHICLE_LABELS[k] for k in
                       ("van_electric", "truck18_electric", "cargo_bike", "van_diesel")},
              source="Annahme", note="Leer: Fahrzeug aus dem Regler Letzte Meile. Auswahl: erlaubte Typen "
                                    "mit eigenen Sätzen, Kapazitäten und Geschwindigkeiten."),
    )
}


def wtp_assumption_params() -> list[Param]:
    params = [
        Param("wtp_early_hours", "Off-Hours-Zeit je Sendung", WTP_GROUP, 0.25, "h/Sendung",
              0.0, 2.0, 0.05, note="Angenommene Dauer zum Umrechnen des Off-Hours-Zuschlags."),
        Param("wtp_avoided_area", "Eingesparte Lagerfläche je EUP Tagesdurchsatz", WTP_GROUP, 1.0,
              "m²", 0.0, 6.0, 0.1, note="Gemeinsame Annahme für die mietbasierte Obergrenze."),
    ]
    for segment in SEGMENTS:
        for feature in FEATURES:
            label = f"{segment.label} · {feature.label}"
            value_label = "Aufpreis" if segment.pays else "Gegenwert"
            if feature.anchored:
                params.append(Param(feature.price_key(segment), f"{label} · {value_label} (% der Referenz)",
                                    WTP_GROUP, 25.0, feature.price_unit, 0.0, feature.price_max, 1.0,
                                    note="Angenommener Anteil der umgerechneten CST-Referenz."))
            else:
                params.append(Param(feature.price_key(segment), f"{label} · {value_label}", WTP_GROUP,
                                    0.0, feature.price_unit, 0.0, feature.price_max, 0.1,
                                    note="Ohne Preisanker startet die Hypothese bei 0 CHF/EUP."))
            params.append(Param(feature.acceptance_key(segment), f"{label} · Akzeptanz", WTP_GROUP,
                                25, "%", 0, 100, 1, note="Angenommener Volumenanteil im Segment."))
    return params


def _wtp_cst_params(cst: CSTData) -> list[Param]:
    rent_low, rent_high = cst.rent["inner_city"]
    sources = (
        ("wtp_tariff_0800", "Zustellung bis 08:00", cst.surcharge_by_0800, "CHF/Sendung", "Blatt 1 B19"),
        ("wtp_tariff_1000", "Zustellung bis 10:00", cst.surcharge_by_1000, "CHF/Sendung", "Blatt 1 B20"),
        ("wtp_tariff_1200", "Zustellung bis 12:00", cst.surcharge_by_1200, "CHF/Sendung", "Blatt 1 B21"),
        ("wtp_tariff_window", "Zwei-Stunden-Fenster", cst.surcharge_window_2h, "CHF/Sendung", "Blatt 1 B23"),
        ("wtp_rent_low", "Innenstadtmiete (Untergrenze)", rent_low, "CHF/m²/Jahr", "Blatt 3 B7"),
        ("wtp_rent_high", "Innenstadtmiete (Obergrenze)", rent_high, "CHF/m²/Jahr", "Blatt 3 C7"),
    )
    return [Param(key, label, WTP_GROUP, value, unit, value, value, source="CST", note=source)
            for key, label, value, unit, source in sources]



def revenue_params(cst: CSTData) -> list[Param]:
    """Additional revenue streams (cst/revenue.py). Shares without an anchor are assumptions."""
    g = REVENUE_GROUP
    return [
        # returns
        Param("rev_return_share", "Retouren: Anteil Empfänger mit Retoure je Tag", g, 25, "%", 0, 100, 1,
              "Annahme", "Kein Mengenanker. Startwert wie die Akzeptanzannahmen der Zahlungsbereitschaft "
              "(v1.3). Wird ersetzt, wenn die Warenweitergabe Rückläufe an den Hub plant."),
        Param("rev_return_eup", "Retouren: Menge je Retoure", g, 0.25, "EUP", 0.05, 2.0, 0.05, "Annahme",
              "Wie die Menge je Abgabe der Warenweitergabe (kleine Teilladung)."),
        Param("rev_return_price_pct", "Retouren: Preis (% der Strassenkosten je EUP)", g, 25, "%", 0, 100, 1,
              "Annahme", "Anteil der heutigen Strassenkosten je EUP als Referenzpreis für die Rückführung. "
              "Startwert wie die Referenzanteile der Zahlungsbereitschaft."),
        Param("rev_return_stop_min", "Retouren: Zusatzzeit beim Stopp", g, 2, "min/Retoure", 0, 15, 1,
              "Annahme", "Übernahme beim Lieferstopp, keine eigene Fahrt."),
        # empties and load carriers
        Param("rev_empties_share", "Leergut: Anteil Ladungsträger mit Tausch/Rücknahme", g, 25, "%", 0, 100, 1,
              "Annahme", "Anteil der gelieferten Ladungsträger (EUP-Äquivalente), für die der Hub Tausch und "
              "Rücknahme verrechnet. Startwert wie die Akzeptanzannahmen der Zahlungsbereitschaft."),
        Param("rev_empties_moves", "Leergut: Umschläge je Ladungsträger", g, 2, "Bewegungen", 0, 4, 1,
              "Annahme", "Vom Fahrzeug in den Hub und in den CST-Behälter zurück."),
        # hub space
        Param("rev_area_occupancy", "Hubfläche: Vermietungsgrad der freien Fläche", g, 50, "%", 0, 100, 5,
              "Annahme", "Kein Anker. Mitte des Bereichs: Restflächen sind nur teilweise vermietbar."),
        # municipal services
        Param("rev_municipal_flat", "Gemeinden: Pauschale (z. B. Paketstation, Entsorgungspunkt)", g, 0,
              "CHF/Jahr", 0, 200000, 1000, "Annahme", "Kein Anker. Startwert 0 bis zu einem Angebot."),
        Param("rev_municipal_eup", "Gemeinden: Belieferung städtischer Einrichtungen", g, 0.0, "EUP/Tag",
              0.0, 50.0, 0.5, "Annahme", "Kein Anker. Startwert 0."),
        Param("rev_municipal_margin", "Gemeinden: Deckungsbeitrag je EUP", g, 0.0, "CHF/EUP", 0.0, 100.0, 1.0,
              "Annahme", "Preis minus Zusatzkosten je EUP. Kein Anker, Startwert 0."),
        # CST values shown for transparency (read via CSTData)
        Param("rev_pallet_exchange", "Palettentausch (Swiss Post Cargo)", g, cst.pallet_exchange_share * 100,
              "% der Fracht", cst.pallet_exchange_share * 100, cst.pallet_exchange_share * 100,
              source="CST", note="Blatt 1 B26"),
        Param("rev_handling_move", "Palettenbewegung ein oder aus (Citytrans, Marktpreis)", g,
              cst.handling_market_per_move, "CHF/EUP", cst.handling_market_per_move,
              cst.handling_market_per_move, source="CST", note="Blatt 4 B24"),
    ]


def build_params(cst: CSTData) -> dict[str, Param]:
    v = cst.vehicles
    hl_low = cst.handling_full_cost("low", excl_rent=True)
    hl_high = cst.handling_full_cost("high", excl_rent=True)
    P: list[Param] = [
        # ---------------- Kostenbasis ----------------
        Param("cost_basis", "Kostenbasis", "Kostenbasis", "full", kind="select",
              options={"full": "Vollkosten (Standard)", "market": "Marktpreise"},
              source="Regel",
              note="Regel 6: eine Basis durchgehend verwenden. Vollkosten = CST-Kostensätze, "
                   "Marktpreise = Preislisten inkl. Marge (Citytrans, Swiss Post Cargo)."),

        # ---------------- Szenario ----------------
        Param("share_grocers", "Teilnahme kleine Lebensmittelhändler", "Szenario & Nachfrage", 60,
              "%", 0, 100, 5, "Annahme",
              "Anteil der kleinen Händler im Liefergebiet (OSM, ohne grosse Ketten), die beliefert werden."),
        Param("share_restaurants", "Teilnahme Restaurants", "Szenario & Nachfrage", 30,
              "%", 0, 100, 5, "Annahme", "Anteil der Restaurants im Liefergebiet (OSM), die beliefert werden."),
        Param("eup_grocer", "Paletten pro Stopp – Händler", "Szenario & Nachfrage", 1.0,
              "EUP/Tag", 0.1, 4.0, 0.1, "Annahme",
              "Tägliche Abgabemenge pro kleinem Händler (Datenpaket Blatt 7: eigene Annahme)."),
        Param("eup_restaurant", "Paletten pro Stopp – Restaurant", "Szenario & Nachfrage", 0.4,
              "EUP/Tag", 0.1, 2.0, 0.05, "Annahme",
              "Restaurants erhalten Rollcontainer: 2 Rollcontainer = 1 EUP-Äquivalent (CST)."),
        Param("kg_per_eup_grocer", "Gewicht pro EUP – Händler", "Szenario & Nachfrage", 350,
              "kg", 100, 800, 10, "Annahme", "Gemischte Lebensmittel, durchschnittliche Palette."),
        Param("kg_per_eup_restaurant", "Gewicht pro EUP – Restaurant", "Szenario & Nachfrage", 250,
              "kg", 100, 600, 10, "Annahme", "Frischware/Getränke in Rollcontainern."),
        Param("chilled_share", "Anteil Kühlware", "Szenario & Nachfrage", 40,
              "%", 0, 100, 5, "Annahme", "Anteil gekühlter Paletten (Lebensmittel + Gastro)."),
        Param("bundling", "Bündelung im Hub (beide Versender auf denselben Touren)",
              "Szenario & Nachfrage", True, kind="toggle", source="Team",
              note="Aus: jeder Versender fährt auch ab Hub eigene Touren. Der Bündelungsvergleich kann auch die Strasse poolen."),
        Param("overlap", "Überlappung: gemeinsame Lieferadressen",
              "Szenario & Nachfrage", 30, "%", 0, 100, 5, "Annahme",
              "Anteil möglicher Adresspaare zwischen A und B. Ganze Aufträge werden derselben Adresse zugeordnet."),
        Param("operating_days", "Betriebstage pro Jahr", "Szenario & Nachfrage", 260,
              "Tage", 200, 365, 5, "CST", "CST rechnet mit 260 Tagen (Fahrzeugkostenmodell)."),

        # ---------------- Zeitfenster ----------------
        Param("early_share_grocers", "Händler mit Frühfenster (sonst Morgenfenster)", "Zeitfenster", 80,
              "%", 0, 100, 5, "Annahme", "Händler wollen die Ware vor Ladenöffnung."),
        Param("morning_share_restaurants", "Restaurants mit Morgenfenster (sonst Tagfenster)",
              "Zeitfenster", 70, "%", 0, 100, 5, "Annahme", "Anlieferung vor der Mittags-Mise-en-place."),
        Param("kh_ready_h", "Ware bereit am Konsolidierungshub (CST)", "Zeitfenster", KH_READY_H,
              "Uhr", 0.0, 8.0, 0.25, "Annahme",
              "Start der CST-Kette: ab hier Beladen der Behälter und Funicular. Wirkt nicht auf den LKW, "
              "der fährt zur heutigen Abfahrtszeit (Strasse). Konservativ 02:30."),
        Param("ops_start", "Frühester Ladebeginn am Distributionshub", "Zeitfenster", 5.0,
              "Uhr", 3.0, 7.0, 0.25, "Annahme",
              "Frühester Beginn der Fahrzeugbeladung am Hub (nur CST-Kette). Zugestellt wird trotzdem "
              "erst ab Beginn des Frühfensters."),
        Param("early_start", "Frühfenster beginnt (Kunde)", "Zeitfenster", 5.0, "Uhr", 3.0, 7.0, 0.25,
              "Annahme", "Frühester Zustellzeitpunkt beim Kunden. Gilt für beide Ketten."),
        Param("early_end", "Frühfenster endet", "Zeitfenster", 7.0, "Uhr", 6.0, 8.0, 0.25, "Annahme",
              "Früh-Fenster: [Frühfenster beginnt, early_end]."),
        Param("morning_end", "Morgenfenster endet", "Zeitfenster", 10.0, "Uhr", 8.5, 12.0, 0.25,
              "Annahme", "Morgen-Fenster: [early_end, morning_end]."),
        Param("day_end", "Tagfenster endet", "Zeitfenster", 16.0, "Uhr", 12.0, 19.0, 0.5, "Annahme",
              "Tag-Fenster: [morning_end, day_end]."),
        Param("night_ban_end", "Ende Nachtfahrverbot > 3,5 t", "Zeitfenster", 5.0, "Uhr", 5.0, 5.0,
              0.25, "Regel", "Nachtfahrverbot 22–05 Uhr für schwere Güterfahrzeuge (Datenpaket Blatt 1)."),

        # ---------------- Strasse ----------------
        Param("road_vehicle", "Fahrzeug Strasse", "Strasse (direkter LKW)", "truck18_diesel",
              kind="select", source="CST",
              options={k: VEHICLE_LABELS[k] for k in ("truck18_diesel", "truck18_electric", "van_diesel")},
              note="Heutige Direktbelieferung ab Konsolidierungshub."),
        Param("road_cap_eup", "Kapazität LKW 18 t", "Strasse (direkter LKW)", 15, "EUP", 8, 18, 1,
              "Annahme", "Ladefläche 18-t-Koffer ≈ 15 EUP (Diesel und elektrisch); Gewichtslimit aus CST-Nutzlast."),
        Param("road_cap_eup_van", "Kapazität Ausweich-Lieferwagen", "Strasse (direkter LKW)", 3, "EUP", 1, 5, 1,
              "Annahme", "Diesel-Lieferwagen, falls der LKW das Zeitfenster nicht schafft."),
        Param("road_departure_h", "Abfahrt LKW am Konsolidierungshub (heute)", "Strasse (direkter LKW)", 5.0,
              "Uhr", 3.0, 9.0, 0.25, "Annahme",
              "Heutige Abfahrt der Direktbelieferung. Schwere LKW fahren frühestens um 05:00 "
              "(Nachtfahrverbot), Lieferwagen auch früher. Unabhängig von der CST-Kette."),
        Param("road_shared", "Anfahrt anteilig: LKW bedient auf derselben Fahrt weitere Kunden",
              "Strasse (direkter LKW)", True, kind="toggle", source="Annahme",
              note="Faire Baseline: Anfahrtskosten nur für den Anteil des LKW, den das Liefergebiet belegt "
                   "(max. aus Lade- und Zeitanteil). Aus = LKW fährt nur für das Liefergebiet."),
        Param("road_fill", "Auslastung LKW (bei anteiliger Anfahrt)", "Strasse (direkter LKW)", 80, "%",
              30, 100, 5, "Annahme", "Durchschnittliche Auslastung eines Stückgut-LKW."),
        Param("road_detour", "Umwegfaktor Strasse (Strecke/Luftlinie)", "Strasse (direkter LKW)", 1.25,
              "×", 1.0, 1.6, 0.05, "Annahme", "Näherung für die Zufahrt, wenn keine OSRM-Distanz vorliegt."),
        Param("v_motorway", "Ø Geschwindigkeit LKW Hauptstrecke", "Strasse (direkter LKW)", 60,
              "km/h", 30, 80, 1, "Annahme", "Inkl. Zufahrt; LKW max. 80 km/h."),
        Param("congestion_factor", "Stau-Faktor Zufahrt (Reisezeit ×)", "Strasse (direkter LKW)", 1.0,
              "×", 1.0, 2.5, 0.05, "Annahme",
              "Vollkosten: Stau wirkt als zusätzliche Fahrzeit (Std. × Satz), nicht als %-Zuschlag."),
        Param("road_dep_wait", "Wartezeit bis Abfahrt (Ladungsbündelung)", "Strasse (direkter LKW)", 2.0,
              "h", 0.0, 8.0, 0.25, "Annahme",
              "Zeit ab Bereitstellung bis zum Ladebeginn. Nur für die Durchlaufzeit; die Abfahrt ist fix."),
        Param("load_time_road", "Beladen LKW am Konsolidierungshub", "Strasse (direkter LKW)", 0.5,
              "h/Tour", 0.0, 1.5, 0.05, "Annahme",
              "Fahrzeugzeit beim Beladen (Swiss Post Cargo: 5 min pro 1'000 kg)."),
        Param("road_v_city", "Ø Geschwindigkeit LKW in der Stadt", "Strasse (direkter LKW)", 15, "km/h",
              6, 30, 1, "Annahme", "Innerstädtisch inkl. Ampeln, zwischen den Kunden."),
        Param("road_city_detour", "Umwegfaktor Stadt (LKW)", "Strasse (direkter LKW)", 1.3, "×", 1.0, 1.8, 0.05,
              "Annahme", "Strassennetz vs. Luftlinie zwischen den Kunden."),
        Param("road_k_tsp", "Daganzo-Konstante k (LKW-Touren)", "Strasse (direkter LKW)", 0.75, "", 0.5, 1.1,
              0.01, "Annahme", "Tourlänge ≈ k·√(n·A); Literatur 0,7–0,9."),
        Param("road_stop_time_min", "Fixe Zeit pro Stopp (LKW)", "Strasse (direkter LKW)", 10, "min", 2, 30, 1,
              "Annahme", "Parkieren, Übergabe, Unterschrift mit dem heutigen Fahrzeug."),
        Param("fuel_correction", "Treibstoffkorrektur Diesel (CST-Zuschlag) anwenden",
              "Strasse (direkter LKW)", True, kind="toggle", source="CST",
              note="ASTAG-Treibstofftabelle: Dieselpreis über Basis → Kostenkorrektur auf Dieselfahrzeuge."),

        # ---------------- Hauptlauf ----------------
        Param("ring_min", "Ring um Konsolidierungshub: min. Distanz", "Hauptlauf (Funicular)", 45, "km",
              30, 60, 1, "Team", "Team-Vorgabe 50 ± 5 km (CST-Referenz ~50 km)."),
        Param("ring_max", "Ring um Konsolidierungshub: max. Distanz", "Hauptlauf (Funicular)", 55, "km",
              40, 80, 1, "Team", "Team-Vorgabe 50 ± 5 km."),
        Param("enforce_ring", "Ring-Bedingung erzwingen", "Hauptlauf (Funicular)", True, kind="toggle",
              source="Team", note="Distributionshubs ausserhalb des Rings werden ausgeschlossen."),
        Param("tunnel_factor", "Streckenfaktor Funicular (Strecke/Luftlinie)", "Hauptlauf (Funicular)",
              1.1, "×", 1.0, 1.4, 0.05, "Annahme", "Näherung für den Hauptlauf, wenn keine OSRM-Distanz vorliegt."),
        Param("funicular_speed", "Fördergeschwindigkeit", "Hauptlauf (Funicular)", cst.funicular_speed_kmh,
              "km/h", 18, 54, 1, "CST", "10 m/s = 36 km/h (Datenpaket Blatt 5)."),

        # ---------------- Hub & Umschlag ----------------
        Param("handling_level", "Umschlag-Vollkosten: Position in der CST-Spanne", "Distributionshub & Umschlag",
              50, "%", 0, 100, 5, "CST-Spanne",
              f"0 % = Untergrenze, 100 % = Obergrenze (exkl. Gebäude/Miete: {hl_low:.2f}–{hl_high:.2f} CHF/EUP)."),
        Param("cst_unload_per_container", "Entladen eines CST-Behälters", "Distributionshub & Umschlag",
              round(sum(container_unload_components(cst)), 2), "CHF/Behälter", 0.05, 20.0, 0.05, "Annahme",
              "Blatt 4 B28: eigener Satz. Standard aus den Mittelpunkten für Personal und Geräte "
              "pro EUP, umgerechnet auf einen vollen CST-Behälter."),
        Param("handling_steps", "Umschläge am Distributionshub", "Distributionshub & Umschlag",
              MIN_DH_HANDLING_STEPS, "Schritte", MIN_DH_HANDLING_STEPS, 4, 1, "Regel",
              "Pflicht: CST-Behälter entladen und Ware bereitstellen/letzte Meile beladen. "
              "Weitere Umschläge nutzen den Palettensatz."),
        Param("count_ch_loading", "Beladen CST-Behälter am Konsolidierungshub als Zusatz-Umschlag zählen",
              "Distributionshub & Umschlag", False, kind="toggle", source="Annahme",
              note="Optionaler Palettensatz am KH. Der Ladeschritt zählt immer zur Durchlaufzeit."),
        Param("chilled_handling", "Aufschlag gekühlter Umschlag", "Distributionshub & Umschlag", 20, "%",
              0, 60, 5, "Annahme", "Referenz: Kühlfahrzeuge +20 % (Citytrans, Datenpaket Blatt 1)."),
        Param("unload_min", "Umschlagzeit je Palette und Schritt", "Distributionshub & Umschlag", 1.0, "min/EUP",
              0.5, 6.0, 0.25, "Team", "Modellzeit je Palette: CST-Behälter am KH beladen sowie "
              "am DH entladen und bereitstellen."),
        Param("dwell_h", "Ø Pufferzeit im Hub vor Beladung", "Distributionshub & Umschlag", 0.5, "h",
              0.0, 4.0, 0.25, "Annahme", "Puffer nach Umschlag und Bereitstellung am Distributionshub."),
        Param("m2_per_eup", "Flächenbedarf pro Palette Tagesdurchsatz", "Distributionshub & Umschlag", 2.0,
              "m²", 0.5, 6.0, 0.25, "Annahme", "Bereitstellfläche inkl. Verkehrsfläche (Blatt 3: eigene Annahme)."),
        Param("fleet_m2", "Fläche pro Fahrzeug (Abstellen/Laden)", "Distributionshub & Umschlag", 30, "m²",
              5, 80, 5, "Annahme", "Abstellplatz inkl. Ladeinfrastruktur."),
        Param("rent_level", "Miete: Position in der CST-Spanne der Lage", "Distributionshub & Umschlag", 50,
              "%", 0, 100, 5, "CST-Spanne", "Lage (Stadtrand/Innenstadt) kommt vom gewählten Hub-Standort."),
        Param("build_instead_of_rent", "Neubau statt Miete (CST-Referenzhub City)",
              "Distributionshub & Umschlag", False, kind="toggle", source="CST",
              note="Kapitalkosten pro m² = Investition/GF × Annuitätsfaktor (40 J., 4 %), ohne Land."),

        # ---------------- Letzte Meile ----------------
        Param("lm_vehicle", "Fahrzeug letzte Meile", "Letzte Meile", "van_electric", kind="select",
              source="Team", options={k: VEHICLE_LABELS[k] for k in
                                      ("van_electric", "truck18_electric", "cargo_bike", "van_diesel")},
              note="Fahrzeuge ≤ 3,5 t dürfen vor 05:00 fahren (kein Nachtfahrverbot)."),
        Param("cap_eup_van", "Kapazität Lieferwagen 3,5 t", "Letzte Meile", 3, "EUP", 1, 5, 1, "Annahme",
              "Laderaum ≈ 3 EUP bzw. 6 Rollcontainer; Gewicht limitiert auf CST-Nutzlast 0,85 t."),
        Param("cap_eup_truck18", "Kapazität E-LKW 18 t", "Letzte Meile", 15, "EUP", 8, 18, 1, "Annahme",
              "Ladefläche 18-t-Koffer ≈ 15 EUP."),
        Param("cap_eup_bike", "Kapazität E-Cargo-Bike", "Letzte Meile", 0.5, "EUP", 0.25, 1.0, 0.25,
              "Annahme", "1 Rollcontainer (= 0,5 EUP) pro Fahrt."),
        Param("cap_kg_bike", "Nutzlast E-Cargo-Bike", "Letzte Meile", 200, "kg", 100, 400, 10, "Annahme",
              "Schwerlast-Cargo-Bike mit Anhänger."),
        Param("v_city", "Ø Geschwindigkeit Stadt (Fahrzeug)", "Letzte Meile", 15, "km/h", 6, 30, 1,
              "Annahme", "Innerstädtisch inkl. Ampeln, Fahrzeug ab Hub. Der LKW hat einen eigenen Wert."),
        Param("v_bike", "Ø Geschwindigkeit Cargo-Bike", "Letzte Meile", 14, "km/h", 8, 25, 1, "Annahme",
              "Velowege, keine Parkplatzsuche."),
        Param("city_detour", "Umwegfaktor Stadt", "Letzte Meile", 1.3, "×", 1.0, 1.8, 0.05, "Annahme",
              "Strassennetz vs. Luftlinie."),
        Param("stop_time_min", "Fixe Zeit pro Stopp (letzte Meile)", "Letzte Meile", 10, "min", 2, 30, 1,
              "Annahme", "Parkieren, Übergabe, Unterschrift mit dem Fahrzeug ab Hub. Der LKW hat einen eigenen Wert."),
        Param("unload_min_per_t", "Entladezeit pro Tonne", "Letzte Meile", 5, "min/t", 2, 20, 1, "CST",
              "Swiss Post Cargo: 5 min pro 1'000 kg (Datenpaket Blatt 4)."),
        Param("load_time_lm", "Beladen pro Tour am Hub", "Letzte Meile", 0.25, "h/Tour", 0.0, 1.0, 0.05,
              "Annahme", "Ware steht bereit (Cross-Dock)."),
        Param("k_tsp", "Daganzo-Konstante k (Tourlänge)", "Letzte Meile", 0.75, "", 0.5, 1.1, 0.01,
              "Annahme", "Tourlänge ≈ k·√(n·A); Literatur 0,7–0,9; mit OR-Tools kalibrierbar."),
        Param("max_shift_h", "Max. Arbeitszeit je Schicht (ohne Pausen)", "Letzte Meile", 9.0, "h", 6, 11,
              0.5, "Annahme", "Planungswert. ARV 1 begrenzt die Lenkzeit auf 9 h/Tag (Art. 5) und die "
              "Arbeitszeit auf Ø 48 h/Woche (Art. 6); 9 h × 5 Tage liegt darunter."),
        Param("legal_breaks", "Gesetzliche Pausen einrechnen", "Letzte Meile", True, kind="toggle",
              source="Regel", note="LKW > 3,5 t: ARV 1 Art. 8 (max. 6 h Arbeit am Stück; 30 min bei 6–9 h, "
              "45 min bei > 9 h; 45 min nach 4,5 h Lenkzeit). Fahrzeuge ≤ 3,5 t: ArG Art. 15 "
              "(15 min > 5,5 h, 30 min > 7 h, 1 h > 9 h). Pausen verlängern die Schicht und "
              "werden zum Stundensatz verrechnet."),

        # ---------------- Fahrzeugkostensätze ----------------
        *[p for key in ("van_diesel", "van_electric", "truck18_diesel", "truck18_electric") for p in (
            Param(f"{key}_var", f"{VEHICLE_LABELS[key]}: variabel", "Fahrzeugkostensätze", v[key].var_chf_km,
                  "CHF/km", 0.0, 4.0, 0.01, "CST", "ASTAG-Kostenmodell (Datenpaket Blatt 2)."),
            Param(f"{key}_fix", f"{VEHICLE_LABELS[key]}: fix (inkl. Chauffeur)", "Fahrzeugkostensätze",
                  v[key].fix_chf_h, "CHF/h", 20.0, 200.0, 0.5, "CST", "Enthält Lohn, Ablöser, Sozialleistungen."),
            Param(f"{key}_payload", f"{VEHICLE_LABELS[key]}: Nutzlast", "Fahrzeugkostensätze",
                  v[key].payload_t, "t", 0.3, 30.0, 0.05, "CST", ""),
        )],
        Param("cargo_bike_var", "E-Cargo-Bike: variabel", "Fahrzeugkostensätze", 0.10, "CHF/km", 0.0, 1.0,
              0.01, "Annahme", "Unterhalt, Energie, Reifen."),
        Param("cargo_bike_fix", "E-Cargo-Bike: fix inkl. Fahrer", "Fahrzeugkostensätze", 42.0, "CHF/h",
              20.0, 90.0, 0.5, "Annahme",
              "Fahrerlohn ≈ 31 CHF/h × 1,19 Sozialabgaben + Fahrzeug (≈ 15'000 CHF / 5 J. / 2'000 h)."),

        # ---------------- Personal ----------------
        Param("wage_year", "Bruttojahreslohn Lager (Median ZH)", "Personal", cst.wage_year, "CHF/Jahr",
              40000, 90000, 500, "CST", "lohncheck.ch Q1 2026. Skaliert den Personalanteil im Umschlag."),
        Param("social_rate", "Arbeitgeberbeiträge", "Personal", cst.social_rate * 100, "%", 10, 30, 0.5,
              "CST", "ASTAG-Basis."),
        Param("paid_hours", "Bezahlte Stunden pro Jahr", "Personal", cst.paid_hours_year, "h", 1600, 2200,
              10, "CST", "Planungsannahme CST."),
        Param("offhours", "Off-Hours-Zuschlag (vor 07:00 / nachts)", "Personal", cst.offhours_surcharge * 100,
              "%", 0, 100, 5, "CST", "Citytrans 04/2025: +50 % auf Fahrzeug- und Personalstunden."),
        Param("handling_min_per_eup", "Personalzeit pro Umschlag", "Personal", 3.0, "min/EUP", 1, 10, 0.5,
              "Annahme", "Für Personalplanung (FTE); Kosten stecken im Umschlagsatz."),

        # ---------------- Emissionen ----------------
        Param("ef_truck18_diesel", "Emissionsfaktor LKW 18 t Diesel", "Emissionen", cst.ef_truck_light_diesel,
              "kg CO2e/km", 0.4, 2.5, 0.01, "CST",
              "mobitool v3.0, LKW 3,5–7,5 t Diesel (Datenpaket Blatt 8 B16). Für 18 t liefert das Paket keinen "
              "Wert pro Fahrzeug-km; ein schwererer LKW stösst pro km mehr aus, der Wert ist daher eine "
              "konservative Untergrenze."),
        Param("ef_van_diesel", "Emissionsfaktor Lieferwagen Diesel", "Emissionen", cst.ef_van_diesel,
              "kg CO2e/km", 0.1, 1.0, 0.01, "CST", "mobitool v3.0 (Datenpaket Blatt 8)."),
        Param("kwh_per_km_van", "Verbrauch E-Lieferwagen", "Emissionen", 0.25, "kWh/km", 0.1, 0.5, 0.01,
              "Annahme", "Herstellerangaben typ. 0,2–0,3 kWh/km."),
        Param("kwh_per_km_truck18", "Verbrauch E-LKW 18 t", "Emissionen", 1.0, "kWh/km", 0.6, 1.6, 0.05,
              "CST", "Praxis ≈ 100 kWh/100 km (konservativ 150, Datenpaket Blatt 1)."),
        Param("ef_electricity", "Strom-Mix ewz", "Emissionen", cst.ef_electricity_kwh, "kg CO2e/kWh",
              0.0, 0.5, 0.001, "CST", "ewz-Stromkennzeichnung 2022 (nur Betrieb)."),
    ]
    P.extend(wtp_assumption_params())
    P.extend(_wtp_cst_params(cst))
    P.extend(revenue_params(cst))
    params = {p.key: p for p in (*P, *TRANSFER_PARAMS)} | ROUTING_PARAMS
    return {k: replace(p, chain=chain_of(k)) for k, p in params.items()} | bundling_params()


def bundling_params() -> dict[str, Param]:
    """Assumptions edited only inside the bundling comparison."""
    group = "Bündelung"
    params = [
        Param("road_pooling", "Strasse ebenfalls gepoolt", group, False, kind="toggle",
              note="Die Versender teilen auf der Strasse Fahrzeuge und Stopps im selben Fenster."),
        Param("harmonized_share", "Anteil Empfänger, die ein gemeinsames Fenster akzeptieren",
              group, 0, "%", 0, 100, 5, note="Zustimmende Adressen wechseln ins Morgenfenster."),
    ]
    labels = {"chamber_share": "Kühlkammeranteil", "chamber_cost": "Mehrkammerfahrzeug",
              "chilled_tour_cost": "Reine Kühltour", "box_cost": "Isolierbox / Kühlrollcontainer",
              "box_eup": "Fassungsvermögen je Behälter"}
    modes = {"legacy": "Bisherige Kalkulation", "separate": "Getrennt",
             "chamber": "Mehrkammerfahrzeug", "boxes": "Isolierboxen"}
    for prefix in ("road", "cst"):
        params.append(Param(f"{prefix}_cooling_mode", "Kühloption", group, "legacy",
                            kind="select", options=modes,
                            note="Fahrzeug- und Behälterkonzept für die Kühlware."))
        for key, (value, unit, lo, hi, step, note) in COOLING_SETTINGS.items():
            params.append(Param(f"{prefix}_{key}", labels[key], group, value,
                                unit, lo, hi, step, note=note))
    return {p.key: replace(p, chain=chain_of(p.key)) for p in params}


def simulation_params() -> dict[str, Param]:
    """Controls owned by the Hub-Simulation tab."""
    group = "Hub-Simulation"
    params = [
        Param("sim_scenario", "Betriebsszenario", group, "normal", kind="select",
              options={"normal": "Normalbetrieb", "peak": "Nachfragespitze",
                       "funicular_outage": "Funicular-Ausfall", "staff_outage": "Personalausfall"},
              note="Je Lauf wird eine Störung vorgegeben, um ihre Wirkung isoliert zu zeigen."),
        Param("sim_intake_min", "Anlieferfenster vor Tourstart", group, 180, "min", 15, 180, 15,
              note="Die Tagesmenge wird vor dem frühesten Tourstart eingeplant. Drei Stunden sind der Ausgangspunkt des Betriebskonzepts."),
        Param("sim_staff", "Geplantes Umschlagpersonal", group, 4, "Personen", 1, 20, 1,
              note="Kleines Team für Entladen, Bereitstellen und Beladen. Eine Person bearbeitet jeweils einen Vorgang."),
        Param("sim_docks", "Rampen für die letzte Meile", group, 3, "Plätze", 1, 20, 1,
              note="Je Platz kann ein Fahrzeug zum Beladen bereitstehen. Die Funicular hat eine eigene Entladestelle."),
        Param("sim_target_pct", "Ziel für Lieferungen im Zeitfenster", group, 95, "%", 50, 100, 1,
              note="Veränderbares Serviceziel für die Suche nach der kleinsten Personalbesetzung."),
        Param("sim_peak_pct", "Zusätzliche Nachfrage", group, 50, "%", 0, 200, 5,
              note="Spitzentag mit proportional mehr EUP, Stopps und Touren je Zeitfenster bei gleicher Flotte."),
        Param("sim_outage_start_h", "Ausfallbeginn Funicular", group, 2.0, "Uhr", 0.0, 23.75, 0.25,
              note="Testet einen Stillstand zu einer frei wählbaren Tageszeit. Standard ist der Beginn der morgendlichen Anlieferung. Da das Tagesvolumen bis zum Tourbeginn vorgeliefert wird, wirkt nur ein Ausfall, der in den geplanten Behälterzulauf fällt."),
        Param("sim_outage_min", "Ausfalldauer Funicular", group, 240, "min", 0, 1440, 15,
              note="Vier Stunden als Standardstressfall. Die aufgelaufenen Behälter folgen nach Wiederanlauf im CST-Takt."),
        Param("sim_absent_staff", "Ausfallendes Personal", group, 2, "Personen", 1, 20, 1,
              note="Die ausgewählte Anzahl geplanter Mitarbeitender fällt für den ganzen Betriebstag aus."),
    ]
    return {param.key: param for param in params}


def defaults(params: dict[str, Param]) -> dict[str, Any]:
    return {k: p.default for k, p in params.items()}
