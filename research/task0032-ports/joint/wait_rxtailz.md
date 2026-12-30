# X44 · Zweiter und dritter negativer Z-Schritt

**N155 und N172 erreichen bereits die nächste Höhe im Raster.
Der nächste Korrekturtermin liegt jeweils hinter dem Paket.**
Der [Prüfer](wait_rxtailz.py) verbindet dafür die
[Interpolation und die 62/63-Zählerfolge](wait_rxslowz.md) auf
Arduino #2995 mit zwei äußeren Schleifenköpfen je Höhenwechsel.

| Grenze | Erste Position | Kopf davor | COMPB | Kopf danach |
|---|---:|---:|---:|---:|
| −1 auf −2 | X4419 | +14.487.664 bei X4421 | B30437 bei +14.537.434 | +14.567.979 bei X4441 |
| −2 auf −3 | X4800 | +15.993.239 bei X4802 | B30812 bei +16.073.434 | +16.138.408 bei X4838 |

An beiden linken Schleifenköpfen läuft keine Berechnung. Das
Korrekturbit ist gelöscht. Der Countdown bis zum neuen Termin
steht auf 13 bzw. 20. Beide Pakete einschließlich ihres Nachlaufs
enden vor dem neuen Termin. Der erste rechte Schleifenkopf liegt
jeweils nach beiden Z-Flanken und nach Timer1-RETI, aber vor
dem folgenden Paketeingang. Ist und Ziel sind dort bereits
gleich. Das Raster bleibt bis X4799 bei −2 und bis X5180 bei −3.

Die Aussage gilt für die gebundenen Speicher- und Registerstände
und die unveränderten G1- und Kompensationsbedingungen. Für die
früheren Pakete jedes Abschnitts prüft der Aufrufer die geordnete
positive Bewegung und die unveränderten Versätze. Die neuen
Höhen werden außerhalb dieser früheren Fenster erreicht. Die
Flanken werden in allen vier Referenzspuren verglichen.

Die Paketprüfer übergeben entweder die sechs Boot-Eingaben oder
ein Verzeichnis der vier privaten Abbilder mit den Zeitpunkten
als Namen. Die Rohdaten bleiben außerhalb von Git. Die Tests
laufen mit `python3 -B -m unittest joint.wait_rxtailz_test`.
