# X44 · Timer1- und COMPA-Rückkehr in den vier Anfangsfolgen

Der [Abgleich](wait_rxforkfgreturns.py) beginnt am jeweiligen
[RX-Schnitt vor N238](wait_rxforkfg.md) und endet 1.919 Takte
nach dem letzten Byteende der Folge. Für jede Rückkehr von
Timer1 und COMPA wird geprüft, ob der [Sampler](wait_rxforkfgboot.md)
innerhalb von fünf Takten eine freigegebene Befehlsgrenze erfasst
hat. Zeiten gelten ab C = 120.474.342 auf Arduino #2995.

| Pause in ms | Timer1 | COMPA | Davon in Timer1 | Erfasste Grenzen | Davon mit einem ungelesenen Byte |
|---:|---:|---:|---:|---:|---:|
| 0 | 4 | 0 | 0 | 4 | 1 |
| 200 | 24 | 6 | 4 | 29 | 9 |
| 275 | 22 | 7 | 5 | 29 | 7 |
| 500 | 21 | 0 | 0 | 21 | 10 |

Für alle 71 Timer1- und zwölf der 13 COMPA-Rückkehrzeiten sind
der Speicherzustand und das unterbrochene Programm zugeordnet.
Die gemeldeten Ankünfte und Lesungen wurden bis unmittelbar vor
jeder beobachteten Grenze mit der [zweiten Aufzeichnung](wait_actual.py)
abgeglichen. Bei 27 der 83 Grenzen ist ein Byte noch ungelesen.
Bei `owner` ungleich null kehrt COMPA in Timer1 zurück. Der
vorläufige Timer1-Vergleichswert innerhalb dieses Dienstes ist
keine Festlegung des nächsten Timer1-Termins nach dem RETI.

Bei **200 ms und +26.401.681** fehlt eine Abbildung innerhalb
von fünf Takten nach COMPA. In der Aufzeichnung wird anschließend
bei +26.401.689 der RX-Dienst für das Byteende +26.401.397 gewählt.
Der Timer1-Schnitt +26.402.456 bestätigt die COMPA-Zeiten
nachträglich. In der Tabelle bleibt `at` für diese COMPA-Rückkehr
leer. Weder der Abstand von acht Takten noch die anderen
Beobachtungswerte sind damit als allgemeine Obergrenze bewiesen.

Bei **275 ms und X8100** liegt die COMPA-Rückkehr in Timer1
bei +27.596.592, die darin beobachtete Grenze bei +27.596.593.
Auf das Ende von Timer1 bei +27.597.942 folgt der Schnitt
+27.597.943. Nach dem nächsten COMPA liegt die erfasste
Vordergrundgrenze bei +27.599.107. Die Unterscheidung ist für
die gemeinsame Zeitrechnung wesentlich. Die Abnahme bleibt offen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkfgreturns_test
python3 -B -m joint.wait_rxforkfgreturns "$NEW" "$W/observe4" "$FORKFG"
```

SHA-256 von `WAIT_RXFORKFGRETURNS` einschließlich LF
`a63b153963cb36ad0d9bb2c1880dd1f27d7fcb70565cf236403cb6030c3e342b`.
