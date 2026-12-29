# X44 · Abschaltung beim tatsächlichen Warten auf die Z-Korrektur

**An `0xec26 × 0x27810` reicht bei belegter Queue eine zusätzliche
Frist für das Bett in drei der sieben M116-Fälle.** Beim direkten
Einstieg `0x27812` reichen die kürzeren Abschaltwege allein nicht.
Die folgenden Zahlen gelten für Arduino #2995, das breite Modell und
alle 10.196 gemeinsamen Phasen bis zur ersten Empfangslücke.

Vorausgesetzt sind der [tatsächliche Warteweg](wait_deadline.md) über
`0xecda`, freie Abschlussflags und eine Z-Frist, die den Rückweg über
`0x31090` ausschließt. Für den ersten COMPA und den nächsten Timer1
gilt jeweils ein Mindestabstand von 1.179 Takten ab TX. Für Timer1
reichen zum Beispiel TCNT1 = C ≤ 1.817 und eine gespeicherte Zeitbasis
B mit B + C ≤ 4.819. Dann bleiben höchstens 618 Takte bis RETI.
Die [Betriebsbedingungen](progress.md) gelten weiter.

## IN vor der Abschaltung

Die Tabelle rechnet mit einem Takt für IN und 82 für den bereits
wartenden RX. F1 zählt ab CLI bis einschließlich des Befehls nach der
Wiederherstellung von SREG. Die zweite Auswahl muss spätestens in
Takt 1.531 liegen.

| Abschaltung | TX bis | F1 bis | Zweite Auswahl spätestens |
|---|---:|---:|---:|
| Transport oder Diagnosespeicher | 84 | 719 | 1.504 |
| M116, Hotend entfallen, Bettfrist eingehalten | 74 | 756 | 1.531 |
| M116, Bett entfallen | 74 | 754 | 1.529 |
| M116, beide entfallen | 74 | 730 | 1.505 |
| Beliebiger Grund, beide Tastgrade null | 84 | 730 | 1.515 |

An `0xec26` ist der aktive Bewegungszeiger null. **Ein positiver
Queue-Zähler bei TX ist für die drei M116-Zeilen eine zusätzliche
Voraussetzung.** Erst dann greifen der [Ausschluss von M109 und
M190](heatwait.md), der [Tastgrad des entfallenen Kanals](heatwait_duty.md)
und die [TX-Grenze ohne Resend-Markierung](heatwait_marker.md). Dazu
gehören auch der reguläre Dispatcher, die abgeschlossene Initialisierung
und die bisherigen Regeln für Register, Stack, Queue und Objektbesitz.
Eine belegte Queue allein schließt den Teilnehmerverlust bei M116 nicht
aus. Die erste und letzte Tabellenzeile brauchen weder eine Queue-Annahme
noch die zusätzliche Bettfrist. Dort reichen sogar 625 Takte alter Rest.

## Wann braucht das Bett noch Zeit?

Nur wenn das Hotend allein entfällt und der angeforderte Tastgrad
des Betts positiv bleibt, ist die zusätzliche Bedingung nötig. Das
betrifft die Maskenwechsel 1 → 0, 1 → 2 und 3 → 2. Hinreichend sind
bei TX ein freies OCF3B ohne verdeckten Treffer und

`10 ≤ (OCR3B − TCNT3) mod 65.536 ≤ 12.500`.

Timer3 läuft im Normalbetrieb mit Teiler 256 und ohne fremde
Zugriffe. Der [Prüfer](wait_cut.py) kontrolliert die Schreibstellen in
TX, altem Timer1, RX und Abschaltung. Bis zum IN liegen keine weiteren
Öffnungen. Nach IN gewinnt RX vor Timer3. A und Timer1 sind frühestens
bei 1.179 zugelassen, COMPB und der Timer0-Überlauf bei 1.532.
Innerhalb der Sperre bis einschließlich des letzten möglichen Betttests
bei `0xdc12` genügen sogar ohne Abzüge für Kanal, Messprobe oder
Fehlerstatus 487 Takte. Für die Fristberechnung bleibt der volle
Timer1-Rest erhalten.

`74 + 625 + 1 + 82 + 487 = 1.269`.

Für alle 256 Vorteilerphasen vergehen bis dahin höchstens fünf
Timer3-Schritte. Jeder erreichte Vergleich bei `0xdc10` findet damit
noch 5 bis 12.500 Schritte vor und das Flag bleibt frei. Bei neun
Schritten zu Beginn könnten bereits vier verbleiben. Der Prüfer testet
alle 65.536 Differenzen einschließlich des Zählerüberlaufs.

Beim [doppelten Widerruf](../solo_auto_revoke.md) ist an dieser
Vordergrundstelle keine Messprobe reserviert. Der entfallene
Hotend-Kanal hat Tastgrad null. Mit der Bettfrist entfällt der
Fehleraufruf `0xdc16` in beiden Prüfungen. Die gemeinsame Zeit ab
`0xdc9c` sinkt von 276 auf 249 Takte. Der volle Abschaltweg kostet
somit höchstens `783 − 276 + 249 = 756` Takte. Bei entfallenem Bett
bleibt ein Fristfehler des Hotends zulässig.

## Grenze der Rechnung

Der Prüfer wiederholt die Präfixsuche und den unabhängigen Vergleich
mit allen 210 Reihenfolgen. Der kurze Abbruch bleibt erhalten. Bei
F1 = 757 und TX bis 74 bleiben vier Phasen offen. Ohne die
zusätzliche Bettfrist wären es bei 783 Takten noch 108. Bei F1 = 756
und TX bis 84 bleiben 40, mit TX bis 74 und altem Rest 625 noch 28.

Für `0x27812` folgt der erste RX erst nach der Abschaltung. Bis zum
Lesen kommen weitere 33 Takte hinzu. Bei 618 Takten altem Rest bleiben
für F1 höchstens 544 bei TX bis 84 und 554 bei TX bis 74. Selbst die
kürzesten Graphwege von CLI zur vollen Abschaltung kosten mindestens
559 für Transport, 560 für Diagnosespeicher und 605 für HeatWait.
Mit getrennten Obergrenzen für TX und Timer1 bleiben hier alle 10.196
Phasen offen. Ob die langen Rückwege gleichzeitig mit einer angenommenen
Abschaltung eintreten, ist damit nicht entschieden.

Aus `research/task0032-ports` mit dem [geprüften Zwischenstand](pending.py)
und aktiven Assertions ausführen.

```sh
python3 -B joint/wait_cut.py /pfad/1b16d032 /pfad/2995.zip /pfad/*.pending
python3 -B -m unittest joint.wait_cut_test
```

`conditional=True`, `releaseProof=False`.
