# X44 · Timer1 von X1677 bis X1798

**In N25 bis N28 reichen 4.094 eigene Takte beim Linienwechsel
und 1.947 im Inneren.** Für N71 und N72 sind die inneren
Grundschritte mit 1.929, die einzelnen Vorhalterhöhungen mit
1.879 und die Schritte ohne Buchung mit 1.791 Takten abgedeckt.
Der [Prüfer](wait_rxfastx.py) verwendet das [stabile Raster](wait_rxrasterz.md)
auf Arduino #2995 und übernimmt die Bedingungen der
[Vorgängerrechnung](wait_rxpostjoin.md). Die Ergebnisse sind
bedingt. Die RX-Frist ist gesondert nachzuweisen.

| Wechsel | Neue Linie | Tatsächliche Rate | Grundschritte E | Erhöhung des Vorhalts |
|---|---|---:|---|---|
| X1677 | N25 | 5.048 | 1678, 1685, 1693, 1700 | 1680, 1691, 1701 |
| X1707 | N26 | 6.260 | 1708, 1718, 1728 | 1720, 1733 |
| X1738 | N27 | 7.305 | 1739, 1749, 1759 | 1739, 1754 |
| X1768 | N28 | 8.190 | 1769, 1776, 1784, 1792 | 1779 |

## Durchgehende Beschleunigung

Die Energie wächst ab X1677 pro Schritt um 457.140 bis auf 8.875².
Die Reservierung entspricht in jeder der vier Linien der Höchstenergie.
In N25 bis N27 reicht der verbleibende Weg dafür noch nicht.
Bei N28 beträgt die Hälfte des Spielraums höchstens ein
Zweiunddreißigstel der Höchstenergie. Der Weg über `0x316d8` setzt
den Bremshorizont auf null. Ab X1795 darf Timer1 das berechnete
Intervall von 1.803 Takten wiederverwenden. Der ganzzahlige Vorhalt
steigt von elf auf 19. Damit kann der Rundungszweig für sinkende
Werte hier entfallen.

Beide Wege für TOP bleiben im Graphen. Unter 3.000 gilt die
Sicherungsanhebung ab der Endprobe um 160, darüber und bei
Gleichstand um 128. Ab der Probe genügen höchstens 115 eigene Takte.
Die 1.464 verknüpften Proben decken beide Zweige jeweils mit und ohne
Anhebung ab. Dabei werden Taktkosten, Kanten, Buchungen und der
gesamte Bewegungszustand fortgeschrieben. Ein künstlich
zurückgehaltener Puls oder Sperrdienst prüft auch die Buchung
bei noch gesetztem OCIE0A.

## Zwei Buchungen, eine Freigabe

Bei X1739 startet der Grundschritt die Ausgabe. Die Vorhalterhöhung
folgt im selben Timer1-Dienst. Damit ein zweiter Start möglich wäre,
müssten der Puls und sein Sperrdienst vor der OCIE0A-Lesung bei
`0x2eea4` eintreten. Ab der ersten möglichen Pulsauswahl bleiben
bis zu dieser Lesung höchstens 364 eigene Takte.

Die [Antwortgrenzen](wait_rxpostjoin.md) bleiben mit den neuen
Graphen gleich. Bei offener Temperaturverwaltung beträgt der Abstand
bis zu einem möglichen zweiten COMPB mindestens 4.096 − 1.740 = 2.356.
Ein weiterer Überlauf oder die nächste COMPA-Auswahl benötigt länger.
In dieser Zeit liefern die [Dienstzahlen](wait_activequota.md)
höchstens sieben RX- und sieben TX-Dienste. Damit genügen
364 + 231 + 498 + 85 + 7 × (82 + 84) = **2.340 Takte**.
Der Test erfolgt vor dem Sperrdienst. Bei späterer erster Pulsauswahl
wird die verbleibende Eigenzeit nur kürzer.

## Nächste getrennte Buchung

Für die Paare X1678/1680, X1691/1693, X1700/1701, X1718/1720 und
X1776/1779 bleiben zwei Fälle offen. Ist die Freigabe beim zweiten
Zugang noch gesetzt, begrenzen drei vollständige Intervalle und
der abschließende Sperrdienst die Folge ab der ersten Probe auf
11.818 Takte. Das gilt auch für X1739. Bis zur nächsten Gruppe
oder zum Wechsel liegen mindestens 17.108 Takte. Bei einem Neustart
oder einer Einzelbuchung genügen ab der letzten Probe 5.452 Takte
gegenüber mindestens 9.740. In beiden Fällen bleiben weitere 2.470
Takte frei. X1799 ist relativ zu C = 120.474.342 frühestens bei
+6.072.354 möglich. Die Aussagen enden am Abschnittsende oder mit
dem Kalender bei +6.779.609. Keine Hardwarefreigabe.

## Wiederholung

Mit aktiven Assertions und den Ergebniszeilen samt LF. Die
[Tests](wait_rxfastx_test.py) prüfen auch den Gleichstand bei
X1739 und eine fehlende Paarung. Die letzten beiden Eingaben
sind das Speicher- und Registerpaar von [JOINCUT](wait_rxjoincut.md)
oder dessen sechs Simulationseingaben.

```sh
python3 -B -m unittest joint.wait_rxfastx_test
python3 -B joint/wait_rxfastx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$POSTX" "$POSTJOIN" "$POSTFG" "$MEM" "$REG" | sha256sum
```

SHA-256 von `WAIT_RXFASTX` mit LF
`6e06e3166ba7d8aad14f14f5319cee5f68922ed633a85b5046a727dd6543e099`.
