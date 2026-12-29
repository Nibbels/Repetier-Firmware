# X44 · Wann die E-Uhr vor dem Empfang laufen darf

**Bei der Heizfreigabe `0xec26 × 0xe438` darf ein wartender
E-Dienst unter den folgenden Bedingungen bereits an der ersten
Öffnung gewinnen.** Beim tatsächlichen Z-Warten mit einer
[Schwelle ab 15](../solo_auto_zlimit.md) liegt die erste
UDR0-Lesung dann spätestens bei 1.278. Das sind zwei Takte vor
der strengen Grenze. Ohne E-Auftrag und ohne Restzeit sind es
auch ohne diese Z-Schwelle höchstens 1.274.

## Zeitfenster für ein einzelnes Paar

Die Tabelle gilt für Arduino #2995, TX bis 84, einen leeren Empfänger
bei Auswahl von TX, erstes Byteende während TX und mindestens
640 Takte zwischen Byteenden. Alle Zeiten zählen ab der TX-Auswahl.
Die [Wartefrist](wait_deadline.md), beide freien Abschlusstests
und die [freie Timer3-Probe](wait_grant.md) gelten weiter.
Für die beiden kurzen [COMPA-Wege](wait_eprice.md) müssen zusätzlich
deren vier Schutzprüfungen frei sein. I = 36 bleibt fest.
Für einen zweiten COMPA gilt der [autonome Abstand](../advance/spacing.md)
ohne Neufreigabe. Die Spalten einer Zeile gehören zusammen.

| Erster E-Dienst | Z-Bedingung | COMPA ab | Timer1, COMPB und Überlauf ab | Drittes Byte ab | Timer0-Phasen |
|---|---|---:|---:|---:|---:|
| Beliebig | Keine zusätzliche | 1.179 | 1.179 | 1.280 | 11.608 |
| Beliebig | Keine zusätzliche | 1.095 | 1.496 | 1.280 | 10.340 |
| Leer, Rest null | Keine zusätzliche | 1 | 1.410 | 1.280 | 10.684 |
| Warten, Rest 36 oder 40 | Schwelle ab 15 | 1 | 1.414 | 1.280 | 10.668 |
| Warten, Rest 36 oder 40 | Keine zusätzliche | 1 | 1.421 | 1.286 | 10.640 |
| Auch E-Schritt | Schwelle ab 15 | 1 | 1.489 | 1.354 | 10.368 |
| Auch E-Schritt | Keine zusätzliche | 1 | 1.496 | 1.361 | 10.340 |

In der letzten Zeile reicht bei lückenloser Übertragung ein erster
Byteabschluss ab Takt 81 innerhalb des TX. Die entsprechende
Grenze bei einer Z-Schwelle ab 15 ist 74. Bei unveränderter
Schrittbilanz kann der E-Dienst je nach Restzeit unterschiedlich
lange dauern. Eine unbekannte Restzeit erhält die volle Obergrenze.
Eine frühere Ankunft als in der Tabelle liefert keine Aussage zu
einem tatsächlichen Verlust.

Die Phasenzahl bezieht sich nur auf COMPB und Überlauf im
[warmen Raster](../solo_tx_grid.md) mit freiem Anfangszustand
und unverändertem Vergleich bis zur Auswahl. Die übrigen Bedingungen
gelten jeweils zusätzlich. Bei einem ersten Überlauf nach o
Takten folgt das erste COMPB-Flag bei `1 + ((o + 63) mod 4096)`.
Für eine gemeinsame Untergrenze L zwischen 65 und 1.532 liefert die
Auszählung `16.384 − 4 × (L − 1) − 64`.
Alle angegebenen Mengen enthalten die bisherigen 10.196 Phasen.
Die zusätzlichen Phasen gelten ausschließlich für dieses Paar.

## Rechnung

Der [Prüfer](wait_early.py) zählt die Befehle des alten Timer1
erneut mit der [Z-Frist](wait_settings.md). Bei eingeschaltetem
Ausgleich und Schwelle ab 15 erzwingt der Warteweg einen Restbetrag
ab 16. Die Bremsrechnung für kleine Rückstände entfällt. Es bleiben
605 Takte in positiver Richtung und 611 in negativer Richtung mit
aktiver Softwaregrenze. Bei abgeschaltetem Ausgleich bleiben für
diese beiden Wege auch mit kleinem Rest jeweils 591. Die weiteren
Ausgänge kosten bis zu 409, 522 und 592. Zusammen ergibt das
höchstens 611 Takte, ohne die Schwelle weiterhin 618.

Mit M = TX + alter Rest + 392 und höchstens zwei Takten pro POP
liegt die zweite Auswahl ohne COMPA bis M + 84. Bei M bis 1.094
ist der zweite RX bis 1.260 beendet. Gewinnt COMPA mit K Takten
zuerst, liegt die erste Lesung bis M + K + 2 + 33. Bei Warten und
Z-Schwelle ab 15 sind es 1.087 + 156 + 2 + 33 = 1.278.
Gewinnt COMPA vor dem ersten oder zweiten RX, liegt die letzte
nötige Auswahl bis M + K + 170. Bei der Wartezeile sind es 1.413.
Der dritte RX endet dabei bis 1.495 und damit vor dem frühesten
vierten Byte. Durch den Abstand zum nächsten Timer1, zu COMPB
und zum Überlauf ist kein weiterer höherer Dienst vor dieser Auswahl
möglich. Die Prüfung endet an der ersten Empfangslücke.

Die [Gegenrechnung](wait_early_test.py) arbeitet die Zeitpunkte
des ersten E-Dienstes für 100 Kombinationen von TX, Z und COMPA
einzeln ab. Sie prüft auch den jeweils ersten zu frühen Byteabschluss
und die Bindung der E-Kosten an den erreichten Zweig.
Aus `research/task0032-ports` mit [den Referenzeingaben](../solo_auto.md#wiederholen)
ausführen.

```sh
python3 -B joint/wait_early.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.wait_early_test
```

`conditional=True`, `firstGapOnly=True`, `runHistory=False`,
`releaseProof=False`.
