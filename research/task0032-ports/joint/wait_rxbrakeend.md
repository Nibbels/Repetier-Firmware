# X44 · Letzte Pakete vor dem Übergang von N15 zu N16

**N56 und N57 halten die Lesefrist unter den gebundenen
Bedingungen ein.** Damit sind in den vier Sendefolgen auf
Arduino #2995 je 946 Bytes von N15 bis N57 erfasst.
C ist 120.474.342. Der [Prüfer](wait_rxbrakeend.py) verwendet
den [Vorlauf](wait_rxbrakehot.md) sowie eine bereits während
dieses Vorlaufs erreichte [Rückkehr nach X1263](wait_rxbrakecut.md)
bei +3.798.920.

## Abstand zum Segmentende

Bei der Rückkehr sind 139 Schritte offen. Die Austrittsrate ist
987. Selbst mit einem um 1.220 Takte vorgezogenen ersten Flag
ergibt die [Bremsrechnung](wait_rxbraketimer.md) über X1264
bis X1401 für X1402 frühestens **+4.367.800**. Das letzte Ende
von N57 liegt bei +4.364.786. Nach Abzug von 1.919 Takten für
die Leseabfolge bleiben 1.095 Takte Abstand zum frühesten
Segmentwechsel. Der nächste Feature-Tick B27957 liegt noch später.
COMPA bleibt für beide Pakete gesperrt.

## Lesefristen

Nach der abgeschlossenen Temperaturverwaltung ist für den
belegten Ring mit E0 bei 190 und 210 °C, neutraler Skala und
ausgeglichenem Z wieder die enge Vordergrundkurve anwendbar.
Die vierte E-Buchung und die Wärmefreigaben sind wie im Vorlauf
abgedeckt. Die Bremswege erlauben höchstens 555, 557, 558, 734
und 791 eigene Takte bei null bis vier verdrängten Öffnungen.

| Paket | Erstes und letztes Ende ab C | Teuerstes Paar | Erste Lesung | Zweite | Dritte |
|---|---|---:|---:|---:|---:|
| N56 | 4.289.587 bis 4.303.027 | B27936 und O7613 mit 578 | 1.253 | 1.511 | 1.650 |
| N57 | 4.351.346 bis 4.364.786 | B27952 und O7617 mit 350 | 1.025 | 1.283 | 1.422 |

Die Zeiten zählen ab dem ersten Ende einer zusammenhängenden
Folge. Der [Timer0-Kalender](wait_rxbrakegrid.md) enthält
B27936 bei +4.293.338. Das ist die ADC-Veröffentlichung, die
den breiteren Ansatz für N56 verhindert. Das erste Ende von N58
bei +4.409.339 erfordert zusätzlich den
[Segmentwechsel](wait_rxjoin.md) und die neue E-Ausgabe.

Die vier Spuren und fünf Ergebniszeilen in der Reihenfolge von
`PINS` ergeben für `WAIT_RXBRAKEEND` samt LF SHA-256
`04d56272b316a3cda37a4e3b4a42031a15af738a1c8954e7dc3aee15b22797bd`.
Die [Regressionen](wait_rxbrakeend_test.py) prüfen auch ein
um einen Takt zu kurzes Zeitfenster und die breite Kurve.
