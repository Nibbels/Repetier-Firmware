# X44 · Langsame Schritte vor zwei Haltepunkten bei 275 ms

Für sieben Fenster preist die [Rechnung](wait_rxforkdown.py)
15 mögliche Timer1-Schritte und 441 Kombinationen von Start und
Rang. Zu den [veränderlichen Raten](wait_rxforkmodes.md) gehören
hier nur die Schritte vor den beiden Haltepunkten. Die übrigen
Fenster haben eigene Nachweise.

| Paket | X-Schritte | Abstand des nächsten ausgeschlossenen Flags | Erste und zwei weitere Lesungen | Höchstes beobachtetes Einzelalter |
|---|---|---:|---|---:|
| N244 | 8132–8135 | 3.344 | 1.025 / 1.283 / 1.422 | 274 |
| N245 | 8145–8147 | 1.037 | 1.025 / 1.283 / 1.422 | 199 |
| N246 | 8156–8157 | 4.206 | 1.025 / 1.283 / 1.422 | 309 |
| N247 | 8163–8164 | 11.294 | 1.025 / 1.283 / 1.422 | 179 |
| N253 | 8185–8186 | 1.701 | 1.013 / 1.096 / 1.354 | 465 |
| N254 | 8193 | 2.371 | 1.131 / 1.283 / 1.422 | 314 |
| N255 | 8197 | 9.128 | 1.025 / 1.283 / 1.422 | 251 |

Alle Zeiten in Takten ab dem jeweiligen Bezugspunkt auf Arduino
#2995. Der Abstand zählt vom letzten Byteende plus 1.919 Takten.
Die Zustandsprüfung nutzt die gepinnten Eingangsbilder, die
[Z-Zuordnung](wait_rxforkz.md) und die [RX-Preise](wait_rxforkflat.md).

## Maschinenpfade

Alle Folgeenergien liegen unter 2²⁴. Die Summe der beiden Raten
liegt zwischen 1.632 und 8.055, mit Perioden von 3.973 bis 19.608.
Damit gelten die Wurzelberechnung über `0xddca`, die Division über
`0x2ca5c` und der lange TOP-Zweig. Der Graph enthält beide
Vergleiche bei 2.048 und 4.096. Bei X8197 ist die Summe nur
956 + 676 = 1.632. Der Zweig mit den zwei Rückkanten bei
`0x2cb2a` bleibt enthalten. Die Schleifengrenzen werden beim
[Entfalten des Graphen](wait_rxfirstx.py) geprüft. 180 Proben
bestätigen die Schritt- und Endzustände am verknüpften Programm.

N244 hat noch den maximalen Bremshorizont und die veröffentlichte
Reserve für 30 Schritte. Ab N245 und im zweiten Abschnitt gilt
die Reserve null. Das gesetzte Rampenbit bleibt erhalten.

## Noch ausstehende Abschaltung

Bei N254 ist das OFF-Flag bereits acht Takte nach dem ersten Byteende
möglich. Es liegen aber 7.049 Takte bis zum nächsten Timer1-Flag.
Auch mit 1.251 Takten bis zur Auswahl und 145 für die Abschaltung
bleiben 5.653 Takte. Erst X8193 senkt den Vorhalt von fünf auf vier.
Ohne Grundschritt bleibt der Saldo −1 bei Richtung +1
[aufgeschoben](wait_rxdebt.md). Es beginnt kein neuer COMPA-Dienst.
Der Nachweis gilt bis zum Ende dieses Fensters bei unveränderter
Richtung, Queue und Höhenkorrektur. Keine Hardwarefreigabe.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkdown_test
python3 -B -m joint.wait_rxforkdown source 2995.zip Csrc snapfg30c observe4 fg30-forkfgspan.out z30.out fg30-modes.out
```

SHA-256 von `WAIT_RXFORKDOWN` einschließlich LF
`41502bf43f92a198a74631a0406ae26b1701df075411df3b8e62288636c9d981`.
