# X44 · Aufgeteilte Wartezeit und Restzeit null

Die [neue Prüfung](zpath_split.py) schließt zusammen mit der
[verlängerten RX-Prüfung](rx_tail.md) zwei weitere Paare des
unveränderten Arduino-Bildes #2995. Bei TX bis 84 und ohne zusätzliche
COMPA-Frist gelten die folgenden Zahlen für das breite Modell und bei
fortgesetzter Fahrt, jeweils mit und ohne Z15.

| Paar | Phasen im Nachlauf | Nach längerer RX-Prüfung | Mit Prüfung der Aufteilung |
|---|---:|---:|---:|
| `0xe7f4 × 0x93a8` | 76 | 12 | 0 |
| `0xe7f6 × 0x92a6` | 66 | 16 | 0 |

Bei TX bis 74 waren beide Paare bereits durch die längere RX-Prüfung
abgedeckt. Es gelten weiterhin die Bedingungen des
[Nachlaufs](verification.md) bis zur ersten Empfangslücke.
`releaseProof=False`.

## Wann die 61.000 erreichbar sind

Der [vorherige Dienst](timer_phase.md) kostet höchstens 60.000 Takte.
Vor `0x92a6` steht ein überspringender Test. Auch drei der vier Wege
nach `0x93a8` haben eine unmittelbar vorangehende Auswahl. Der vierte
Weg führt über die Wiederherstellung von SREG bei `0x9ddc`. Falls die
Auswahl noch über den folgenden Sprung hinaus verzögert wird, genügt
die letzte Auswahl vor der Sperre. Der ganze Abschnitt ab dem IN bei
`0x9d1c` bis vor `0x93a8` einschließlich aller Aufrufe benötigt höchstens
245 eigene Takte. Für beide Adressen wird die längere Zeit verwendet.

Damit ist der Zähler beim Schreiben von 61.000 bei `0xe792` höchstens
4 + 60.000 + 245 + 5 + 10 + 390 = **60.654**. Die Rechnung umfasst die
Unsicherheit am Flag, einen weiteren Befehl sowie den Eintritt und die
eigene Arbeit bis zur vorläufigen Wahl von TOP. Vergleich und Rücksetzung
bleiben wirksam. Die letzte Zählerprobe bei `0xe83c` vor der endgültigen
Wahl von TOP kann daher selbst mit zwei Takten Zuschlag höchstens 61.002
liefern.

## Warum vier Takte entfallen

Die beiden Timer1-Stellen setzen eine positive Restzeit voraus. Die
Subtraktion bei `0xe7f8` vermindert sie um eins. Ab 65.280 Takten
Sollwert wird die Anforderung aufgeteilt. Die vorläufigen 32.768
können durch die Z-Korrektur nur kleiner werden. Die anschließende
Maximalwahl mit dem Zählerstand plus 128 ergibt höchstens 61.130.
Das reicht für keinen aufgeteilten Sollwert.

Bei freiem Flag am zweiten Test bleibt damit nach der Subtraktion des
geschriebenen TOP eine positive Restzeit. Bei gesetztem Flag stellt die
Addition von eins die ursprünglich positive Restzeit wieder her. Kein
Überlauf ist möglich. Der Prüfer verfolgt beide Vordergrundeinstiege
einschließlich der Unteraufrufe bis zum Rücksprung bei `0x98b6`. Der
längere Weg umfasst 497 eigene Takte. Die Restzeit und die relevanten
Timerregister bleiben erhalten. Nach der Wiederherstellung von SREG bei
`0x9884` folgen noch 18 POP. Die hier benötigten zwei oder drei
Auswahlen vor dem nächsten Timer1 liegen in diesem geprüften Abschnitt
oder noch im alten Timer1.

Bei Restzeit null muss der alte Aufruf daher ohne Aufteilung beendet
worden sein. Die [Rückwegprüfung](../solo_tx_reentry_clock.md) liefert
ab `0xe7f6` höchstens 501 statt 505 Takte. Beim vorangehenden NOP kommt
jeweils ein Takt hinzu. Erst ab dem Eintritt des neuen Timer1 mit
Restzeit null werden vier Takte abgezogen. Der Auswahlzeitpunkt selbst
und der frühere Verlauf bleiben unverändert.

## Wiederholung

`zpath_split.linked(g,start,ins,irq,archive=archive)` liefert die
beiden eigenen Zeiten `(245,497)`. Der Gesamtprüfer verwendet anschließend
`zpath_split.Proof(caps)` wie bei der [vierten Öffnung](zpath_four.md).
Die [Tests](zpath_split_test.py) öffnen alle 10.196 gemeinsamen Phasen
beider Paare neu und vergleichen die Präfixsuche mit allen 210
Reihenfolgen. Auch die Kosten aller unveränderten Auswahlen und die
Zählergrenze werden geprüft.

```sh
python3 -B joint/zpath_split.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.zpath_split_test
```
