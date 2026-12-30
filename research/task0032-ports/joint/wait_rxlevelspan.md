# X44 · Vier RX-Pakete bis zum letzten vor B28543

**Die gemeinsame Rechnung reicht auf Arduino #2995 unter den
geprüften Voraussetzungen bis Ende N76.** Das sind 1.364
V2-Bytes ab N15 pro Referenzfahrt. Die drei Lesefristen zählen
vom ersten Byteende einer durchgehend wartenden Folge. Die
Beobachtung misst das jeweilige einzelne Byte. Alle Werte
sind CPU-Takte.

| RX | Erste Lesung | Zweite | Dritte | Größtes beobachtetes Alter | Erstes ausgeschlossenes X |
|---|---:|---:|---:|---:|---|
| N73 | 1172 | 1485 | 1569 | 511 | 1838 |
| N74 | 1238 | 1485 | 1569 | 318 | 1905 |
| N75 | 1250 | 1508 | 1647 | 579 | 1952 |
| N76 | 1238 | 1485 | 1569 | 480 | 1997 |

Der [Prüfer](wait_rxlevelspan.py) schließt an [N72](wait_rxfastspan.md)
an und übernimmt die Bedingungen für die [Vordergrundarbeit](wait_rxpostfg.md)
und die [vier Eintrittszustände](wait_rxlatecut.md). Der
[Timer0-Kalender](wait_rxpostgrid.md) enthält in jedem dieser
Fenster genau einen Überlauf. Für jeden Schritt werden beide
OCR0A-Ziele und beide Timer1-Endpfade zugelassen. Die
[E-Buchungen und die Rundung des Vorhalts](wait_rxlevelx.md)
erlauben die Trennung von Puls und Sperrdienst. Die Zeitwerte
unten sind relativ zu C = 120.474.342.

## Was die teuren Überschneidungen ausschließt

* **N73.** B28408 liegt bei +6.226.650. Sind B, Überlauf und
  Sperrdienst alle erst im neuen Timer1 ausgewählt, muss dieser
  spätestens bis zur Rückkehrfrist von B begonnen haben.
  Die dritte Öffnung kostet höchstens 172 eigene Takte und die
  beiden anderen Dienste zusammen 350. Die Abschaltung müsste
  daher spätestens bei +6.228.384 beginnen. Schon die erste
  Pulsöffnung ab X1830 und die 2.553 Takte zum zweiten Flag
  lassen die Abschaltung frühestens bei +6.228.927 zu.
  Die 543 Takte Widerspruch schließen genau diese Verteilung aus.
* **N74 und N76.** Bei den späteren Paaren wäre diese
  Reihenfolge allein kein Ausschluss. Der [Abstand ab dem
  Puls](wait_rxleveltail.md) begrenzt die erste Lesung im
  verbleibenden Fall auf 1.238 Takte. Für die Folgelesungen
  bleiben beide Timer1 ohne diese Einschränkung zulässig.
* **N75.** Bei X1944 fehlt nur noch die Abschaltung bei
  +6.511.706. Einschließlich 1.050 Takten bis zur Auswahl und
  145 bis RETI ist sie spätestens bei +6.512.901 beendet.
  Bis zu 1.886 weitere Takte reichen nur bis zum einzelnen
  B28478. Damit wird das ADC-Paar B28480/O7749 mit 575 Takten
  getrennt von der Abschaltung berechnet. Auch der Linienwechsel
  X1951 ist zugelassen.

Eingaben sind das Verzeichnis der vier Pausenläufe und die
fünf Ergebniszeilen gemäß `PINS`. SHA-256 von `WAIT_RXLEVELSPAN`
mit LF `881bc893e9c1751112829159dcba3e70205821ae0003444e2c95ac808f4b357b`.
Die [Gegenproben](wait_rxlevelspan_test.py) prüfen die Gleichheit
an zwei Zeitgrenzen und die Rechnung ohne Dreifachausschluss.
Keine Übertragung auf andere Zeitlagen oder Freigabe am Gerät.
