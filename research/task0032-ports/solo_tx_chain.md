# Solo X44 · Timer1-Aufrufe bis zur ersten Empfangslücke

**Die 1.626 offenen Adresspaare der [bisherigen Prüfung](solo_tx_spacing.md) sinken auf 1.087.** Dafür gelten weiterhin die Bedingungen der dortigen Variante `pending`, die belegte Queue beim geschützten Test und dieselben 10.196 Timerphasen. Der [Prüfer](solo_tx_chain.py) hält die Reihenfolge der Timer1-Aufrufe über die RX-Folge hinweg fest. Die [kürzeren Vektorzeiten](solo_tx_prices.md) sind in diesem Vergleich noch nicht angesetzt.

## Gemeinsamer Verlauf

Bisher durfte die erste Auswahl in einem neuen Timer1 liegen, während die Zeit der zweiten Auswahl aus einem Verlauf ohne diesen Aufruf stammen konnte. Der neue Prüfer setzt für jede mögliche Rückkehr nach j garantierten Auswahlen die folgenden Teile zusammen.

1. Für die ersten j Auswahlen im alten Timer1 gelten die alten Schranken. Keine dieser Auswahlen liegt später als die zugehörige Rückkehrzeit abzüglich der fünf Takte für RETI.
2. Nach RETI verbraucht eine Auswahl im Vordergrund höchstens einen weiteren offenen Befehl und die angrenzenden Sperren. Ein neuer Timer1 kann diese Auswahl übernehmen. Seine erste Öffnung enthält dann bereits die Zeit des wiederaufgenommenen Vordergrundbefehls bis zum Eintritt. Der Prüfer zählt die kumulierten Vordergrundzeiten nur einmal.
3. Der neue Timer1 kann bis zur letzten betrachteten Auswahl aktiv bleiben oder vorher zurückkehren. Nach der Rückkehr folgen wieder dieselben Alternativen. Ohne dazwischenliegende Auswahl im Vordergrund bleibt die [Abstandsprüfung](solo_tx_spacing.md#mindestabstand-und-weitere-aufrufe) von 13 Takten für reguläre Eintritte erhalten. Der Pfad mit gespeicherter Restzeit darf sofort beginnen. Er bietet vor seiner Rückkehr mindestens sieben Öffnungen.

Die Auswertung entfernt eine Zeitfolge nur dann, wenn eine andere in jeder Spalte mindestens ebenso viele Takte ansetzt. In der RX-Rechnung können spätere Auswahlen nur weitere Konkurrenz und längere Rückstände zulassen. Jede verbleibende Zeitfolge durchläuft die [beiden Prüfungen der Empfangsreihenfolgen](solo_tx_grid.py). Die erste nachweisliche Lücke beendet diese Folge. Für eine spätere Ankunft gelten eigene Bedingungen.

## Restzeit beim Eintritt

Die zweite Stufe trennt den regulären Eintritt mit Restzeit null von der [gespeicherten Wartezeit](solo_tx_spacing.md#wenn-der-vorherige-vergleich-bereits-erkannt-wurde). Die unverändert geprüften Register r12 bis r15 bestimmen beide Vergleiche bei 0xe716 und 0xe7c4. Bei Restzeit null führt der erste nach 0xe780 und der zweite nach 0xe7c6. Die ersten drei Auswahlen kosten dann höchstens 172, 173 und 174 Takte. Für die positive Wartezeit bleiben die sieben bisherigen Grenzen bis 227 Takte erhalten. Die Wartezeit muss dafür nicht vorab bekannt sein.

| Berechnung | Offen bei 10.196 Phasen | Davon DMS | Offen bei 6.200 Phasen | Davon DMS |
|---|---:|---:|---:|---:|
| Unabhängige Obergrenzen je Auswahl | 1.626 | 197 | 830 | 98 |
| Gleiche Reihenfolge der Aufrufe | 1.171 | 157 | 655 | 90 |
| Zusätzlich getrennter Restzeittest | 1.087 | 156 | 655 | 90 |

Die 6.200 Phasen halten B und Überlauf bis Takt 2.531 aus der Auswahl heraus. Die Tabelle zählt Adresspaare mit mindestens einer offenen Phase. Es gelten weiterhin 84 Takte für TX, 86 für RX, 33 bis zur UDR-Lesung und 236 für A. Mit aktiven Assertions und denselben drei Argumenten wie [solo_tx_grid.py](solo_tx_grid.py) ausführen. `releaseProof=False`.
