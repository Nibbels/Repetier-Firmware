# X44 · Timer1 bei der zweiten E-Buchung und bis X487

**X351 schaltet COMPA nach 544 bis 632 eigenen Takten frei.**
Danach verstreichen 79 bis 87 Takte bis zur ersten möglichen
Auswahl. Bis einschließlich RETI kostet der gesamte Timer1-Dienst
höchstens 2.137 eigene Takte, die folgenden bis X487 je 1.974.
Die Zeiten der eingeschobenen Dienste kommen hinzu.

## Gültigkeit

Der [Prüfer](wait_rxsecondx.py) setzt die [ersten 350 Schritte](wait_rxfirstx.md)
und die [E-Bedingungen](wait_rxfirste.md) für N15 auf Arduino #2995
fort. Der aktive Eintrag bleibt unverändert. Es gelten insbesondere
die neutrale Intervallskala, freie negative X-Bewegung, ausgeglichene
Z-Korrektur, kein Überfahrrest, keine Druck- oder Heizsperre, kein
Stopp, keine Pause, kein direkter Auftrag und kein Drain. Jeder
Eintritt hat `stepperWait = 0`. Das E-Intervall beträgt 36.
Timer1 sperrt sich selbst. Alle anderen Dienste kehren gemäß den
bisherigen Register- und Stackbedingungen zurück.

X350 hinterlässt E-Phase 2, Saldo +1 und unbekannte Richtung.
Die nächste Subtraktion von vier führt zum neuen Saldo +2 bei
`0x2d450`. Bei `0x2ee04` springt der Pfad zur Timerfreigabe.
Die Phase nach Schritt k beträgt nun 2.804 − 4 k und bleibt bis
X487 positiv. Der Vorhalt bleibt null. COMPA kann den Saldo
zwischenzeitlich auf eins oder null senken. Sämtliche Werte liegen
innerhalb der Reservierungsgrenze, auch wenn noch kein Puls erfolgt
ist. Die spätere E-Buchung bei X702 liegt außerhalb der Rechnung.

Für k von 351 bis 487 ist die Energie beim Eintritt k × 457.140.
Die verbleibende Schrittzahl übersteigt 489. Die ganzzahligen
Wurzeln r(k) steigen streng, ihre Summe r(k) + r(k+1) beträgt
mindestens 8.192. Damit ist der Tabellenweg ab `0x2ca5e` zwingend.
Der zum Anker addierte Abstand ist die aufgerundete Division von
32.000.000 durch diese Summe. Er sinkt von 1.263 auf 1.072.
Bei X488 würde die nächste Energie erstmals 14.939² übersteigen
und müsste begrenzt werden.

## Timer0A und erste Öffnung

Die Probe bei `0x2ee12` vergleicht den alten OCR0A-Wert mit
TCNT0 modulo 256. Die Ausführung ist bis nach dem Schreiben von
TIMSK0 bei `0x2ee72` gesperrt. `0x2d5bc` öffnet erneut, der nächste
Befehl ist noch geschützt. Die erste Auswahl liegt bei `0x2d5c0`.

| Messpunkt in X351 ab Auswahl | Ziel erhalten | Neues Ziel |
|---|---:|---:|
| Beginn IN, `sample` | 535–585 | 535–585 |
| Zählerwert gelesen, `read` | 536–586 | 536–586 |
| TIMSK0 fertig, `arm` | 544–594 | 582–632 |
| Erste Öffnung nach Freigabe | 623–681 | 661–719 |
| Beginn des X-Pulsbefehls | 667–725 | 705–763 |
| Beginn der Ankerlesung | 696–754 | 734–792 |

Bei alter Differenz d = 0 oder 1 bleiben das Ziel und Rest 36
erhalten. Bei größerer Differenz wird d = 37 programmiert und
der Rest aufgebraucht. Für die absolute Phase ab C erhält
`wait_rxfirste.flag` die tatsächliche Lesezeit einschließlich der
bis dahin eingeschobenen Dienste. Der verknüpfte Interpreter liest
bei IN **einen Takt nach Befehlsbeginn**. Bei Auswahl eines
COMPA-Dienstes berücksichtigt `wait_rxfirste.next_flag` diesen Takt
ebenfalls. Die Lesezeit liegt 110 Takte nach Auswahl beim Warten,
133 beim Richtungswechsel und 184 beim Puls. Endet IN auf einem
Timer-Tick, wird bereits der neue Zählerwert gelesen.

