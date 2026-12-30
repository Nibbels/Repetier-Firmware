# X44 · Gemeinsame RX-Frist für N62 bis N65

**Im gebundenen Profil reichen 1.258 von 1.279 Takten bis zur
ersten Lesung.** Nach [N61](wait_rxn16review.md) kommen 88 Bytes
hinzu. Das ergibt je Referenzfahrt 1.122 V2-Bytes ab N15. Die
vier Sendezeitfolgen auf Arduino #2995 stimmen hier noch überein.
C bezeichnet 120.474.342 CPU-Takte.

## Wie die Pakete zu den Bewegungen gehören

Der [Prüfer](wait_rxrasterspan.py) bindet [drei beobachtete Zustände](wait_rxrastercut.md)
nach dem ersten E-Grundpuls an die [innere Bewegung](wait_rxrasterx.md).
Die Zeit für den nächsten Timer1 steht jeweils fest. Danach dürfen
die Auswahlen variieren. Die rechte Spalte zieht vom frühesten
nächsten Segmentwechsel das letzte Byteende und weitere 1.919 Takte ab.

| Bewegung | RX-Pakete | Erster betrachteter X-Vergleich | Nächster Wechsel frühestens | Abstand |
|---|---|---:|---:|---:|
| N17 | N62 | X1435 bei +4.636.666 | X1463 bei +4.785.115 | 63.450 |
| N18 | N63 und N64 | X1465 bei +4.801.232 | X1494 bei +4.950.400 | 6.947 |
| N19 | N65 | X1496 bei +4.966.085 | X1524 bei +5.099.714 | 51.047 |

An allen drei Punkten ist die erste E-Ausgabe beendet und der
RX-Puffer leer. Die Queue enthält 39 Einträge. Der [Rasterabgleich](wait_rxrasterz.md)
bindet die Deskriptoren, den unveränderten Vorschub und die
ausgeglichene Z-Korrektur. Die konkreten Eintrittsraten sind
3.037, 3.402 und 3.503. Der gespeicherte Startwert allein liefert
diese Folge nicht. Die geprüften Zustände bleiben Bedingungen des
Ergebnisses. Die Berechnung erzwingt sie für andere Vorläufe nicht.

## Innere X-Schritte und E-Abstände

Die Rückkehr in den Vordergrund nach X1402 und die unveränderten
Druck- und Temperaturbedingungen erlauben die enge Kurve bis vor
B28152. Es gelten weiterhin eine belegte Queue, dieselbe
Befehlsfolge, keine Eingriffe und die Bedingungen für die Heiz-
und Timerfristen. Die Berechnung verwendet die vier innerhalb
dieser Abschnitte erreichbaren Wege. Mit altem und frischem Timer1
gelten 1.118 Takte bis zur COMPA-Auswahl, 1.436 bis COMPB-RETI
und 1.521 bis Überlauf-RETI. Bis zur Timer1-Auswahl genügen
563 + 170 + 6 = 739 und ab Auswahl bis RETI höchstens 9.296.
Der [Intervalltest](wait_rxcruisetimer.md) kontrolliert den
vorläufigen TOP und die endgültige Zählerprobe für alle Schritte.

Ein alleiniger E-Puls und der Sperrdienst benötigen ab TCNT0-Probe
höchstens 5.167 Takte. Für die Abstandsrechnung entfällt der
gesamte Rest des buchenden Schritts. Die Mindestintervalle ab dem
nächsten Flag bis zur Folgebuchung oder zum Segmentende lassen
nach dem Sperrdienst folgende Reserven.

| Bewegung | Mögliche weitere Buchungen im Segment | Kleinste Reserve |
|---|---|---:|
| N17 | X1441, X1449, X1456 | 26.465 |
| N18 | X1474, X1484 | 41.057 |
| N19 | X1505, X1515 | 32.849 |

Das sind relative Rechnungen über die jeweiligen Zwischenintervalle.
Schon von der letzten E-Rückkehr am Eintrittspunkt bis zur ersten
weiteren Buchung bleiben mindestens 34.320 Takte. Damit gilt der
Mindestabstand von 2.470 zwischen COMPA-Auswahlen auch über alle
Neustarts. Ab einem alten Timer1-Anker bis zum nächsten Timer1
kann höchstens eine dieser E-Folgen Arbeit verursachen.

## Erste und weitere Lesungen

Der [gemeinsame Kalender](wait_rxrastergrid.md) enthält in den
vier Fenstern jeweils nur ein mögliches Paar aus COMPB und
Überlauf. B28040, B28076, B28092 und B28120 gehören alle zu den
39 Paaren der [Rückrechnung](wait_rxrastertail.md). Die kürzeste
Ankerperiode beträgt 4.184 Takte. Für die Kombination mit drei
Verdrängungen im neuen Timer1 müsste dessen Auswahl spätestens
nach 4.051 Takten erfolgen. Bis zum frühesten Flag liegen selbst
nach vier Takten Abschlag 129 Takte mehr. Die übrigen Verteilungen
lassen für die erste Lesung 84 + 560 + 231 + 350 + 33 = 1.258 zu.
Für die beiden Folgelesungen genügen auch mit uneingeschränkter
Verteilung 1.571 und 1.655 Takte ab dem ersten Byteende.

Die größten in den vier Fahrten gemessenen Einzelalter betragen
344, 229, 295 und 378 Takte für N62 bis N65. N66 beginnt mit einem
Byteende bei +5.178.333 und damit **259 Takte nach B28152**.
Der vorherige Überlauf O7667 liegt bei +5.178.010. Für den
Anschluss sind beide Dienste, die Temperaturverwaltung und der
folgende Bewegungseintrag zu berücksichtigen. Keine Übertragung
auf andere Builds, abweichende Serverzeiten oder den Drucker.

## Wiederholung

Sechs markierte Ergebniszeilen mit LF in der Reihenfolge
`N16REVIEW`, `RASTERTAIL`, `RASTERGRID`, `RASTERX`, `RASTERZ`,
`RASTERCUT` als einzelne Dateien übergeben. Aktive Assertions
sind erforderlich. Die [Tests](wait_rxrasterspan_test.py) prüfen
unter anderem die abweichende Eintrittsrate, einen zusätzlichen
Rückstand und Gleichheit an der Frist. SHA-256 der Ergebniszeile
`WAIT_RXRASTERSPAN` mit LF
`7288d5c78cf89fb2ad033b9eb7220e2daf9e29bf8d03214a78c85a8ccdd64266`.
