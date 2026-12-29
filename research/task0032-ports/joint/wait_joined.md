# X44 · Erste Aktivierung von N17 im Speicher des G1-Aufrufs

**Bei 135 verschachtelten TX-Auswahlen je Programm trifft der Sender
56 verschiedene Timer1-Adressen. Keine davon gehört zu den 14
Timer1-Adressen der bisherigen Paartabelle.** Das Ergebnis gilt für
das unten beschriebene Raster. Die [Zeitrechnung](wait_fresh.md)
behandelt zusätzlich konkurrierende Dienste unter eigenen Bedingungen.

Der [Prüfer](wait_joined.py) führt N17 vom Eintritt in die äußere
Befehlsschleife bis zum Ende der letzten untersuchten Heizsperre
aus. Die CPU liest das binäre G1, bestätigt es, plant den Zug,
veröffentlicht den Platz und führt die Temperaturregelung aus.
Genau einmal unterbricht Timer1 an einer vorgegebenen Stelle. Er
aktiviert denselben Platz im selben Speicher. Während der ganzen
Ausführung kann der reguläre Sendeinterrupt eintreten. Der Prüfer
vergleicht nach Abzug der Interrupts alle Vordergrundadressen,
Eigenzeiten und I-Bits mit einem [Kontrolllauf ohne Timer1](wait_dispatch.md).
Alle Folgen stimmen überein.

## Was zusätzlich zum Platz im Speicher bleibt

Die 65 Bytes des Platzes enthalten das Kennzeichen der ersten
Modellschicht. Die dazugehörigen Werte außerhalb der Queue beeinflussen
den Kontrollfluss. Beim vorbereiteten ersten Modellzug setzt die
Veröffentlichung die Ein-Millimeter-Grenze ab `0x22bd0` auf 1.280
Schritte und das ausgeführte Minimum ab `0x22c02` auf null.
`FirstModelLayer::activate` trägt ab `0x2c84c` die ausgeführte
Höhe 256 ein. `continuesAtMinimum` liefert wahr. Wer allein den
Platz in einen frisch initialisierten Speicher kopiert, lässt das
Minimum auf INT32_MIN und verfehlt diesen Weg.

Der Timer1 kostet bei ausgeglichener Z-Korrektur **2.889** eigene
Takte und bei ±16 offenen Schritten **3.289**. Der Startwert von
TCNT1 ist null ab Auswahl, TOP zuerst 3.000. Der Timer schreibt
bei +160 zunächst 61.000 und später 47.338. Der Z-Rest bleibt
erhalten. Der aktive Zeiger zeigt nun auf den eingereihten Platz,
alle 30 X-Schritte stehen noch aus. Der E-Saldo bleibt null und
COMPA aus. Register, Status und belegter Stack des Vordergrunds
sind nach der Rückkehr unverändert.

## Wann der Sender tatsächlich unterbricht

Die beiden Sensorstellen sind `0x1f412` und `0x1f414`. Für die erste
Heizfreigabe kommen `0xe432`, `0xe436` und `0xe438` hinzu. Bei zwei
Reglern werden die Sensorstellen nochmals auf dem zweiten Durchgang
geprüft. Drei Z-Reste ergeben zusammen 36 Ausführungen je Statusalter.
Hinzu kommen vier Referenzläufe ohne Timer1. Die erste UDR-Freigabe
liegt bei +320 ab Schleifeneintritt.

Bei festem Statusalter von 2.000 ms wird die [Statusmeldung](wait_preheat.md)
nach der Planung in 18 Einzelbytes veröffentlicht. Die Zahlen der
letzten vier Spalten gelten je Ausführung.

| Stelle | Läufe | Softwarebytes vor Timer1 | TX mit Byte | Leerer TX | Softwarebytes bei Rückkehr |
|---|---:|---:|---:|---:|---:|
| Erster Sensor, beide Heizkonfigurationen | 12 | 13 | 5 | 0 | 8 |
| Erste Freigabe, nur Hotend | 9 | 3 | 3 | 1 | 0 |
| Erste Freigabe, Hotend und Bett | 9 | 2 | 2 | 1 | 0 |
| Zweiter Sensor, Hotend und Bett | 6 | 1 | 1 | 1 | 0 |

Damit ergeben sich 111 Schreibdienste zu 74 Takten und 24 leere
Dienste zu 61 Takten. Die früheste Auswahl liegt bei +165 ab
Timer1-Eintritt an `0xe7a4`. Die Adressen `0xec1e` und `0xec22` treten
elfmal bzw. einmal auf. Bei festem Alter von 1.999 ms entfällt
die Statusmeldung. Alle 36 Kontrollen haben null TX in Timer1.

Das Raster setzt unter anderem wache Motoren, keinen früheren
aktiven Platz, vorbereitete Reglerwerte und den ausgewählten ersten
Timer1 voraus. Andere Timerdienste und RX laufen hier nicht mit.
Der Zeitpunkt dieses Vergleichs wird vorgegeben. Die Ausführung
belegt weder seine Erreichbarkeit ab Druckstart noch einen
UART-Verlust. Die allgemeine Paarzahl bleibt unverändert.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions, den
[gebundenen Eingaben](../solo_auto.md#wiederholen) und den vollständigen
JSON-Zeilen von [accept](accept.py) und [wait_dispatch](wait_dispatch.md).

```sh
python3 -B -m unittest joint.wait_joined_test joint.wait_dispatch_test joint.wait_preheat_test
python3 -B joint/wait_joined.py "$W/source" "$W/progress.json" "$W/dispatch.json" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die vier Programme stimmen an 9.105 abgerufenen Befehlsadressen
überein. SHA-256 der sortierten JSON-Zeile mit LF
`4ee5eb770da5647b8556845e312ac4fccb5cccee281a61ed843a9ad6d88dc1f4`.

`conditional=True`, `prepared=True`, `firstActivationOnly=True`,
`unconditionalPairReduction=0`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
