# X44 · Timer1 nach Bewegungsfehler und Druckgrenze

**Die beiden [Abschaltfälle](wait_stop.md) beim echten Z-Warten
bestehen bis zur ersten Empfangslücke auch mit dem Timer1 des
Fehlerzustands**, wenn die passende T-Frist eingehalten wird.
Ein regulärer neuer Timer1 ist nach der Abschaltung ausgeschlossen.
Der tatsächliche Folgeeintritt kostet bis zu 149 bzw. 227 Takte.
Die Datenrate bleibt bei einem RX-Abschluss je 640 Takte zulässig.

## Fristen ab der Auswahl von TX

Es gelten Arduino #2995, die 10.196 gemeinsamen Phasen und die
[Betriebsbedingungen](progress.md) des breiten Modells mit leerem
Empfänger bei TX, erstem RX-Abschluss während TX und wacher CPU.
A liegt frühestens bei 1.179. Bei der vollständigen Abschaltung
bleibt der E-Dienst nach dem Widerruf gesperrt. T bezeichnet
die früheste nächste Timer1-Auswahl, auch beim Fehler. Dafür
gelten die [Z-Frist](wait_deadline.md) mit beiden freien
Abschlussflags und der unveränderte CTC-Betrieb bis zur Lücke.
Für den Zähler C = TCNT1 und die Zeitbasis B bei TX reichen
C ≤ 2.996 − T und B + C ≤ 5.998 − T.

| Fall | TX bis | Alter Rest | F1 bis | T ab | C bis | Offene Phasen bei T − 1 |
|---|---:|---:|---:|---:|---:|---:|
| Bewegung mit Bett null und gültiger Hotend-Frist | 84 | 618 | 536 | 1.239 | 1.757 | 10.196 |
| Druckgrenze unter denselben Bedingungen | 84 | 618 | 544 | 1.330 | 1.666 | 104 |
| Bewegung mit freiem TX-Marker unter denselben Heizbedingungen | 74 | 618 | 536 | 1.229 | 1.767 | 10.196 |
| Druckgrenze mit freiem TX-Marker unter denselben Heizbedingungen | 74 | 618 | 544 | 1.320 | 1.676 | 64 |

Allgemeiner reicht eine beliebige Kombination aus der
[geprüften Tabelle](wait_stop.md), die M = TX + alter Rest + F1
auf höchstens 1.246 begrenzt. Dann genügt T ab **1.247 bei Bewegung**
bzw. **1.330 bei der Druckgrenze**. Bei T ab 1.179 allein bleiben
in beiden Fällen am Grenzwert alle Phasen offen. Die Frist erlaubt
dann Timer1 vor dem ersten Lesen. Die strengere Zeitbedingung
betrifft nur die Fälle mit vollständigem Widerruf. Beim kurzen Ausgang
sind bereits die ersten beiden RX-Auswahlen vor 1.179 und beide
Rückgaben vor 1.280.

## Warum der Folgeeintritt nur einmal zählt

Der [Prüfer](wait_stop_gap.py) verwendet dieselben Heizwiderrufe
wie beim [Terminalweg](wait_terminal.md). Beide Freigabebits in
TIMSK3 sind danach gelöscht. Die beiden Wege unterscheiden sich
beim Terminalbyte.

* Beim Bewegungsfehler setzt `0x246f2` den Wert 1. Der Eintritt
  mit 149 Takten löscht die eigene Freigabe OCIE1A.
* Bei der Druckgrenze setzt `0x3307e` den Wert 8. Der Folgeeintritt
  durchläuft die Buchung der alten Periode, überspringt bei
  `0xe642` den aktiven Rückzug und schreibt 3.000 nach OCR1A.
  Er benötigt einschließlich Eintritt und RETI 221 Takte bei
  freiem Flag und 227 über `0xe664`. OCIE1A bleibt freigegeben.

Bis zur ersten Auswahl des neuen Timer1 können ohne ihn nur drei
RX-Auswahlen nötig sein. Die dritte läge spätestens bei
`1.246 + 7 + 2 × 82 = 1.417`, die Rückkehr bei 1.499. COMPB
und Überlauf kommen frühestens bei 1.532 in Betracht. Der neue
Timer1 kehrt daher spätestens bei `1.417 + 227 = 1.644` zurück.
Der erste Vergleich liegt unter den Z-Fristbedingungen frühestens
bei 1.179, der dabei wirksame TOP beträgt mindestens 1.183.
Auch ohne Umschreiben käme ein zweiter Vergleich frühestens nach
2 × 1.179 Takten. Die Anhebung auf 3.000 erfolgt davor, bei noch
kleinem Zähler. Der nächste Treffer liegt damit hinter der Lücke.

## Vier RX-Dienste genügen

Bei der Bewegung kann Timer1 vor dem zweiten RX gewinnen. Dann
liegt die Auswahl spätestens bei `1.246 + 7 + 82 + 149 = 1.484`.
Bei der Druckgrenze muss der zweite RX unter der obigen Frist
vorher ausgewählt sein, spätestens bei `1.246 + 1 + 82 = 1.329`.
Die erste und zweite Auswahl gehen also COMPB und Überlauf voraus.

In den gemeinsamen Phasen bis 2.559 gibt es einen Überlauf nur
in der COMPB-Gruppe mit höchstens 654 Takten. Für COMPB und
Überlauf zusammen genügen 740 Takte. Für das dritte Lesen reicht
bei der Druckgrenze `1.246 + 10 + 227 + 740 + 2 × 82 + 33 = 2.420`,
also vor dem fünften möglichen Byte. Für die vierte Rückkehr
genügen `1.246 + 10 + 227 + 740 + 4 × 82 = 2.551`. Bei der Bewegung
sind es mit 16 statt 10 und 149 statt 227 höchstens 2.479.
Beide Rückgaben liegen vor 2.560. Es reichen sieben Auswahlen.

Der Prüfer zählt alle 210 Reihenfolgen auf. Die
[Gegenproben](wait_stop_gap_test.py) treffen die Entscheidung
zusätzlich für jede einzelne gemeinsame Phase aus den konkreten
Abständen bis COMPB und Überlauf. Die Phasenzahlen bei T − 1
sind offene Modellfälle. Ob eine solche Situation bei einem Druck
vorkommt, bleibt gesondert nachzuweisen. `conditional=True`,
`releaseProof=False`.
