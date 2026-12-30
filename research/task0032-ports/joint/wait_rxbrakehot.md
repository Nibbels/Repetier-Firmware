# X44 · N50 bis N55 bei offener Temperaturverwaltung

**Die erste Lesung ist in jedem der sechs Pakete nach höchstens
1.248 Takten erreicht.** Die zweite und dritte brauchen ab dem
ersten Ende der Folge höchstens 1.505 und 1.644 Takte. Das ergibt
902 abgedeckte V2-Bytes ab N15 in den vier Sendefolgen von #2995.
C ist 120.474.342.

## Abschluss der vierten E-Ausgabe

Der [Prüfer](wait_rxbrakehot.py) verbindet den
[Abschnitt bis N49](wait_rxbrakespan.md) mit der
[Blockrechnung bis B27761](wait_rxbrakegap.md). Der
[Nachweis für TX](wait_rxbraketx.md) umfasst genau dasselbe
Zeitfenster. Er erlaubt höchstens 1.198 Dienste mit insgesamt
86.855 eigenen Takten. Damit ist die Mengenbedingung von 1.800
erfüllt. Von den zuvor angesetzten 151.200 Takten entfallen 64.345.
COMPA ist daher spätestens bei +3.489.169 gesperrt. Bis zum
ersten Ende von N50 sind es mindestens 133.660 Takte. Die letzte
mögliche E-Buchung innerhalb des Segments ist damit erledigt.

## Welche Dienste können noch vor UDR0 liegen?

Die [Bremsrechnung](wait_rxbraketimer.md) gilt bis einschließlich
+4.328.701. Alle sechs Pakete enden früher, das letzte bei
+4.236.159. Die [volle Temperaturverwaltung](wait_rxbrakefg.md)
ist zugelassen. Mit altem und frischem Timer1 liegen die Kosten
bei null bis vier verdrängten Öffnungen bei 777, 779, 781, 956
und 1.013 Takten. Die [Heizfristen](wait_rxcruiselease.md) bleiben
unter ihren normalen Schreiberbedingungen gültig.

Die sechs Pakete sind durch mehr als 1.919 Takte getrennt.
Das erste Ende einer Lesefolge liegt für die zweite Lesung
mindestens 640, für die dritte mindestens 1.280 Takte vor dem
letzten Paketende. Die zulässigen Auswahltermine liegen damit
höchstens 1.279 − 33 = 1.246, 1.919 − 33 − 640 = 1.246 bzw.
1.919 − 33 − 1.280 = 606 Takte nach dem letzten Ende.
Der späteste relevante Termin bei N50 ist somit +3.637.515.
Der [Überlauf O7573](wait_rxbrakegrid.md) kommt erst bei
+3.637.914, B27776 bei +3.637.978.

Der Prüfer nimmt für jedes Paket auch die 2.109 Takte vor dem
ersten Ende auf. Für eine einzelne Folge bleibt die maximale
Flagspanne 3.995 Takte. Die einzigen in den sechs Paketfenstern
möglichen Paare enthalten O7572, O7585, O7593, O7599, O7604
oder O7609 und kosten jeweils höchstens 350 Takte. Ein einzelner
Dienst kostet höchstens 339. Das ergibt für die erste Lesung
84 + 781 + 350 + 33 = 1.248. Für N56 reicht dieser Ansatz
wegen B27936 nicht aus.

Vier Spuren und acht markierte Zeilen in der Reihenfolge von
`PINS` ergeben für `WAIT_RXBRAKEHOT` samt LF SHA-256
`7a004363e5a3926559aaf517c41bf34f56ba4d29bfc03551717ef6e0993d85ba`.
Die [Gegenproben](wait_rxbrakehot_test.py) verschieben die
Paketgrenze bis zum ADC-Termin und prüfen N56 gesondert.
