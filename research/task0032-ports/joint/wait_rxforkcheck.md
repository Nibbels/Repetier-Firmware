# X44 · Nachprüfung von N238 bis N273 in einem Lauf

Der [Prüfer](wait_rxforkcheck.py) erzeugt aus fünf Vorberichten
29 verknüpfte Zwischenberichte, die [Gesamtrechnung](wait_rxforkcomplete.md)
und die ergänzenden Prüfungen für N252, N269, B33626 und M400.
Die Einzelschritte verwenden die ursprünglichen Prüffunktionen.
Die Prüfungen laufen mit aktivierten Assertions in der Umgebung von
`research/task0032-ports`. Ausgaben gehören in ein Arbeitsverzeichnis
außerhalb des Repositorys.

## Eingaben

- `source` ist der unveränderte Quellbaum von `1b16d032` mit
  `Repetier/`. `2995.zip` ist das Arduino-Archiv mit RF2000-X44.
- `observe4` enthält die vier [Aufzeichnungen](wait_observe.md)
  mit 0, 200, 275 und 500 ms Pause. `snapfg30c` enthält die
  [Vordergrund- und Rückkehrzustände](wait_rxforkfgboot.md)
  einschließlich der Einzelabbilder. Die vier alten Eingänge
  werden daraus temporär wiederhergestellt und gegen die
  [eigenen Prüfsummen](wait_rxforkboot.py) geprüft.
- In `reports` liegen die sortierten Ergebniszeilen mit LF von
  [BRAKETX](wait_rxbraketx.md), [LASTCUT](wait_rxlastcut.md),
  [LASTFG](wait_rxlastfg.md), [LASTSPAN](wait_rxlastspan.md)
  und [FORKGRID](wait_rxforkgrid.md). Dateiname jeweils wie
  die Großbuchstaben in der Liste plus `.out`. Der Lauf prüft
  die fünf Eingaben auf unveränderten Inhalt. Ihre früheren
  Voraussetzungen, insbesondere der Abschnitt bis N237 und das
  Timer0-Raster, bleiben eigenständige Nachweise.

```sh
python3 -B -m unittest joint.wait_rxforkcheck_test
python3 -B -m joint.wait_rxforkcheck source 2995.zip observe4 snapfg30c reports
```

Der Prüfer bestimmt die Reihenfolge aus den Abhängigkeiten der
Verbraucher und verwirft widersprüchliche Prüfsummen. Eine neue
Ergebniszeile wird erst nach dem Vergleich ihrer Prüfsumme angelegt.
Beim Wiederholen können bereits verifizierte Berichte im selben
Verzeichnis bleiben. Bei einem falschen oder unvollständigen
Bericht stoppt der Lauf und überschreibt die Datei nicht. Für die
vollständige Neuberechnung genügt ein neues Verzeichnis mit den
fünf Eingaben. Die abschließenden Prüfungen laufen in beiden Fällen.

Die Grenzwerte der drei alternativen Rechnungen stehen im Feld
`alternatives`. Sie behalten ihre jeweils eigenen Voraussetzungen.
Der Wert unter `complete` gehört zur ursprünglichen Zuordnung.
Die gemeinsame Zeitrechnung für beliebige Eingänge und die
Hardwareabnahme bleiben offen.

SHA-256 von WAIT_RXFORKCHECK einschließlich LF
`cca188d40228a5c858d0eb482a6102bccaa902cd71492473463da5bd131a8925`.
