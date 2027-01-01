# RF2000-X44 Solo · Timer5 vom Start bis zum Ende der sechs V1-Aufträge

Auf [dem nativen Programm](reloc_native_pair.md) folgen den
[793 Temperaturticks](reloc_service.md) 793 vollständige
Erneuerungen. In keiner Fahrt wird der Timer5-Vergleich erreicht.
Der kleinste Abstand zur Vier-Tick-Grenze beträgt 1.449.602 CPU-Takte.
Bei 16 MHz sind das 90,6 ms. Die Zahlen gelten im Modell mit
den konkreten ADC-Eingaben und den sechs Empfangsfolgen.

| Profil | Erneuerungen | Spätestes OCR5A ab Tickflag | Kleinste Reserve vor der Grenze | Von der vorigen Probe bis OCR5A höchstens | Fallende PA7-Fenster |
|---|---:|---:|---:|---:|---:|
| steady | 127 | 129.268 | 1.486.860 | 1.711.963 | 398 |
| fault | 127 | 129.902 | 1.485.970 | 1.712.792 | 398 |
| aligned | 134 | 126.987 | 1.515.808 | 1.683.113 | 419 |
| pause | 134 | 146.914 | 1.472.798 | 1.726.121 | 420 |
| ack | 135 | 123.025 | 1.498.223 | 1.700.654 | 425 |
| gap | 136 | 165.758 | 1.449.602 | 1.749.123 | 427 |

## Vergleich, Nachprüfung und WDR

Der [Beobachter](reloc_progress.py) erfasst TCNT5 beim Lesen des
niedrigen Bytes und OCR5A beim wirksamen Schreiben 22 Takte später.
Erste Epoche 10.332.090 zwischen B₁ und B₂, Teiler 256,
Anfangsziel 12.500. Es gilt Phase null auf der Modelluhr, also
Rest 186 bei Timerstart. Der [Prüfer](reloc_progress_check.py)
rechnet die Zählerstände ab dieser Epoche einschließlich aller
Umläufe nach. Für jede Probe p ist das neue Ziel der gelesene Wert
plus 12.500 modulo 65.536. Ab der alten Probe bzw. beim Start ab
der Epoche liegt die erste unzulässige Zeit bei
`(floor(p / 256) + 12496) × 256`. Entscheidend ist der Abstand
bis zum neuen Schreiben, am Ende bis zum tatsächlichen Spurende.

Die zwei Kanalaktualisierungen gehören zum selben Tick und liegen
vor der Probe. Die ausdrücklichen Abschaltungen sind ausgenommen.
In aligned folgt ihnen noch der reguläre Nulldurchgang.
Das erste OCR5A liegt stets 16.955 Takte nach B₃₉₁. Für den
vollständigen Abschluss einschließlich WDR rechnet der Prüfer
mit weiteren 1.024 Takten. Damit werden sowohl die
[erste Grenze von 1.584.067](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/heat_age_boot.md)
als auch die [Folgegrenze von 1.597.184](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/heat_age.md)
ab dem jeweiligen COMPB-Flag eingehalten.

Im ELF folgt auf den Store bei 0x2c846 der Aufruf bei 0x2c84a.
Die Nachprüfung verlangt 5 bis 12.500 verbleibende Zählertakte
und ein gelöschtes OCF5A. Der Vergleich bleibt über den gesamten
angesetzten Nachlauf gültig. Damit fällt der Sprung ohne WDR
bei 0x2c850 weg. Der gesperrte Pfad erreicht WDR bei 0x2c876
vor dem Wiederherstellen von SREG. Der kalte Zweig ab 0x2c884
kann noch die Heizsperre und den EEPROM-Zustand prüfen.
Die vier halboffenen Bereiche 0x2c84a–0x2c8a6, 0x2ab0c–0x2ab38,
0xe89a–0xe8be und 0x23f66–0x23f7a enthalten zusammen höchstens
96 Befehlspositionen zu je höchstens fünf Takten. Kein Pfad
durchläuft bis WDR eine davon zweimal. Auch die Rücksprünge
enden direkt bei WDR bzw. RET. Damit reicht der angesetzte Nachlauf.
Zwischen zwei WDR liegen so höchstens 1.750.147 Takte einschließlich
Reserve. Das initiale WDR bei 0x625a erfolgt nach Timerstart unter
Sperre. Der letzte beobachtete Rest bis Spurende ist höchstens
1.402.353 Takte.

## Externer Watchdog

Vorausgesetzt sind der initiale HIGH-Pegel aus dem Aufruf bei
0x624e, unveränderte Freigabe und korrektes Rücklesen des Ausgangs
PA7. Der Zähler bei SRAM 0x0201 beginnt mit 62 und wechselt bei den
Aufrufen ab 0x2b766 zwischen 63 und 62. Das Umschalten bei 0x2b792
über 0x2b6aa erfolgt unter dem gültigen Timer5-Vergleich. Damit
liegen die fallenden Flanken in den Diensten B₆₂, B₁₈₇ usw.
Zwischen der Auswahl des früheren und der Rückkehr des folgenden
dieser Dienste liegen höchstens 512.683 Takte, einschließlich
der Prüfung der Ränder an Start und Ende. Alle 15.164 PORTA-Proben
bei anderen Pinwechseln passen zur so bestimmten Parität.
Das sind 2.487 abgeleitete Zeitfenster. Eine direkte Messung
der Flanken oder der elektrischen Überwachung steht aus.

## Wiederholung

Wie [contour_capture](contour_capture.py) mit PyPy 3.11 und
Assertions. Für die Zusatzaufnahme mit reloc_progress.py folgen
Quellbaum 35798809, ZIP #2992, ZIP #1436, avr-objdump, ZIP #3006,
ZIP #1442, ein neues Ausgabeverzeichnis und die sechs Profilnamen.
Für den CPython-Prüfer folgen die gebundene native Vergleichsaufnahme
mit [allen 21 Dateien](reloc_six.py) und das neue Verzeichnis.
Bei Wiederholung auf #3007 und #1443 beide Aufnahmen auf dieses
Paar beziehen. Programm und IRQ-Pfade sind [abgeglichen](reloc_pair.md).
Rohspur und Öffnungen müssen bytegleich bleiben. Neun Gegenproben
je Profil. SHA-256 über sortierte Profilnamen, Nullbyte und jeweils
binären SHA-256 der normalisierten Timer5-Daten
`e8a8bb268e06106f3c13bc3b999ea7baa41c4227bcc0332d8943a022cbbdd885`.
