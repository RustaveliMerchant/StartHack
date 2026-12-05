# Version 1.5.1 – Übersichtlichere Backtest-Heatmap

Basis: `prototype/v1.5.0`. Zusammengeführt: `feat/backtest-heatmap`.

## Änderungen im Tab «📊 Backtest Verkehr»

- Fälle ohne Zeitvergleich erscheinen als farbige Felder mit Legende statt als ✖:
  grün = nur CST lieferfähig, gelb = nur Strasse lieferfähig, grau = keine Kette lieferfähig.
- Vergleichbare Felder zeigen die Zeitersparnis von CST in Minuten direkt im Feld; die Farbskala ist symmetrisch um 0.
- Gestrichelte Linie markiert den Normalbetrieb (Ware am KH bereit, Standard 02:30).
- Stundenachse ohne Schräglage (00–23), Abstände zwischen den Feldern, erklärende Bildunterschrift.

## Hinweis zur Lesart

Die x-Achse ist die Bereitstellung am Konsolidierungshub, nicht die Lieferzeit. Ab etwa 04:00 verpasst der direkte LKW das Frühfenster der Lebensmittelhändler (05:00–07:00), später auch CST. Ein Tag gilt nur als lieferfähig, wenn alle Lieferfenster erreicht werden. Für spätere Stunden das Lieferfenster «Morgen» oder «Tag» wählen.

## Tests

- `pytest`: 182 bestanden
- Streamlit-AppTest: 11 Tabs, keine Exceptions
