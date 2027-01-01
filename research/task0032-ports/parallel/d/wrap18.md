# X44 auf 1f6acee1 bei 18 bis 254 Timer0-Ticks

Für **reguläre Timer1-Eintritte** schließen die folgenden Obergrenzen
einen ersten verspäteten OCR0B-Zugriff und einen unquittierten Überlauf
bis zur nächsten Periode aus. Einheit ist ein CPU-Takt bei 16 MHz.

| Ziel | Takte höchstens | Strikte Frist | Abstand |
|---|---:|---:|---:|
| Sichtbares B bis OCR0B ohne laufenden B | 3.952 | 4.032 | 80 |
| Sichtbares B bis OCR0B mit laufendem B | 3.271 | 4.032 | 761 |
| Überlauf bis Quittung | 15.334 | 16.384 | 1.050 |

Es gelten die Betriebs-, Bild- und Zugriffsannahmen aus
[wrap_current.md](wrap_current.md), insbesondere das initialisierte
B-Raster ab OCR0B = 64 und eine gültige Vorgeschichte. Jeder positive
autonom abgearbeitete Abstand einschließlich Resten liegt in 18 bis
254 Ticks, der Richtungswechsel bei 40. Ein geerbter Rest von 1 bis 17
Ticks fällt heraus. Für Schrittintervalle ab 30 mit legalen kurzen
Schlussstücken gilt die dortige Rechnung. Ein früher Rückweg vor der
ersten Timer1-Öffnung ist hier ausgeschlossen.

Zusätzlich erforderlich sind die geprüfte Timer3-Initialisierung, sein
freier Lauf sowie die privaten Zugriffe auf `pwm_count_heater`,
`heaterLeaseFailed`, `heaterLeaseReady` und `watchdogActive`. Diese
Voraussetzungen sind Teil des Modells. Die Grenzen beweisen weder die
Konfiguration eines bestimmten Druckers noch eine Druckvorgeschichte,
UART-Verlustfreiheit oder physische Heizabschaltung. Der fehlgeschlagene
Linked-Schritt von #3002 bleibt offen. `releaseProof=False`.

## Abstand zweier COMPA-Auswahlen

Der [Ansatz von A](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/timer_short.md)
benutzt den Abstand ab Ende des ersten A. Für Arduino #3002 und
Native #1438 prüft [wrap18.py](wrap18.py) alle drei TCNT0-Lesestellen
im ELF. Ab Beginn des IN bis einschließlich RETI ergeben sich 47, 48
und 48 Takte. Vom Rumpfbeginn bis zur Probe vergehen mindestens 101.
Bei 18 Ticks wird das nächste autonome Flag frühestens 19 × 64 + 1
Takte nach der Probe sichtbar. Zwischen Auswahlen liegen mindestens
1.318 Takte, nach RETI bleiben mindestens 1.169. Jede erneute Freigabe
kann eine zusätzliche sofortige Auswahl bewirken. Dafür enthält der
jeweilige Schreibzugriff bereits 262 Takte. Der nächste autonome
Abstand gilt auch nach dieser Zusatzwahl.

Der nicht verschachtelte COMPB-Rumpf braucht ohne Verfeinerung
höchstens 1.557 Takte. Selbst bei Teiler eins passt damit höchstens
ein neuer Timer3-Umlauf in den Rumpf. Unter den zusätzlichen
Speichervoraussetzungen berechnet der Prüfer den B-Graphen erneut
und gleicht ihn mit dem Archivbericht ab. Er verwendet 1.122 Takte
vor Einschränkung der Probenwerte. Die 1.098 nach dieser Einschränkung
werden nur verglichen. Einschließlich zehn Takten Eintritt und zweier
Fortsetzungsbefehle liegen 1.134 unter 1.169. Die ersten drei offenen
Stellen von Timer1 enthalten keine A-Freigabe. Dort passen somit
weder zwei unmittelbar aufeinanderfolgende A noch A, B, A.
Jeder vollständige Durchgang braucht mindestens zwei verdrängende B.
Bei 17 Ticks reichen 1.105 Takte für diesen Ausschluss nicht.

## Gemeinsames Budget für Timer1

