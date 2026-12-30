# X44 · Timer0 vom Feature-Tick bis vor B27370

**B27175 bei C + 1.176.282 kostet höchstens 336 eigene Takte.**
Der Zähler erreicht 196. Der genommene Sprung bei `0xdffc` führt
über `0xe000` zur Veröffentlichung des Feature-Bits bei `0xe002`.
Dieser Abschnitt benötigt fünf Takte bis `0xe006`. Der reguläre
Weg über den zweiten Vergleich bei `0xe2d2` braucht acht.
Das Temperaturbit wird erst bei B27370 gesetzt. Die Folgen des
Feature-Bits im Vordergrund sind gesondert zu prüfen.

Der [Kalender](wait_rxnextgrid.py) gilt für Arduino #2995 und
C = 120.474.342. `calendar(begin,end)` liefert zwei Listen aus
Dienstnummer, Flagzeit ab C und Eigenzeit einschließlich Eintritt
und RETI. Beide Grenzen sind inklusiv. Von +1.160.000 bis
+1.975.001 umfasst er 198 COMPB und 50 Überläufe. B27172 bis
B27174 und O7422 stimmen mit dem [vorigen Kalender](wait_rxfirstgrid.md)
überein. Wer bereits bei +1.160.000 einsetzt, muss mögliche Reste
von B27171 ab +1.159.898 und O7421 ab +1.147.546 berücksichtigen.

Es gelten unverändert die [Timer0-Bedingungen](wait_rxthermal20.md).
Dazu gehören der ungestörte Heizbetrieb, ruhende Tasten, X24 aus,
das bestätigte Raster und die warme ADC-Probe. Für die Fortsetzung
genügen jeweils RETI bis Flag + 2.528 für COMPB und Flag + 16.383
für den Überlauf. Der Kalender setzt diese Antwortzeiten voraus.

| COMPB | Funktion | Flag ab C | Höchstens eigene Takte |
|---|---|---:|---:|
| 27175 | Feature | 1.176.282 | 336 |
| 27187 | Ausgleich mit Tasten | 1.225.434 | 404 |
| 27200 | ADC 0 → 1 | 1.278.682 | 495 |
| 27232 | ADC 1 → 2 | 1.409.754 | 495 |
| 27250 | Ausgleich mit Tasten | 1.483.482 | 407 |
| 27264 | ADC 2 → 0 bei PWM 254 | 1.540.826 | 496 |
| 27265 | Heizrahmen | 1.544.922 | 379 |
| 27296 | ADC 0 → 1 | 1.671.898 | 495 |
| 27312 | Ausgleich ohne Tasten | 1.737.434 | 335 |
| 27328 | ADC 1 → 2 | 1.802.970 | 495 |
| 27360 | ADC 2 → 0 | 1.934.042 | 498 |

Die übrigen COMPB kosten 270 oder mit Tasten 339 Takte, jeweils
zuzüglich sechs beim 39er-Zähler. O7459 bei +1.770.138 braucht
85 Takte, die übrigen Überläufe je 80.

Der Prüfer gleicht die Ausschlüsse für alle 133 ursprünglichen
COMPB mit `wait_rxthermal20` ab. Er berechnet die längsten
vollständigen Pfade im verknüpften Graphen mit 17.013 Knoten.
Bei B27264 entfallen wegen des PWM-Zählerstands 254 die Ausgänge
`0xdf6e` und `0xdf80`. Dadurch genügen gegenüber B27360 zwei
Takte weniger. Bei B27265 gilt wie bei B27009 der gegenseitige
Ausschluss von Anstieg und Gleichheit pro Kanal. Der ungekoppelte
Graph ließe 381 Takte zu.

Die vier Referenzfahrten bestätigen alle Fälligkeiten,
Eigenzeitgrenzen und die Reihenfolge der sechs ADC-Veröffentlichungen.
B27175 dauert dort 330 Takte. Von Flag bis RETI wurden höchstens
552 Takte für COMPB und 704 für Überläufe beobachtet.

Mit der unveränderten Ergebniszeile `WAIT_RXFIRSTGRID` samt LF
ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_rxnextgrid_test
python3 -B joint/wait_rxnextgrid.py "$W/source" "$W/2995.zip" "$TRACES" "$FIRSTGRID" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`102578ffe8939aa52451a97b71112d4cf6abbff55f7fc0683b0f62c6cde5aafd`.
Die [Tests](wait_rxnextgrid_test.py) prüfen die Übergänge, einen
geänderten ADC-Kanal und die Intervallgrenzen. Keine Hardwarefreigabe.