Bei d = 0 ist das Flag spätestens 64 Takte nach der Lesung gesetzt.
Die erste Öffnung folgt frühestens nach 8 + 79 = 87 Takten.
Damit ist der Wartedienst dort bereits fällig. Bei d = 1 kann das
Flag bis 128 Takte nach der Lesung brauchen. Bei d = 37 vergehen
mindestens 2.369 Takte bis zum Flag. Ob die Wandzeit im Timer1
dafür ausreicht, hängt von den eingeschobenen Diensten ab.

## Eigenzeiten bis zur Rückkehr

Der angeforderte TOP liegt bei der Ankerlesung plus dem berechneten
Abstand. Wie beim [Start](wait_rxfirstx.md) gelten die kurze Variante
unter 3.000 und die lange bis unter 65.280, jeweils mit der dortigen
Sicherungsanhebung und unter denselben Bedingungen für die Übernahme
des neuen TOP. Angaben je Zeile in der Reihenfolge **lang / kurz**.

| Messpunkt | X351 Ziel erhalten | X351 neu | X352 bis X487 |
|---|---:|---:|---:|
| Vorläufiger TOP fertig | 163 / 163 | 163 / 163 | 163 / 163 |
| Letzte Öffnung spätestens | 1.884 / 1.883 | 1.922 / 1.921 | 1.759 / 1.758 |
| TCNT1-Probe spätestens | 1.984 / 1.884 | 2.022 / 1.922 | 1.859 / 1.759 |
| OCR1A fertig | 1.998 / 1.898 | 2.036 / 1.936 | 1.873 / 1.773 |
| RETI fertig | 2.099 / 1.990 | 2.137 / 2.028 | 1.974 / 1.865 |
| Ab Freigabe bis RETI | 1.505 / 1.396 | 1.505 / 1.396 | entfällt |
| Ab Anker bis RETI | 1.345 / 1.236 | 1.345 / 1.236 | 1.345 / 1.236 |

Bei X352 bis X487 beginnt der X-Pulsbefehl nach 546 bis 600
eigenen Takten, der Anker nach 575 bis 629. Die Pfade erlauben
alle drei Ausgänge am Anfang des Timer1-Dienstes. COMPA kann schon
gesperrt sein, noch auf sein Flag warten oder bei `0xe7ba` eine
zusätzliche Öffnung erhalten. Der Prüfer zählt diese letzte
Gelegenheit zur Höchstzahl der Auswahlen, lässt sie bei der
Garantie für RX jedoch weg. Die Folgepfade haben damit 430 bis
718 Öffnungen auf dem langen und 429 bis 717 auf dem kurzen Weg.

Die 822 Ausführungsproben beginnen mit den berechneten Werten nach
X350. Sie kombinieren drei Eingangsfälle, zwei künstliche
TCNT1-Verschiebungen und alle 137 Schritte. Der Prüfer vergleicht
jede Timer1-Kante und ihre Kosten mit dem passenden der sechs
Graphen. Separate COMPA-Aufrufe prüfen die Zustandsübergänge.
Die eingesetzten Flagzustände und Verschiebungen sind Testeingaben.
Eine bestimmte Ankunftsfolge wird dadurch nicht vorausgesetzt.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxsecondx_test joint.wait_rxfirstx_test joint.wait_rxfirste_test
python3 -B joint/wait_rxsecondx.py "$W/source" "$W/2995.zip" "$W/Csrc" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`43e3cc5329fbf3c0a00f1dd6481036f323227788021e0489f86a10ed72bc0129`.
Die [Tests](wait_rxsecondx_test.py) prüfen auch den Phasengrenzfall
und unvollständige Graphen. Keine Hardwarefreigabe.
