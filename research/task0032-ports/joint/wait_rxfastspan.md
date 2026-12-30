# X44 · Vier Spuren ab N71 bis vor N73

**In jeder Referenzfahrt sind ab N15 jetzt 1.276 V2-Bytes
abgedeckt.** Auf Arduino #2995 kommen gegenüber [N70](wait_rxpostspan.md)
44 Bytes hinzu. Die kleinste Reserve der ersten Lesung in diesen
beiden Paketen beträgt 34 Takte. C entspricht 120.474.342 CPU-Takten.

| Paket | Erstes Byteende ab C | Letztes Byteende ab C | Erste Lesung höchstens | Größtes beobachtetes Alter |
|---|---:|---:|---:|---:|
| N71 | +5.883.644 | +5.897.084 | 1.159 | 158 |
| N72 | +6.013.700 | +6.027.140 | 1.245 | 273 |

Der [Prüfer](wait_rxfastspan.py) ordnet beide
[Bewegungs- und Timerzustände](wait_rxlatecut.md) den jeweiligen
[Lesefristen](wait_rxfastpulse.md) zu. Nach der letzten früheren
Ankunft bleiben jeweils mehr als 1.919 Takte bis zum Schnitt.
Der Puffer ist leer, der alte Dienst endet vor dem nächsten
Byteende. Die 22 Ankünfte je Paket haben 640 Takte Abstand.

Die [Spurprüfung](wait_rxn16review.py) vergleicht jedes Byte
mit UDR0, der zugehörigen Vektorauswahl und der Rückkehr. Keine
der Lesungen erreichte das nächste Byteende. Die Grenzen für
zusammenhängend wartende Folgen bleiben dennoch erforderlich.
Das nächste Byteende gehört zu N73 bei +6.226.451. Dieser
Abgleich setzt die beiden Eintrittszustände und das geprüfte
Profil voraus. Keine Hardwarefreigabe.

Dem Prüfer das Verzeichnis mit den vier pause-Spuren und die
markierten Ergebniszeilen POSTSPAN, FASTPULSE, LATECUT samt LF
übergeben. Die [Tests](wait_rxfastspan_test.py) prüfen Gleichstand,
Pufferreste und alle drei Fristen. SHA-256 der Zeile WAIT_RXFASTSPAN
mit LF `4f2cf7e5fd47ce6a7f67a0ea4d42468ded8e1db5a05b0e0c7fa1a68a43d267b7`.
