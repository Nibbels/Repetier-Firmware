# X44 · Timer1 bei einer negativen Z-Flanke und beim Aufwachen

**Ein echter Korrekturpuls verschiebt die letzte Öffnung bei bereits
bereitem Motor auf 576 bis 624 eigene Takte.** Wird Z erst im selben
Aufruf bereit, sind es 792 bis 840. Beim ersten Einschalten und vor
Ablauf der Wartezeit gibt es keine Flanke. Diese beiden Aufrufe haben
andere Rückwege.

Der [Prüfer](wait_pulse.py) führt die Timer1-Befehle der vier Programme
von der Vektorauswahl bis einschließlich RETI aus. Er verwendet den
[regulären Z-Warteweg](wait_clamp.md) und kontrolliert die eigenen
Takte unabhängig anhand der ausgeführten Befehlsübergänge. Alle
Angaben sind CPU-Takte vor Hinzurechnung fremder Dienste.

| Z-Motor und Flanke | Erste Öffnung | Letzte Öffnung | Größte Lücke zwischen Öffnungen | Letzte TCNT1-Probe | Bis RETI |
|---|---:|---:|---:|---:|---:|
| Bereit, kein Puls | 165 | 430–437 | 200 | 926–943 | 1.038–1.055 |
| Bereit, Puls | 141–168 | 576–624 | 384 | 1.075–1.123 | 1.187–1.235 |
| Wird bereit, kein Puls | 165 | 646–653 | 416 | 1.142–1.159 | 1.254–1.271 |
| Wird bereit, Puls | 141–168 | 792–840 | 600 | 1.291–1.339 | 1.403–1.451 |
| Schon eingeschaltet, weiterhin nicht bereit | 141–168 | 484–515 | 275 | 776–807 | 888–919 |
| Einschalten in diesem Aufruf | 141–168 | 491–522 | 282 | 783–814 | 895–926 |

Die Spannweiten geben Minima und Maxima an. Bei allen Wegen gibt
es die [drei Timer0-Varianten](wait_zbound.md) mit zehn oder elf
Öffnungen. Von der ersten bis zu den beiden Stellen bei `0xec12`
und `0xec14` vergehen 63 bis 67 beziehungsweise 64 bis 68 eigene
Takte. Die zweite liegt bei 205 bis 236. Die ersten drei Stellen
und die letzten fünf liegen innerhalb ihrer Gruppe je einen eigenen
Takt auseinander.

## Welche Aufrufe die Tabelle umfasst

Die Queue ist belegt, ohne aktives Segment. Keine Direktfahrt,
kein Scan, Stopp oder Fehler, keine offene Restzeit des Schritttimers.
Die negative Korrektur ist eingeschaltet, das Ziel ungleich null,
Z referenziert und vor sowie nach einem Puls beweglich. Die
Warteschwelle ist 320, der Betrag des Rückstands vor dem Aufruf
322 oder 400. Auch nach einer Flanke bleibt der Rückstand über der
Schwelle und außerhalb der Bremsrechnung für die letzten 15 Schritte.
Weder der Zielwert noch die übrigen benutzten Eingaben ändern sich
im Aufruf durch fremde Dienste. Die Befehlswege setzen einen laufenden
CTC-Zähler, eine reguläre Gutschrift mit nichtnegativem Ergebnis,
freie Vergleichsflags bei den Prüfungen und keinen Zählerumlauf voraus.
Ein positiver Puls, ausgeschalteter Ausgleich oder eine gesperrte
Korrektur haben eigene Wege.

Bei `ready` ist Z von Anfang an bereit. Bei `wake` ist der Treiber
schon eingeschaltet, die Software übernimmt seine Bereitschaft an
`0x30d6a` und führt den fälligen Puls im selben Aufruf aus. Die
entsprechenden Wege ohne fälligen Puls heißen `readyWait` und
`wakeWait`. Im Versuch stehen die Masken für eingeschaltete und
bereite Motoren zu Beginn auf 12 und 12 bzw. 12 und 8. Bei einem
Rückstand von 322 bleibt zusätzlich das X-Bit in beiden Masken
gesetzt. Im zweiten Fall kosten die Prüfung der Beweglichkeit und die Übernahme nach
27 Einheiten der Firmware-Uhr `millis()` zusätzlich 216 Takte.
Das ist eine Ausführung der Softwarebedingung. Die tatsächliche
Einschaltdauer des Treibers wird hier nicht gemessen.

Bei 26 Einheiten bleibt die Z-Achse unbereit (`pending`). Ist sie
anfangs ausgeschaltet, setzt der Aufruf das Einschaltbit und den
Zeitstempel neu (`start`, anfangs beide Masken 8 oder 9). In beiden Fällen
fehlen alle drei Z-Proben vor der letzten TCNT1-Probe. Ein
Übergang zur Bereitschaft, ein Puls oder eine kürzere
Korrekturfrist im selben Aufruf sind dann ausgeschlossen.

