# X44 · Timer1 an drei steigenden Geschwindigkeitsgrenzen

[RISEX](wait_rxrisex.py) prüft 77 Schritte in N188 bis N202
für #2995. Die Eingänge sind [FULLX](wait_rxfullx.md) und
[FULLCUT](wait_rxfullcut.md) einschließlich des Speicherbildes
bei C + 17.858.917 nach X5265. N141 bis N143 überlappen mit
der bisherigen Tabelle. Insgesamt werden N141 bis N159 geprüft.

| Paket | Erfasste Schritte | Linienwechsel | Positiver E-Puls |
|---|---|---|---|
| N188 | X5302–5306 | X5303 | X5304 |
| N189 | X5337–5342 | – | X5342 |
| N190 | X5362–5366 | X5364 | X5365 |
| N191 | X5389–5393 | – | – |
| N192 | X5422–5426 | X5425 | X5426 |
| N193 | X5450–5454 | – | – |
| N194 | X5480–5484 | – | – |
| N195 | X5514–5518 | X5517 | X5518 |
| N196 | X5543–5547 | X5547 | – |
| N197 | X5579–5583 | – | X5579 |
| N198 | X5603–5607 | – | – |
| N199 | X5633–5638 | – | – |
| N200 | X5663–5667 | – | – |
| N201 | X5695–5699 | – | – |
| N202 | X5728–5732 | X5730 | X5731 |

X5273, X5486 und X5700 erhöhen die Energie zunächst jeweils
um 457.140. Innerhalb der Empfangsfenster sind die neuen Raten
bereits konstant. Bis N194 gelten 5.797 Schritte je Sekunde und
2.761 Takte ab Anker, bis N201 anschließend 5.927 und 2.700.
N202 hat 5.999 und 2.668. Die TOP-Sicherung bleibt aktiv.
Der Vorhalt bleibt bei 13 und der Nettozähler erreicht 515 nach
X5732. Die vier Klassen aus [HIGHX](wait_rxhighx.md) genügen.

Die 2.772 gekoppelten Aufrufe prüfen drei Belegungen, drei
AVR-Ausgangszustände und vier OCR0A-Differenzen. Bei N194, N199
und N200 ist noch ein Ausschalttermin aktiv. Zwischen N196 und
N197 korrigiert X5571 die Z-Position von 252 auf 251. Die
Eingangsschnitte müssen die zugehörigen Soll- und Istwerte −4
bzw. −5 bestätigen. Der Prüfer fordert nach jedem Timer1-Aufruf
einen unveränderten Z-Block. Die Veröffentlichung zwischen den
Fenstern, die [COMPA-Frist](wait_rxlead.md) und die RX-Fristen
sind separat nachzuweisen. Keine Hardwarefreigabe.

## Reproduktion

Die [Tests](wait_rxrisex_test.py) prüfen auch ein fehlendes
Ausschalten und einen veralteten Z-Wert. Eingaben sind die
Ergebniszeilen mit LF und das Speicherbild nach X5265 mit 8.704
Bytes und 32 Registern. Alternativ ersetzen die sechs
Simulationseingaben von TAILCUT das Speicherbild.

```sh
python3 -B -m unittest joint.wait_rxrisex_test
python3 -B joint/wait_rxrisex.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$FULLX" "$FULLCUT" "$X5265" | sha256sum
```

SHA-256 von `WAIT_RXRISEX` mit LF
`eb9e56110de025426f3e50a2eca02e75d5950dae1509e730008cf7980a9f077a`.
