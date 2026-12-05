"""Quick controls and preset values for the sidebar.

Only a few key assumptions stay live in the sidebar (``QUICK_SECTIONS``). Every other
adjustable assumption gets its start value from ``config/variables.json`` and is
reachable in the hidden expert menu. CST workbook values are not in the JSON: they
are read from the data pack (``static_params``) and stay fixed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from .params import Param
from .wtp import WTP_GROUP

REPO_ROOT = Path(__file__).resolve().parent.parent
VARIABLES_FILE = REPO_ROOT / "config" / "variables.json"

# Pseudo keys for controls that are not a single Param.
RING = "ring"            # ring_min + ring_max as one range slider
MAIN_HAUL = "main_haul"  # main-haul price for the comparison banner


@dataclass(frozen=True)
class Quick:
    key: str
    label: str
    help: str
    fmt: str | None = None


QUICK_SECTIONS: list[tuple[str, list[Quick]]] = [
    ("📦 Nachfrage", [
        Quick("eup_grocer", "Paletten je Laden", "Paletten pro Tag und Lebensmittelladen.", "%.1f Pal."),
        Quick("eup_restaurant", "Paletten je Restaurant", "Paletten pro Tag und Restaurant (2 Rollcontainer = 1 Palette).",
              "%.2f Pal."),
        Quick("bundling", "Gemeinsam beliefern",
              "An: beide Grosshändler fahren ab Hub auf denselben Touren. Aus: jeder fährt eigene Touren."),
    ]),
    ("🚐 Letzte Meile", [
        Quick("lm_vehicle", "Fahrzeug", "Fahrzeug ab Distributionshub."),
        Quick("ops_start", "Tourstart ab", "Frühester Ladebeginn am Hub (nur CST-Kette). "
              "Greift nur, wenn die Ware schon am Hub ist: mit den Startwerten frühestens 05:00 "
              "(Ware bereit am KH 02:30 + Hauptlauf + Umschlag). Zugestellt wird ab Beginn des "
              "Frühfensters; der LKW fährt zu seiner heutigen Abfahrtszeit."),
        Quick("stop_time_min", "Zeit pro Stopp", "Parkieren, Übergabe, Unterschrift mit dem Fahrzeug ab Hub. "
              "Der LKW hat einen eigenen Wert unter '⚙️ Alle Annahmen'.", "%d min"),
        Quick("handling_min_per_eup", "Umschlagzeit", "Personalzeit pro Palette und Umschlag am Hub.", "%.1f min"),
    ]),
    ("🚇 Hub & Hauptlauf", [
        Quick(RING, "Hub-Abstand zum KH", "Erlaubter Abstand Distributionshub ↔ Konsolidierungshub (Luftlinie)."
              " Der Hub wird in diesem Ring optimal gewählt.", "%d km"),
        Quick(MAIN_HAUL, "Hauptlauf-Preis", "Preis des Funiculars pro Palette, nur für den Vergleich mit dem LKW. "
              "0 = Hauptlauf nicht eingepreist.", "%d CHF"),
    ]),
    (f"💰 {WTP_GROUP}", [
        Quick("wtp_A_window_price", "A · Zeitfenster-Aufpreis",
              "Angenommener Anteil der Preisreferenz für ein 2-Stunden-Fenster.", "%g %%"),
        Quick("wtp_B_window_price", "B · Zeitfenster-Aufpreis",
              "Angenommener Anteil der Preisreferenz für ein 2-Stunden-Fenster.", "%g %%"),
        Quick("wtp_A_window_acceptance", "A · Zeitfenster-Akzeptanz",
              "Anteil des Versandvolumens, für den A diesen Aufpreis akzeptiert.", "%d %%"),
        Quick("wtp_B_window_acceptance", "B · Zeitfenster-Akzeptanz",
              "Anteil des Versandvolumens, für den B diesen Aufpreis akzeptiert.", "%d %%"),
    ]),
]

QUICK_KEYS = {q.key for _, qs in QUICK_SECTIONS for q in qs}
QUICK_PARAM_KEYS = (QUICK_KEYS - {RING, MAIN_HAUL}) | {"ring_min", "ring_max"}
SELECTION_DEFAULTS = {"ch": "haerkingen", "dh": "auto", MAIN_HAUL: 0.0}
MAIN_HAUL_RANGE = (0, 150, 1)


class VariablesError(ValueError):
    """Raised when config/variables.json does not match the parameter registry."""


def load_variables(path: Path = VARIABLES_FILE) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (parameter values, selection values) from the JSON file.

    Parameters are grouped by sidebar group in the file; groups are only for reading.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    values: dict[str, Any] = {}
    for group, entries in data.get("variablen", {}).items():
        for key, value in entries.items():
            if key in values:
                raise VariablesError(f"{key} doppelt in {path.name} (Gruppe {group})")
            values[key] = value
    return values, SELECTION_DEFAULTS | data.get("auswahl", {})


def _check(prm: Param, value: Any) -> None:
    if prm.kind == "toggle":
        ok = isinstance(value, bool)
    elif prm.kind == "select":
        ok = value in prm.options
    elif prm.kind == "multiselect":
        ok = isinstance(value, list) and all(v in prm.options for v in value)
    else:
        ok = (isinstance(value, (int, float)) and not isinstance(value, bool)
              and prm.min <= value <= prm.max)
    if not ok:
        raise VariablesError(f"{prm.key} = {value!r} passt nicht zu {prm.kind} "
                             f"({prm.min}–{prm.max} / {list(prm.options) or ''})")


def apply_variables(adjustable: dict[str, Param], values: dict[str, Any]) -> dict[str, Param]:
    """Use the JSON values as defaults. Unknown keys and CST values are rejected."""
    unknown = values.keys() - adjustable.keys()
    if unknown:
        raise VariablesError(f"Unbekannt oder CST-Datenwert (nicht einstellbar): {', '.join(sorted(unknown))}")
    out = {}
    for key, prm in adjustable.items():
        if key in values:
            _check(prm, values[key])
            prm = replace(prm, default=values[key])
        out[key] = prm
    if out["ring_min"].default > out["ring_max"].default:
        raise VariablesError("ring_min ist grösser als ring_max")
    return out


def dump_variables(adjustable: dict[str, Param], groups: list[str], selection: dict[str, Any]) -> str:
    """Serialise current defaults in the file layout (used to regenerate the JSON)."""
    by_group: dict[str, dict[str, Any]] = {}
    for g in groups + sorted({p.group for p in adjustable.values()} - set(groups)):
        entries = {k: p.default for k, p in adjustable.items() if p.group == g}
        if entries:
            by_group[g] = entries
    doc = {
        "_hinweis": "Startwerte aller einstellbaren Annahmen. Die wichtigsten sind in der Sidebar live "
                    "änderbar, alle anderen unter '⚙️ Alle Annahmen'. CST-Datenwerte stehen nicht hier: "
                    "sie kommen aus dem Excel und sind fix. Gültige Bereiche: cst/params.py.",
        "auswahl": selection,
        "variablen": by_group,
    }
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
