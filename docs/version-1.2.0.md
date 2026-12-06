# CST Letzte Meile · Prototyp v1.2.0

Release-Übersicht für `prototype/v1.2.0`. Die Theorie, Formeln und Grenzen jedes Bausteins stehen in den verlinkten Einzeldokumenten. Basis ist v1.0.0 ([version-1.0.0.md](version-1.0.0.md)).

## Inhalt gegenüber v1.0.0

| Baustein | Was er leistet | Dokument |
|---|---|---|
| Tourenvergleich und k-Kalibrierung (PR #1) | OR-Tools-Touren für Strasse und Hub nebeneinander, Daganzo-k aus optimierten Touren, gemischte Flotte als Option | [v1.1-routing.md](v1.1-routing.md) |
| Team-Ergänzungen v1.1.0 | Workbook-Parameter, Zielauswahl, Fahrerlimits, Strassen-Baseline | [integration-static-params.md](integration-static-params.md), [integration-destinations.md](integration-destinations.md), [integration-drivers-baseline.md](integration-drivers-baseline.md) |
| Modellkorrekturen v1.0.1 (PR #3) | Lieferfähigkeit pro Tour, gemeinsame Zeitachse ab Bereitstellung am Konsolidierungshub, getrennte DH-Umschlagsätze | [version-1.0.1.md](version-1.0.1.md) |
| Hub-Simulation (PR #3) | SimPy-Tagessimulation von Hub und letzter Meile mit Störszenarien wie dem Funicular-Ausfall | [v1.1-hub-simulation.md](v1.1-hub-simulation.md) |
| Echte Strassenrouten (PR #5) | OSRM-Distanzen und -Fahrzeiten statt Luftlinie, Touren auf echten Strassen in der Karte, gemessener Umwegfaktor, Offline-Cache | [v1.2-real-roads.md](v1.2-real-roads.md) |
| Warenweitergabe (PR #4) | Geschäfte geben Ware an das nächste Geschäft oder zurück zum Distributionshub. Abholung und Zustellung laufen auf derselben Tour (OR-Tools Pickup & Delivery) und werden mit einem separaten Kurier verglichen | [v1.2-goods-transfer.md](v1.2-goods-transfer.md) |

## Kernformeln

- Preisdeckel des Hauptlaufs: `Margin = c_Strasse − c_Hub` pro EUP. Ist eine Kette nicht lieferfähig, gibt es keinen Wert.
- Gemeinsame Zeitachse: Beide Ketten starten zur Bereitstellung am Konsolidierungshub (`kh_ready_h`, Standard 02:30, konservativ). Die Strasse wartet `road_dep_wait` auf Bündelung und braucht dazu ihre Ladezeit. Die CST-Kette braucht Förderung, Umladen und Puffer.
- Umwegfaktor (gemessen) = Σ Strassen-km / Σ Luftlinien-km über dieselben Paare.
- Warenweitergabe: `Δ Margin = (Kurierkosten pro Tag − Hub-Transferkosten pro Tag) / Hauptlauf-EUP pro Tag`.

## Standardwert und Sensitivität

Härkingen → Lagerstrasse, Kreis 4, Vollkosten. Ohne Warenweitergabe beträgt Margin **89,88 CHF/EUP**. Mit Strassendistanzen aus OSRM verschiebt sich der Wert je nach Umwegfaktor.

Die Bereitstellungszeit am Konsolidierungshub wirkt am stärksten: 02:30 → 89,88, 02:45 → 111,21 und 03:00 → 160,81 CHF/EUP. Sie ist deshalb ein Regler mit der Quelle «Annahme» und steht im Tornado-Diagramm. Die Auditfälle stehen in [version-1.0.1.md](version-1.0.1.md#vergleich-der-auditfälle).

## Prüfung

65 Tests bestehen (`python3 -m pytest -q`). Ein Streamlit-AppTest lief über alle Tabs ohne Fehler. Die Modelltests brauchen das lokale CST-Datenpaket; ohne dieses Paket werden sie übersprungen. Das Repository hat keine GitHub-CI (`.no-mistakes.yaml`: `no_ci: true` auf `main`).

## Offene Punkte für v1.3

- Restliche Befunde des Modell-Audits: Marktpreis- und Vollkostenbasis sauber trennen, Dieselkorrektur nur auf Fahrleistungen, Flottenauslastung im Fixkostensatz, Ladeeinheiten und Kühlkette.
- Zahlungsbereitschaft der Empfänger und Versender (Interviews, Pilotangebot).
- Backtest der Fahrzeiten mit historischen Verkehrsdaten.
- Offene Fragen an CST-Mentoren: Fährt der Funicular nachts? Zählt das Beladen der Behälter am Konsolidierungshub als zusätzlicher Umschlag?
