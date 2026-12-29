# X44 · Bewegungsfehler und Druckgrenze beim Z-Warten

**Bei TX bis 84, einem Timer1-Rest bis 618, einer Heizbettanforderung
null und gültiger Hotend-Frist bestehen beide Paare an `0xec26`.**
Bei vollständiger Abschaltung erfolgt das erste Lesen von UDR beim
Bewegungsfehler `0x246d0` bis Takt 1.271, bei der Druckgrenze
`0x33072` bis 1.279. Die erste
unzulässige Zeit ist 1.280. Die Bedingung lässt die E-Richtung frei.

Die Rechnung gilt für Arduino #2995, echtes Z-Warten über `0xecda` und
die [Betriebsbedingungen](progress.md) im breiten Modell bis zur ersten
Empfangslücke. Die 10.196 gemeinsamen Phasen bleiben erhalten. Die
Aussage gilt für den [regulären Timer1-Eintritt](../solo_tx_fg_terminal.md).
Ein tatsächlicher Folgeaufruf auf einem anderen Fehlerweg braucht eine
eigene Prüfung. Das sind bedingte Ergebnisse für zwei der fünf
[Fehlerpaare am Z-Warten](wait_fault.md).

## Welche Vordergrundzeiten reichen?

F1 reicht von der CLI bis einschließlich des Befehls nach dem
Wiederherstellen von SREG. Die Tabelle zeigt für jede Kombination den
höchsten zulässigen Wert `1.246 − TX − alter Timer1-Rest`. Eine
Bedingung aus der nächsten Tabelle reicht für beide Paare, wenn beide
F1-Werte in die gewählte Spalte passen.

| Rückweg im alten Timer1 | Rest | F1 bei TX bis 84 | F1 bei TX bis 74 |
|---|---:|---:|---:|
| Unverändert | 625 | 537 | 547 |
| Z-Frist | 618 | 544 | 554 |
| Z-Frist und Z15 | 611 | 551 | 561 |
| Z-Frist, Z15 und positiver Rückstand | 610 | 552 | 562 |
| Z-Frist und Ausgleich aus | 596 | 566 | 576 |
| Z-Frist, Ausgleich aus und negativer Rückstand | 592 | 570 | 580 |

Für die [Z-Frist](wait_deadline.md) genügen bei einer angestrebten
Timer1-Frist von 1.179 Takten ein Zähler C = TCNT1 bei TX bis 1.817
und die gespeicherte Z-Zeitbasis B mit B + C ≤ 4.819. Nach einer
wirklichen Korrekturflanke im selben Aufruf gilt B ≤ 0. Beide
abschließenden Flagtests müssen frei sein. Die Bedingungen zu
durchgehendem CTC-Betrieb und sichtbaren Treffern bleiben erhalten.
Damit entfällt `0x31090`. Die zusätzliche [Bedingung Z15](../solo_auto_uart.md)
verlangt bei eingeschaltetem Ausgleich am Vergleich `0xecc0` eine
Schwelle ab 15 Schritten. Der Prüfer schränkt beide Zweige im selben
Graphen ein. Bei ausgeschaltetem Ausgleich über `0xec8a → 0xecc4`
ergeben sich 596 und 591 Takte für positive Richtung und negative
Richtung mit Softwaregrenze. Der elektrische Endschalter bleibt
mit 592 berücksichtigt. Bei eingeschaltetem Ausgleich und Z15 ergeben
sich 610 und 611 Takte.

| Bedingung am vollständigen Stopp | Beide Heizwiderrufe | F1 Bewegung | F1 Druckgrenze |
|---|---:|---:|---:|
| Beliebige Anforderung und Frist | 296 | 589 | 597 |
| Gültige Fristen | 269 | 562 | 570 |
| Hotend null | 284 | 577 | 585 |
| Hotend null und gültige Fristen | 257 | 550 | 558 |
| Bett null | 255 | 548 | 556 |
| Bett null und gültige Fristen | 243 | 536 | 544 |
| Beide null | 231 | 524 | 532 |
| Heizfristfehler bereits gespeichert | 207 | 500 | 508 |
| Gültige Fristen und E-Richtung null | 269 | 527 | 554 |
| Zusätzlich ruhende Messung | 269 | 523 | 552 |
| Bett null und ruhende Messung | 255 | 544 | 554 |
| Bett null und E-Richtung null | 255 | 513 | 540 |
| Hotend null, gültige Fristen und E-Richtung null | 257 | 515 | 542 |