Die [Grundrechnung](../../solo_timer_carry.md) zählt einschließlich
eines angeschnittenen Dienstes für den Horizont H höchstens
`a = 1 + floor((H + 262) / 1318)` autonome A. Das
[Überlaufraster](../../solo_timer_chunks.md) liefert höchstens b = 4
verdrängende B ab dem sichtbaren Überlauf. Bei fortlaufendem Raster ist
der B des vorigen Viertels vor dem Umschlag ausgewählt. Ein laufender
B darf hinzukommen. In höchstens fünf B liegt höchstens eine
ADC-Veröffentlichung. Dafür genügen 1.132 + b × 690 Takte.

| H | a | b | vollständige neue Durchgänge m | kT | kF |
|---:|---:|---:|---:|---:|---:|
| 4.032 | 3 oder 4 | 0 | 0 | 7 oder 8 | 9 oder 10 |
| 8.128 | 7 | 1 | 0 | 12 | 14 |
| 16.384 | 13 | 4 | 0 | 21 | 23 |
| 16.384 | 13 | 4 | 1 | 22 | 22 |
| 16.384 | 13 | 4 | 2 | 23 | 21 |

Mit `m ≤ floor(b / 2)` reichen für das alte Endstück und alle neuen
Durchgänge **zusammen** `kT = 1 + a + 1 + m + 2 + b` offene Befehle.
Gezählt sind ein möglicher Anschnitt, a autonome A, je eine A-Freigabe
im Endstück und pro Durchgang, zwei im Vordergrund und b B.
Das Endstück alleine erhält höchstens `1 + a + 1 + b`, weil bei seiner
Ausführung noch keine der späteren Freigaben vorliegt. Für den
Vordergrund kommen die Rückkehr des alten Timer1 und m weitere hinzu.
Mindestens 3m Rückkehren führen in die Durchgänge selbst. Damit reichen
`kF = a + 6 + b − m`. Die Obergrenzen bleiben bei 23 und gelten schon
bis zum ersten denkbaren 24. offenen Befehl. Ein durchgehend aktiver
alter Timer1 erhält separat die Fragmentkurve bei `1 + a + b + 2`.

Für zwei vollständige Durchgänge maximiert der Prüfer
`suffix[k] + prefix[i] + prefix[j]` mit `k+i+j ≤ kT`,
`i,j ≥ 3` und der Einzelgrenze für k. Alle Kurven sind monoton.
Bei (9,10,4) ergibt sich 2.023 + 2.026 + 1.480 = 5.529.
Dazu kommen je 400 bis zur ersten Öffnung und höchstens 404 für
einen letzten unvollständigen Eintritt. Die Überlaufgrenze ist

`111 + 6 + 1132 + 4×690 + 64 + 10 + 13×236 + 2×400 + 5529 + 1450 + 404 = 15334`.

Mit null oder einem vollständigen Durchgang ergeben sich 11.037 und
13.462. Für den B mit Vorgänger beginnt die Rechnung am früheren Flag.
Nach Abzug von 4.096 Takten bleiben 3.271.

Beim direkten B erreicht das alte Endstück höchstens vier offene
Befehle. Bis zum dritten autonomen A wären 2 × 1.318 Takte nötig,
während zwei A und das Fragment bis dahin höchstens 2 × 236 + 1.785
kosten. Drei A ergeben 3.946 Takte bis OCR0B. Für vier Auswahlen vor
dem Auswahlhorizont 4.032 − 112 = 3.920 muss das erste A beim Schnitt
bereits laufen. Höchstens 3.920 − 1.169 − 2 × 1.318 = 115 Resttakte
bleiben. Ein niedriger priorisierter Dienst kann dann nicht laufen.
Damit ergeben sich `6 + 112 + 115 + 3×236 + 1384 + 1223 + 404 = 3952`.

## Wiederholung

Wie bei [wrap_current.py](wrap_current.py) ab `research/task0032-ports`
mit Python ab 3.11, aktiven Assertions, NetworkX 3.4.2 und SOURCE auf
`1f6acee1620b7bbcfa29eea233b76f39011e60a2`. Der Prüfer übernimmt
die Archivbindung, den Bildvergleich und die vollständige Neuberechnung
der vier Kurven. Die Tests vergleichen alle Aufteilungen der offenen
Befehle mit einer unabhängigen Aufzählung und prüfen Fristgleichheit.

```sh
python3 -B -m parallel.d.wrap18 "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.wrap18_test
```
