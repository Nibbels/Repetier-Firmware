# X44 · Gemeinsame Lesefrist für N84 bis N90

**Im vorgegebenen Ablauf auf Arduino #2995 reichen für die
erste Lesung höchstens 1.253 von 1.279 Takten.** Die
[Folgerechnung](wait_rxhighspan.py) beginnt nach dem
[E-Ausgleich](wait_rxdebtspan.md). Sie verknüpft die
[aktiven Einträge](wait_rxhighcut.md) mit dem [neuen Raster](wait_rxhighx.md),
dem [Vordergrund](wait_rxlatefg.md) und den [Timer0-Terminen](wait_rxlategrid.md).
Die vier Referenzfahrten haben hier noch dieselbe Vorgeschichte.
Zeitangaben gelten ab C = 120.474.342.

| Paket | Erste Lesung | Zweite | Dritte | Größtes gemessenes Bytealter | Erster ausgeschlossener X-Schritt | Abstand zur Frist |
|---|---:|---:|---:|---:|---:|---:|
| N84 | 1238 | 1485 | 1569 | 407 | 2392 | 1499 |
| N85 | 1251 | 1509 | 1648 | 499 | 2425 | 1013 |
| N86 | 1159 | 1417 | 1422 | 253 | 2462 | 1155 |
| N87 | 1047 | 1283 | 1422 | 344 | 2494 | 825 |
| N88 | 1025 | 1283 | 1422 | 286 | 2530 | 1855 |
| N89 | 1253 | 1511 | 1650 | 533 | 2564 | 1386 |
| N90 | 1238 | 1485 | 1569 | 354 | 2598 | 1088 |

Die drei Grenzen zählen ab dem ersten Byteende einer
zusammenhängenden Wartefolge. Für beide Folgezugriffe gelten
1.919 Takte. Der letzte Abstand ist die Differenz zwischen
dem frühesten folgenden Timer1-Flag und der Frist 1.919 Takte
nach dem letzten Byteende. Alle 154 neuen Byteenden sind je Fahrt
mit Wert und Lesezeit abgeglichen. In diesem Abschnitt bleibt
kein Byte bis zum nächsten Byteende ungelesen.

## Welche Dienste können zusammentreffen

* Der Vergleich der aktiven Linie und ihrer beiden Nachfolger
  ist für jedes Paket erforderlich. Die älteren Austrittsenergien
  von N48 bis N51 wären zu klein. Die Flagfolge ab dem Schnitt
  verwendet die minimale Ankerzeit plus 2.086 Takte abzüglich vier
  Takten. Der gesicherte TOP-Wert kann den Abstand verlängern.
* N88 hat keinen E-Grundschritt. In allen übrigen Fenstern gibt
  es höchstens einen. Für den Puls selbst gilt die [Lage innerhalb
  von Timer1](wait_rxpostpulse.md). Für die Abschaltung gilt ein
  Mindestabstand von 2.470 Takten ab der frühesten Timerprobe.
  Der Prüfer testet bei jedem Byteende alle noch möglichen
  [Vektoren bis zur jeweiligen Auswahlfrist](wait_rxnextjoint.md).
* In N85 und N89 kosten B28800 mit O7829 bzw. B28896 mit O7853
  bis zu 576 bzw. 578 Takte. Beide ADC-Paare sind vor der ersten
  möglichen gemeinsamen Verdrängung mit der Abschaltung erledigt.
  Ohne COMPA genügen 84 + 558 + 578 + 33 = 1.253 Takte.
* In N84 bei den Bytes 13 bis 16 und N90 bei den Bytes 15 bis 18
  kommt für die erste Lesung die [Dreifachverdrängung](wait_rxleveltail.md)
  in Betracht. Beide Male kostet das Paar 270 + 80 Takte und der
  vorherige B-Dienst 339. X2591 liegt zwingend vor der Buchung
  X2592. Für den Rückweg nach dem Puls gibt es deshalb keinen
  weiteren Linienwechsel. Für alle übrigen Aufteilungen bleibt
  der Wechsel im Graphen. Damit genügen in beiden Fenstern
  84 + 626 + 145 + 350 + 33 = 1.238 Takte.

Nach N90 sind 1.672 V2-Bytes je Referenzfahrt abgedeckt.
Bei +8.381.146 folgt B28934 vor dem ersten Byteende von N91.
Andere Paketlagen, eine beliebige Vorgeschichte und der Betrieb
am Gerät bleiben offen.

## Wiederholung

Mit aktiven Assertions, den vier Pausenläufen und den jeweiligen
Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxhighspan_test
python3 -B joint/wait_rxhighspan.py "$TRACES" "$DEBTSPAN" "$HIGHCUT" \
  "$HIGHX" "$LATEFG" "$LATEGRID" "$BRAKETX" | sha256sum
```

SHA-256 von `WAIT_RXHIGHSPAN` mit LF
`822f64b5bff76f5232018dbfefa07b617d491a04931ceae39b8793efa390b049`.
