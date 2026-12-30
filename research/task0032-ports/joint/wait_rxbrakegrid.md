# X44 · Timer0 von B27761 bis vor B28152

**Bei N50 liegen O7573 und B27776 bei C + 3.637.914 und
+3.637.978.** Für das Paar reichen 573 eigene Takte. Im weiteren
Verlauf trifft bei B28000 eine ADC-Veröffentlichung auf die
Kompensation. Dort sind für das Paar 643 Takte anzusetzen.
C ist 120.474.342 auf Arduino #2995.

## Anschluss an den vorigen Kalender

Der [Prüfer](wait_rxbrakegrid.py) beginnt bei O7569, +3.572.378.
O7569 und B27760 überschneiden sich mit dem
[vorigen Kalender](wait_rxcruisegrid.md). Ältere Dienste sind bei
den dortigen Antwortzeiten bereits abgeschlossen. Ohne Überlappung
kommen 391 COMPB und 98 Überläufe mit zusammen höchstens
122.593 und 7.855 eigenen Takten hinzu. Der letzte Überlauf O7667
bei +5.178.010 ist enthalten. B28152 folgt 64 Takte später und
liegt bereits außerhalb. Bei einem Anschluss ist der ältere Überlauf
zu berücksichtigen.

Es gelten das [ruhige Profil](wait_rxpoll.md), die warme ADC-Probe
und das reguläre Timer0-Raster. Die Antwortgrenzen von 2.528 für
COMPB und 16.383 für Überläufe bleiben gesondert nachzuweisen. Ab
dem gebundenen Schnitt bei +2.245.911 reichen die
[Heiz- und Fortschrittsfristen](wait_rxcruiselease.md) mindestens
bis +5.180.601. Eine weitere positive Heizanforderung nach B27761
wird dafür nicht vorausgesetzt. Beide PWM-Kanäle und alle rohen
Anforderungen bleiben in der Kostenrechnung offen.

## Fälligkeiten um N50

`calendar(begin,end)` gibt für beide Dienste Nummer, Flagzeit ab C
und maximale Eigenzeit einschließlich Eintritt und RETI zurück.
Die Grenzen gelten einschließlich. `pairs()` enthält alle 98
vollständigen Paare mit 64 Takten Abstand. Bei einem Fenster von
weniger als 4.032 Takten zwischen den berücksichtigten Flags
kommt nur diese Anordnung infrage.

| COMPB | Flag ab C | COMPB bis | Überlauf 64 Takte davor | Zusammen bis |
|---|---:|---:|---|---:|
| B27772 | 3.621.594 | 270 | O7572 | 350 |
| B27773 | 3.625.690 | 270 | | |
| B27774 | 3.629.786 | 339 | | |
| B27775 | 3.633.882 | 339 | | |
| B27776 | 3.637.978 | 493 | O7573 | 573 |
| B27777 | 3.642.074 | 379 | | |

Am Beginn des Fensters ab B27772 muss ein möglicher älterer Rest
von O7572 berücksichtigt werden. Bei B27776 entfallen beide
PWM-Ausschaltpfade wegen des alten Zählerstands 254. Die Firmware
veröffentlicht die ADC-Serie von Kanal 0. Erst der nächste
Aufruf beginnt den Heizrahmen.

## Weitere Sonderfälle

* Der Temperaturtick B27761 bei +3.576.538 setzt beide Bits.
  Ohne Tasten kostet er 280 Takte. Der Feature-Tick B27957 bei
  +4.379.354 setzt nur das zweite Bit und kostet 267 Takte.
* B28000 bei +4.555.482 veröffentlicht Kanal 1 und löst den
  Ausgleich mit Watchdog-Prüfung aus. Der vollständige Pfad kostet
  höchstens 563 Takte. O7629 bei +4.555.418 benötigt weitere 80.
  Alle anderen vollständigen Paare bleiben bei höchstens 578 Takten.
* Ohne ADC-Veröffentlichung reichen für einen einzelnen COMPB
  407 Takte. Das teuerste Paar ohne Veröffentlichung ist B27812
  mit O7582 bei 415 Takten. Die längeren Überläufe O7584, O7625
  und O7667 benötigen jeweils 85 Takte, die übrigen 80.

Der Prüfer kontrolliert jeden Tabellenwert mit der bisherigen
Rechenvorschrift und anschließend gegen vollständige Wege bis RETI
im verknüpften Graphen mit 17.013 Zuständen. Die vier
Referenzfahrten bestätigen sämtliche Fälligkeiten und Obergrenzen.
B27761, B27776, B27957 und B28000 dauern dort 274, 485, 261 und
552 Takte. Vom Flag bis RETI wurden höchstens 569 Takte für COMPB
und 768 Takte für Überläufe beobachtet.

Ab `research/task0032-ports` mit aktiven Assertions und allen
Ergebniszeilen einschließlich LF.

```sh
python3 -B -m unittest joint.wait_rxbrakegrid_test joint.wait_rxcruisegrid_test
python3 -B joint/wait_rxbrakegrid.py "$W/source" "$W/2995.zip" "$TRACES" "$CRUISEGRID" "$CRUISELEASE" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`11cd26e7a47ef3d91a89db37976ced75526b6bf83efad653e10219545a8dee2b`.
Keine Freigabe am Gerät.
