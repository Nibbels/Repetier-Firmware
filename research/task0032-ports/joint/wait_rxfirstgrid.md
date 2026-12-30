# X44 · Timer0 bis zum nächsten Feature-Tick

Für den [Vordergrund mit aktivem Eintrag](wait_rxfirstfg.md) endet
das Fenster vor B27175. Ab C + 936.000 bis einschließlich
C + 1.176.281 fallen **58 COMPB und 14 Überläufe** hinein.
C ist 120.474.342 auf Arduino #2995.

Der [Prüfer](wait_rxfirstgrid.py) verlängert den
[gebundenen Kalender](wait_rxthermal20.md) um 39 COMPB.
Er übernimmt die Bedingungen des ruhigen Profils einschließlich
Raster, warmer ADC-Probe und ruhender Tasten. Er setzt keinen
festen Tastgrad voraus. Für die eigenen Takte genügt eine frühere
Pfadklasse, deren ausgeschlossene Stellen auch im neuen Aufruf
ausgeschlossen sind.

| Vergleich | Flag ab C | Frühere Klasse | Eigene Takte höchstens |
|---|---:|---|---:|
| B27136, ADC | 1.016.538 | B27008 | 493 |
| B27137, Heizrahmen | 1.020.634 | B27009 | 379 |
| B27144, 39er-Zähler | 1.049.306 | B27105 | 276 |
| B27168, ADC | 1.147.610 | B27072 | 498 |

Die Signatur berücksichtigt PWM-Neustart, Tasten, 39er-Zähler,
Ausgleich und ADC-Veröffentlichung mit der Verzweigung nach
Kanal null oder einem der beiden anderen Kanäle. Für den neuen
Heizrahmen gilt wieder der Ausschluss von Anstieg und Gleichheit
im selben Kanal. Die beiden übersprungenen Vergleiche bei altem
PWM-Zähler 254 dürfen nur bei erneutem Stand 254 übernommen werden.
Der Prüfer kontrolliert die Richtung dieser Inklusion an allen
Paaren des alten Kalenders. O7417 bei +1.082.010 kostet wegen
des Millisekundenübertrags 85 Takte, die übrigen Überläufe je 80.

Alle vier Aufzeichnungen erfüllen die Eigenzeiten. Von Flag bis
RETI beobachtet der Prüfer höchstens 537 bzw. 484 Takte. Diese
Messwerte sind keine Obergrenzen für andere Phasen. Der Aufrufer
muss den Abschluss früherer Dienste sowie die Fortsetzung des
Rasters selbst nachweisen.

Mit aktiven Assertions und beiden Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxfirstgrid_test
python3 -B joint/wait_rxfirstgrid.py "$W/observe4" "$THERMAL20" "$FIRSTFG" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`f429e823d5f613f9672c4bf4dec8ee6e6d465d2164177b999621a7e746ea41b5`.
