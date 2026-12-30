# X44 · Timer1 bei konstant 6.080 Schritten je Sekunde

[FLOWX](wait_rxflowx.py) prüft 91 Schritte in N219 bis N234 für
#2995. Das Speicherbild von [RUNCUT](wait_rxruncut.md) nach X6213
bei C + 21.160.146 bindet N172 bis N190. Die ersten vier Linien
überlappen mit [RUNX](wait_rxrunx.md). Das Sollintervall beträgt
2.632 Takte ab Anker. Die Sicherung für späte TOP-Schreibungen
bleibt aktiv. Der Vorhalt bleibt bei 14 und der Nettozähler
erreicht 624 nach X6680.

| Paket | Erfasste Schritte | Linienwechsel | Positiver E-Puls |
|---|---|---|---|
| N219 | X6258–6263 | – | – |
| N220 | X6285–6290 | – | X6290 |
| N221 | X6310–6315 | – | X6310 |
| N222 | X6337–6341 | X6340 | X6341 |
| N223 | X6364–6369 | – | – |
| N224 | X6399–6403 | X6401 | X6402 |
| N225 | X6431–6436 | X6431 | X6432 |
| N226 | X6466–6471 | – | – |
| N227 | X6489–6494 | X6492 | X6493 |
| N228 | X6519–6524 | X6522 | X6523 |
| N229 | X6549–6554 | X6553 | X6554 |
| N230 | X6574–6578 | – | X6576 |
| N231 | X6599–6604 | – | X6604 |
| N232 | X6628–6632 | – | – |
| N233 | X6653–6657 | – | – |
| N234 | X6675–6680 | X6675 | X6676 |

Bei N223 und N233 ist beim Eintritt noch der Ausschalttermin
des vorherigen E-Pulses aktiv. Zwischen N223 und N224 wechselt
Z von 250 auf 249. Die Eingänge verlangen vor dem Wechsel
Soll- und Istkorrektur −6 und danach −7. Der Prüfer fordert
nach jedem erfassten Timer1-Aufruf den unveränderten Z-Block.
Die Korrektur zwischen den Fenstern sowie die COMPA- und
RX-Fristen bleiben separat zu belegen.

## Reproduktion

Drei Belegungen, drei AVR-Ausgangszustände und vier OCR0A-Abstände
ergeben 3.276 Aufrufe in acht Pfadklassen. Die [Tests](wait_rxflowx_test.py)
verwerfen auch fehlende Ausschalttermine und falsche Z-Werte.
Eingaben sind die Ergebniszeilen mit LF und das Speicherbild nach
X6213 mit 8.704 Bytes und 32 Registern. Alternativ ersetzen die
sechs Simulationseingaben von TAILCUT das Speicherbild.

```sh
python3 -B -m unittest joint.wait_rxflowx_test
python3 -B joint/wait_rxflowx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$RUNX" "$RUNCUT" "$X6213" | sha256sum
```

SHA-256 von `WAIT_RXFLOWX` mit LF
`a4ee846bf80f89b9903d6a50d8194bc3d1c7d3dc72d61acec46aa194c0855545`.
Keine Hardwarefreigabe.