## Woher die Unterschiede bei einem Puls kommen

Der alte TOP ist in den Ausführungen 1.000 oder 3.000. Die gespeicherte
Zeitbasis nach der Gutschrift sei B, die Sättigungsgrenze
M = 16.777.215. Die [Zeitrechnung](wait_cadence.md) unterscheidet
drei Wege für die Verschiebung h ab Beginn.

| Alter vor Gutschrift und Summe | h | Vorläufiger TOP 61.000 geschrieben bei |
|---|---:|---:|
| Alter kleiner als M, Summe höchstens M | 0 | 160 |
| Alter kleiner als M, Summe größer als M | +3 | 163 |
| Alter bereits M | −24 | 136 |

Genau M als Summe nimmt noch den gewöhnlichen Schreibweg. Die
separate Begrenzung bei `0x31164` kostet vier Takte, falls erst
die Summe aus B und der gelesenen Phase größer als M ist. Sie
fällt auch an, wenn B bereits M beträgt. Damit können zwei Aufrufe
mit gleichem B verschiedene Kosten haben.

Mit d = −2, 0 oder +2 für den Timer0-Test und w = 216 beim Übergang
zur Bereitschaft, sonst null, liegt die erste Z-Probe bei
**p = 290 + d + h + w**. Die weitere Stufenwahl kostet auf dem
Pulsweg gegenüber dem Richtungsneustart folgende zusätzlichen Takte.

| Gespeicherte Stufe und Alter an der ersten Z-Probe | Zusätzliche Takte | Verwendete Stufe |
|---|---:|---:|
| Richtungsneustart, Zustandsbyte 0 bis 15 | 0 | 15 |
| Negative Richtung, Zustandsbyte 128 bis 142, Alter unter 102.034 | 3 | Untere vier Bits |
| Negative Richtung ab 102.034 | 5 | 15 |

Die physische DIR-Leitung wird separat geprüft. Liegt PL1 noch
auf positiv, kommen **zwölf** Takte für den Wechsel auf negativ
hinzu. Der Versuch variiert DIR und Stufenbyte unabhängig, um
auch ungünstige Kombinationen abzudecken. Ihre gemeinsame
Vorgeschichte ist damit nicht nachgewiesen.

Sei S = p + 219 zuzüglich der Kosten für Stufe, Begrenzung des
Alters und physischen Richtungswechsel. Es gelten auf dem Pulsweg
folgende eigene Zeiten ab Auswahl.

| Stelle | Eigene Takte |
|---|---:|
| Beginn des SBI für die steigende Flanke bei `0x311e8` | S − 28 |
| Zeitstempel nach der Flanke bei `0x3121c` | S |
| Fünf Öffnungen nach dem Puls | S + 85 bis S + 89 |
| Fristprobe bei `0x31008` | S + 410 |
| Letzte Probe bei `0xe83c` | S + 588 |
| RETI beendet | S + 700 |

Die physische Uhr speichert den negativen gelesenen Zeitstempel.
Bis zur Fristprobe können höchstens die fünf nachfolgenden
Öffnungen weitere Dienste aufnehmen. Bei jeweils höchstens
423 Takten und vier Takten Reserve bleiben 410 + 5 × 423 + 4 =
2.529 Takte seit dem Zeitstempel. Das kleinste Intervall beträgt
6.002. Die Korrekturfrist bleibt in der Zukunft und größer als
3.000. Für die tatsächliche TOP-Wahl ist noch die Anhebung um
128 ab der letzten Probe zu berücksichtigen.

## Wiederholung

Mit aktiven Assertions und den [Referenzeingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` verwenden.

```sh
python3 -B -m unittest joint.wait_pulse_test
python3 -B joint/wait_pulse.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Je Bild sind es 2.688 vorbereitete Aufrufe. Bei bereits bereitem
Motor und beim Erreichen der Bereitschaft gibt es jeweils 900
Pulsfälle und 420 Wartefälle. Dazu kommen je 24 beim Einschalten
und vor Erreichen der Bereitschaft. Die Ausführungen umfassen
alle 31 dauerhaften Zustandsbytes an der Pulsschwelle, beide
DIR-Werte sowie gesonderte Proben bei Ruhegrenze, Sättigung und
TOP-Anhebung. Künstliche Zählerversätze am Eintritt und vor den
letzten fünf Öffnungen prüfen die Abtastungen getrennt. Die
[Tests](wait_pulse_test.py) prüfen unter anderem Sättigungsgrenzen,
Stufen, Zeitstempel und die Abstände der Öffnungen.

Die Berichte und 869 abgerufene Befehlsadressen stimmen über alle
vier Programme überein. SHA-256 der sortierten JSON-Zeile mit LF
ist `8f9d29bb4656f09f90516618aca9b3691f4a89604c28cc47f86851ce679f1d08`.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
