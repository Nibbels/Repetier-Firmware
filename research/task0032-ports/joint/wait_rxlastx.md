# X44 · Timer1 bis einschließlich N237

[LASTX](wait_rxlastx.py) prüft 17 Schritte der drei letzten
Empfangsfenster vor der Pausenabweichung bei N238 für #2995.
Der Eingang von [FLOWCUT](wait_rxflowcut.md) nach X6674 bei
C + 22.741.319 bindet N187 bis N193. Die ersten vier Linien
überlappen mit [FLOWX](wait_rxflowx.md).

| Paket | Erfasste Schritte | Linienwechsel | Positiver E-Puls |
|---|---|---|---|
| N235 | X6714–6718 | – | X6716 |
| N236 | X6736–6741 | X6736 | X6737 |
| N237 | X6766–6771 | X6766 | X6767 |

Die Rate bleibt bei 6.080 Schritten je Sekunde und das Intervall
ab Anker bei 2.632 Takten mit aktiver TOP-Sicherung. Der Vorhalt
bleibt bei 14. Nach X6771 beträgt der Nettozähler 635. N235 und
N236 beginnen bei Z249 mit Soll- und Istkorrektur −7, N237 bei
Z248 mit −8. Innerhalb der drei Fenster muss der Z-Block bei
jedem Timer1-Aufruf unverändert bleiben.

Der Übergang zwischen N236 und N237, COMPA und die RX-Fristen
sind separat nachzuweisen. Die Zeitrechnung muss das Fenster
von N237 vor dem frühesten möglichen Einfluss von N238 schließen.
Der Prüfer lehnt N238 ab.

## Reproduktion

Drei Belegungen, drei AVR-Ausgangszustände und vier OCR0A-Abstände
ergeben 612 Aufrufe in acht Pfadklassen. Die [Tests](wait_rxlastx_test.py)
prüfen auch die Abschnittsgrenze. Eingaben sind die Ergebniszeilen
mit LF und das Speicherbild nach X6674 mit 8.704 Bytes und 32
Registern. Alternativ ersetzen die sechs Simulationseingaben von
TAILCUT das Speicherbild.

```sh
python3 -B -m unittest joint.wait_rxlastx_test
python3 -B joint/wait_rxlastx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$FLOWX" "$FLOWCUT" "$X6674" | sha256sum
```

SHA-256 von `WAIT_RXLASTX` mit LF
`b081aad36564897f904005a7113d1615f24e517b15dc14804461dc344481b2c5`.
Keine Hardwarefreigabe.
