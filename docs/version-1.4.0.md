# CST Letzte Meile · Prototyp v1.4.0

Release-Übersicht für `prototype/v1.4.0`. Basis ist `prototype/v1.3.0` (= Teamstand v1.2.1 mit vereinfachten Reglern und `config/variables.json`), Vorgänger-Release ist [version-1.2.0.md](version-1.2.0.md).

## Neue Bausteine

| Branch | Was er leistet | Dokument |
|---|---|---|
| `feat/independent-road` | Strassen- und CST-Kette rechnen unabhängig voneinander. Jeder Parameter gehört zu genau einer Kette: geteilt, Strasse oder CST (`cst/chains.py`). Liest eine Kette einen Wert der anderen, gibt es einen `CouplingError`. Der LKW fährt zu seiner eigenen Abfahrtszeit. Stoppzeit, Stadtgeschwindigkeit, Umwegfaktor, k und Van-Kapazität gibt es für die Strasse separat. | Commit `6cb4b4a` |
| `feat/legal-breaks` | Gesetzliche Pausen nach ARV 1 Art. 8 und ArG Art. 15 verlängern jede Fahrzeugschicht. Muss eine Pause ins Lieferfenster fallen, verkürzt sie die nutzbare Fensterzeit. Pausenstunden werden zum Fahrzeugsatz verrechnet. LKW fahren höchstens 9 h (ARV 1 Art. 5). | Commit `24a8751` |
| `feat/wtp-matrix` | Matrix der Zahlungsbereitschaft: Versender und Empfänger × enge Zeitfenster, emissionsfreie Lieferung, Nacht-/Frühlieferung und Verzicht auf Lager. Jede Zelle hat eine Evidenzstufe. Neue Kennzahl «Margin inkl. Mehrerlös», dazu Sensitivität, Interviewfragen und CSV-Export. | [v1.3-zahlungsbereitschaft.md](v1.3-zahlungsbereitschaft.md) |

## Kennzahlen im Standardfall

Härkingen → Kreis 4, Vollkosten, laut den Commit-Notizen der beiden Branches:

- Mit unabhängiger Strassenkette: Margin = 95,88 CHF/EUP.
- Mit gesetzlichen Pausen: Margin = **96,26 CHF/EUP**.

«Margin inkl. Mehrerlös» zeigt zusätzlich den gewichteten Aufpreis, den die Versender zahlen. Dieser Wert stützt sich auf markierte Annahmen, bis Interviews ihn bestätigen.

## Integration

- `feat/legal-breaks` enthält `feat/independent-road` bereits. Beide wurden zusammen mit `--no-ff` gemergt, danach `feat/wtp-matrix`.
- Einziger Konflikt: `build_params` in `cst/params.py`. Die Parameter der Zahlungsbereitschaft kommen zu den übrigen Parametern und erhalten über `chain_of` die Kette «geteilt». Sie betreffen den Erlös und keine der beiden Kostenketten.

## Prüfung

- 144 Tests bestehen (`python3 -m pytest -q`, mit lokalem CST-Datenpaket).
- Streamlit-AppTest: alle 9 Tabs laden ohne Exception.
- Das Repository hat keine GitHub-CI (`no_ci: true` auf `main`).

## Offen für die nächste Version

- Zusätzliche Ertragsquellen: Retouren, Leergut, Hubflächen, Gemeindedienste.
- Pilotvorschlag (Minimum Viable Pilot).
- Vergleich der Ladeeinheiten: EUP, Rollcontainer, Micro-Hub-Box.
- Belegte Emissionsfaktoren.
- Die übrigen Audit-Befunde, siehe [version-1.2.0.md](version-1.2.0.md#offene-punkte-für-v13).
