# X44 · Timer1 vor dem Sichern von SREG für Advance

Der [Prüfer](timer_phase.py) schließt nach der [ersten Timerprüfung](timer.md)
das Paar `0xec26 × 0x2715a` für alle 10.196 gemeinsamen Phasen. Der Gewinn
beträgt zwei Takte auf dem bislang offenen Weg. Die erste Lesung ist
spätestens bei **1.279 Takten** und damit vor der strikten Grenze 1.280.
Das gilt bei TX bis 84 sowohl im breiten Fall als auch bei fortgesetzter
Fahrt. Beide Ergebnisse überlappen sich. Für Z15 bleibt die bisherige
Rechnung bestehen.

## Wie alt kann der auslösende Vergleich sein?

Unmittelbar vor `0x2715a` stehen die beiden PUSH bei `0x27156` und
`0x27158`. Sie ändern keine Freigabe. Bereits vor dem zweiten PUSH
konnte der Prozessor einen Interrupt auswählen. Timer1 hat den höchsten
Vorrang. War er schon fällig, hat dieser frühere Eintritt das Flag
quittiert. Andernfalls muss der auslösende Vergleich neu hinzugekommen
sein. Nach RETI läuft mindestens der unterbrochene Befehl. Zwischen
beiden Auswahlen liegt daher höchstens ein vollständiger Dienst mit
seinen verschachtelten Aufrufen.

Für den längsten möglichen Vorgänger, einen vollständigen Timer1, genügt
ein Horizont von 60.000 Takten. Die folgende Rechnung nimmt jeden
innerhalb des Horizonts begonnenen Dienst mit voller Laufzeit auf.
Der erste Überlauf des Horizonts wäre schon mit diesen Kosten abgedeckt.

| Arbeit | Anzahl und Kosten | Takte |
|---|---:|---:|
| Timer1 selbst laut `task0032/irq-cpu.json` aus #2995 | 12.925 + 10 | 12.935 |
| COMPA | 34 × 262 | 8.908 |
| COMPB | 16 × 855 + 1.567 | 15.247 |
| Überlauf | 5 × 87 | 435 |
| RX | 191 × 82 | 15.662 |
| TX | 64 × 84 | 5.376 |
| Timer3 | 2 × 111 | 222 |
| Summe | | 58.785 |

- COMPA hat bei festem Intervall 36 nach einem Puls oder einer
  Richtungsänderung mindestens [2.321 Takte bis zum nächsten Flag](../advance/spacing.md).
  Dieselbe Grenze gilt nach einem abgezogenen Rest von mindestens 36.
  Ein kürzerer Rest wird vollständig verbraucht. Im Timer1-Graphen
  liegen höchstens drei Freigaben bei `0x2ee72` auf einem Weg. Je
  Abschnitt sind der erste Dienst und ein möglicher Nachfolger nach
  einem kurzen Rest frei. Hinzu kommen höchstens ⌊60.000 / 2.300⌋.
  Der [Gegentest](timer_phase_test.py) erlaubt je Abschnitt noch einen
  weiteren Dienst und bleibt mit 59.833 Takten unter dem Horizont.
- COMPB erhöht OCR0B einmal je Dienst um 64 Zählerschritte. Die
  Gleichheit für Dienst j ab dem zweiten kann zum Ziel vor oder nach
  der letzten Erhöhung gehören. Damit liegen zwischen der zweiten und
  der letzten von N Gleichheiten mindestens N − 3 Erhöhungen zu je
  4.096 Takten. Schon drei frei gezählte Dienste reichen einschließlich
  eines vorhandenen Flags. Bei höchstens 17 Diensten wird der anfangs
  beliebige ADC-Zähler höchstens einmal bei 32 zurückgesetzt. Ausgelassene
  Proben können den Abstand nur verlängern.
- Für den Überlauf zählen zwei Dienste zusätzlich zum Raster von 16.384.
  Für RX reichen bei 8N1 mit UBRR 3 im Normalbetrieb schon fünf der
  acht Datenbits für 320 Takte je Byte. Vier begonnene oder bereits
  gepufferte Bytes kommen hinzu. Ohne Vordergrund kann TX höchstens 63
  Ringplätze übertragen und einmal den leeren Ring feststellen. Timer3
  wird abgeschaltet und bis zur Rückkehr nicht neu aktiviert.

Damit vergehen bis zum Schreiben von 61.000 bei `0xe792` höchstens
4 + 60.000 + 2 + 10 + 390 = **60.406 Takte**. Darin enthalten sind
die Unsicherheit am Flag, der wiederaufgenommene PUSH und der Eintritt
in den bei TX unterbrochenen Timer1. Das vorläufige Zählerziel ist beim
Schreiben noch erreichbar.

## Warum der nächste Eintritt kürzer wird

Für den verbleibenden Weg kostet das alte Warten ab `0xec26` höchstens
625 Takte. Genau ein Dienst liegt zwischen seiner Rückkehr und dem
nächsten Timer1. Bis 84 + 626 = 710 können von den konkurrierenden
Diensten nur COMPA oder RX gewählt werden. COMPB und der Überlauf
werden in den betrachteten Phasen frühestens bei 1.532 sichtbar.

Bei 623 bis 625 alten Takten sind laut [Warteprüfung](../solo_auto_reentry.md)
der Weg über `0x31090` und das freie Vergleichsflag zwingend.
Seit `0xec26` kann der Zähler weder unbemerkt überlaufen noch durch
einen Vergleich zurückgesetzt worden sein. Das letzte Lesen liegt
113 Takte vor RETI. Selbst mit zwei Takten Unsicherheit beträgt der
Zählerstand mindestens 623 − 113 − 2 = 508. Mit der Zugabe 128 gilt
TOP ≥ 636.

Vom auslösenden Vergleich bis zum Test im nächsten Timer1 vergehen
höchstens 107 + 231 + 204 − 13 = 529 Takte. Damit entfällt der
Zuschlag von zwei Takten für ein weiteres Flag. Bei vollen 625 alten
Takten entfallen außerdem die drei [Sättigungstakte](../solo_tx_reentry_clock.md).
Ab dem neuen Eintritt kann statt 625 der Wert
`max(622, 624 − 2, 625 − 5) = 622` eingesetzt werden. Die frühere
Rechnung hatte bereits einen Takt eingespart. Die erste Auswahl und
der Beginn des neuen Timer1 behalten ihre bisherigen Fristen.

## Wiederholung und Geltungsbereich

Die [bisherigen Voraussetzungen](../solo_tx_prices.md) für Takt, Flags,
Register, Objekte und Intervall 36 sowie die Laufzeitgrenze aus #2995
mit höchstens einem abgeschlossenen Bewegungsschritt je Timer1 gelten
weiter. Der Prüfer untersucht den unveränderten Arduino-Build. Die
Aussage endet an der ersten Empfangslücke. `releaseProof=False`.

Im Verzeichnis `research/task0032-ports` mit der bisherigen
[Prüfumgebung](../solo_auto.md) und dem verifizierten RX-Zwischenstand
ausführen.

```sh
python3 -B -m unittest joint.timer_test joint.timer_phase_test
python3 -B joint/timer_phase.py "$W/source" "$W/observer" "$W/2995.zip" "$W"/cache/*.rx
```
