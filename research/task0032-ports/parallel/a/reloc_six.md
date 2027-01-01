# X44 · Sechs ganze V1-Druckaufträge mit Schichtkorrektur

[Auswertung der Rohspuren](reloc_six.py) im lokalen Bild 9c95d83b
ab Reset mit Hotend und Bett. Gemeinsame Zeitachse bei 16 MHz,
Startmarke der Konturvorbereitung 120.466.718. Wie im
[ersten Vergleich](../../joint/solo_native_contours.md) misst das
Mittel 89,28 mm XY über die Zeit von der Entnahme nach der Anfahrt
bis zur letzten Ecke, einschließlich aller 15 Schichtwechsel und
Wartezeiten. Es beschreibt keine Höchstgeschwindigkeit.

| Eingabe | Dauer in Takten | mm/s | Pulszahl E vor und zurück zusammen | Spätester Empfang bis UDR ab Byteende | Timer0 ab Überlauf bis Quittung |
|---|---:|---:|---:|---:|---:|
| steady | 84.867.355 | 16,8319 | 1.194 | 812 | 862 |
| fault | 84.883.928 | 16,8286 | 1.194 | 812 | 834 |
| aligned | 95.836.445 | 14,9054 | 1.202 | 812 | 899 |
| pause | 96.147.758 | 14,8571 | 1.202 | 812 | 852 |
| ack | 98.797.881 | 14,4586 | 1.198 | 812 | 834 |
| gap | 99.842.543 | 14,3073 | 1.202 | 881 | 869 |

**Ergebnis aller Fahrten.** XYZ am Ende 5.054 / 194 / 2.560.
840 Buchungen plus zwei ECMP-Buchungen ergeben 842 E netto.
An allen 64 Ecken wird der gerichtete Motorstand mit Saldo und
Vorhalt gegen die Buchungen geprüft. Die lokale Abweichung beträgt
höchstens zwei Schritte, am Ende null. Vor der Positionsmeldung sind
alle E-Flanken abgeschlossen. Die geänderte Anzahl der Vor- und
Rückpulse ergibt keine kumulative Abweichung.

## Nachschub

Der Prüfsummenfehler an N91 mit Wiederholung lässt die Queue wie in
steady erst zum Abschluss leer werden. Bei den anderen vier Fahrten
steht schon der vollständige Eingangsrahmen der nötigen Folgezeile
erst nach dem Zwischenhalt zur Verfügung. Selbst eine sofortige
Verarbeitung dieses Rahmens hätte ihn nicht vermieden. Bis zum
Neubeginn des Empfangs gibt es keine XYZ-Flanke. Jeweils ein
E-Rückpuls schließt den alten Auftrag ab.

| Verlauf | Leerstand T | E-Puls ab T | Beginn Nachschub ab T | Benötigter Rahmen vollständig ab T |
|---|---:|---:|---:|---:|
| aligned | 145.990.040 | 355 | 10.012.718 | 10.017.198 |
| pause | 145.990.040 | 355 | 10.354.699 | 10.359.179 |
| ack | 143.189.764 | 352 | 13.237.499 | 13.241.979 |
| gap | 141.615.779 | 355 | 13.829.851 | 14.181.561 |

Für [verschobenen Empfang](restart.md) ergeben sich in pause, ack
und gap 32.000.001, 15.993.717 und 16.025.009 mögliche erste
Abschlüsse. Das längste zusammenhängende RX-Stück ab der ersten
abweichenden Auswahl umfasst zwei Bytes. Die größten Lesealter
des ersten und des zweiten sind 991 und 576 Takte. [Ankunft vor
der Entnahme](reloc_refill.md) und [Veränderung des letzten
Pulses](reloc_tail.md) haben eigene Anfangsbedingungen.

## Gemeinsame Uhr

In jeder der sechs Aufnahmen bleiben im ungünstigsten gleitenden
Intervall von 16.384 Takten 801 Takte außerhalb der ISR. Das
Intervall beginnt bei 122.053.882. Ereignisrechnung und unabhängige
Zählung jeder Taktzelle stimmen überein. Längste beobachtete
zusammenhängende ISR-Zeit 5.290, größte COMPB-Verzögerung 670,
größter ADC-Verzug 709 Takte. Bei den beobachteten Heiz-CLI im
Druckabschnitt ist UDRIE aus. Ein früherer TX im Regleraufruf
ist damit vereinbar, siehe [Nachschub und Heizfreigabe](reloc_grant.md).
Alle Werte gelten für die angegebenen Verläufe. Weder ein Minimum
an Rechenzeit für jeden denkbaren Druck noch ein allgemeiner
Ausschluss von UART-Fehlern folgt daraus.

## Wiederholen

[Aufnahme](reloc_capture.py) mit PyPy 3.11 und aktiven Assertions.
Die Positionen sind Quellstand 35798809, Archiv #2992, #1436,
avr-objdump, #3000, Pilotverzeichnis RF2000-X44, neues Ausgabe-
verzeichnis und die Profile aligned, steady, pause, fault, ack, gap.
Die drei alten Archive dienen Bootloader, Werkzeugen, EEPROM und
Strukturvergleich. Keine alte Druckfahrt wird übernommen.

[Prüfer](reloc_six.py) mit CPython, NumPy, NetworkX 3.4.2 und
aktiven Assertions. In Reihenfolge #2992, #1436, avr-objdump, #3000,
Pilotverzeichnis und Ausgabeordner übergeben, dazu `--dense`.
Die SHA-256 über die 21 sortierten Dateinamen mit je Nullbyte und
binärem SHA-256 ist
`16a191ed7986e7963a30fdd5a00bdf03f175a0371bdf8e3c5180e9f1b0db2938`.
`--compare` mit einem zweiten Verzeichnis prüft zusätzlich sämtliche
Rohdaten einschließlich aller sechs Listen offener Reglerstellen.
Für die offizielle Zuordnung ist der [Archivvergleich](reloc_bound.py)
erforderlich. Die Rohdaten bleiben außerhalb von Git.

## Nachprüfung mit #3006 und #1442

[Beide Programme](reloc_native_pair.md) geprüft. Das Pilotprogramm
wurde mit #3006 abgeglichen. Der zweite Durchlauf entstand unmittelbar
mit #1442 und dem [zusätzlichen E-Beobachter](reloc_arms.md).
Alle 21 Grunddateien einschließlich der sechs Listen offener
Reglerstellen stimmen byteweise überein. Die gleitenden Zeitfenster
wurden für das Paar mit unabhängiger Taktzählung geprüft.
Der Vergleich gilt für dieselben Startbedingungen und Eingaben
einschließlich der absichtlichen Störungen.

`reloc_bound.py` erhält in dieser Reihenfolge #2992, #3006,
#1442, den Pilotordner und die neue Sammlung, dann `--pins`
mit Quellcommit und beiden ZIP-SHA-256 in der Reihenfolge Arduino,
Native. Dazu `--pilot` mit dem Verzeichnis RF2000-X44 und avr-objdump,
sowie `--dense`. Der Inhaltsabgleich durch `reloc_six.py` verwendet
`--compare` mit der neuen Sammlung. Die Bindung gilt für die Aufnahmen,
sie ist keine allgemeine Echtzeitfreigabe.