Null bezieht sich auf die angeforderte Leistung bei den erreichten
Lesungen von `0x07ec` und `0x07ed`. Beide Kanäle können in den Zeilen
ohne solche Einschränkung aktiv sein. Die gespeicherte Fehlermeldung
verlangt `0x0809 ≠ 0` bei den Tests. Für E-Richtung null muss
`0x0a42` bei jedem erreichten Test in `resetClock` null sein. Ein
stillstehender Motor genügt dafür allein nicht. Der Aufruf kostet
dann höchstens 36 statt 55 bzw. 52 Takte. Für eine ruhende Messung
gelten `0x0438 = 0` und `0x043c ≠ 3` bei jedem Widerruf der
Beobachtung. Dieser kostet dann 23 statt 25 Takte. Der Bewegungsfehler
führt beide Helfer je zweimal aus, der Druckstopp je einmal.

Der [TX-Marker](zmove_wait.md) kann die Rechnung weiter einschränken.
TX bis 74 gilt unter anderem bei freiem Bit 7. Wenn der konkrete TX
den Marker nicht löscht, reichen 78 Takte. Bei leerem Ring sind es 61.
Mit 78 und Rest 611 genügen 557 Takte F1, also auch Bett null allein.
Mit 61 und Rest 611 genügen 574, sodass gültige Fristen allein reichen.
Der TX, der den Marker löscht, benötigt weiter 84. Mit Rest 610,
gültigen Fristen, E-Richtung null und ruhender Messung passen auch
dann beide Stopps. Mit 611 überschreitet der Druckstopp die Grenze
um einen Takt.

## Wann gelten die Heizfristen?

Die [Widerrufe](../solo_auto_revoke.md) prüfen zuerst beide
angeforderten Kanäle und nach Löschen des Hotends noch das Bett.
Jede erreichte Prüfung eines angeforderten Kanals verlangt
`(OCR3x − TCNT3) modulo 65.536` im Bereich 5 bis 12.500 bei der
Zählerlesung und ein freies OCF3A bzw. OCF3B beim Flagtest. Ein
freies TOV3 allein sagt darüber nichts aus. Nur für diese beiden
Widerrufe entfällt dann `0xdc16`. Alle übrigen Kosten bleiben breit.

Alternativ reicht folgende Bedingung bei TX. Das jeweilige
Vergleichsflag ist frei und der Abstand zum Vergleich beträgt
höchstens 12.500 sowie mindestens den Tabellenwert. Die Angaben
gelten bei unveränderten Registern und Besitzern, laufendem Timer3 im
Normalmodus mit Teiler 256 und ohne verborgene Treffer.

| Stopp | Hotend mindestens | Bett mindestens | Späteste Hotend-Probe ab TX | Späteste Bettprobe ab TX |
|---|---:|---:|---:|---:|
| Bewegung | 9 | 10 | 923 | 1.158 |
| Druckgrenze | 9 | 9 | 783 | 1.018 |

Vom TX bis zur Vordergrund-CLI liegen höchstens 84 + 625 Takte ohne
weitere Auswahl. Bis zum Eintritt in den Heizwiderruf kommen 153
bzw. 13 Takte hinzu. Das Hotend wird nur im ersten Aufruf geprüft,
bis dahin genügen weitere 61 Takte. Für das Bett enthält die Rechnung
alle 296 Takte beider Widerrufe einschließlich eines möglichen
Fristfehlers. Der Prüfer vergleicht alle 65.536 Abstände mit der
AVR-Rechnung und alle 256 Vorteilerphasen mit den Zeitgrenzen.
Es vergehen höchstens vier bzw. fünf Zählerschritte.

## Gegenproben

[wait_stop.py](wait_stop.py) prüft den verknüpften Graphen mit
`python3 -B joint/wait_stop.py SOURCE 2995.zip`. Die Funktion
`audit(case, split)` erhält die unveränderten breiten Zeitkurven mit
dem [Druckstopp bis 597](faults.md). Der kurze Zweig ohne volle
Abschaltung bleibt erhalten, mit F1 bis 16 bzw. 9 und den bisherigen
Folgeauswahlen. Der lange Zweig sperrt den regulären neuen Timer1 und
den E-Dienst nach der Abschaltung unter den bisherigen Voraussetzungen.
Die Prüfung verwendet keinen gemeinsamen Abzug für alten und neuen
Timer1. Für 78 und 61 vergleicht sie die vollständigen Zeitkurven
vor der Änderung der einzelnen TX-Dauer.

Beide Suchverfahren decken an jeder geprüften Grenze alle Phasen
bereits bei A = T = 1 ab. Für die verkürzte Z-Rückkehr selbst bleibt
der jeweilige Fristnachweis erforderlich. Ein zusätzlicher Takt lässt
jeweils alle 10.196 Phasen selbst ohne frühe Auswahl von A oder T offen.
Die [Tests](wait_stop_test.py) prüfen auch verlorene Zweige, geänderte
Eingaben und den Zählerüberlauf. Aus offenen Phasen folgt kein
beobachteter Empfangsfehler. `releaseProof=False`.
