# X44 · Doppelter Aufruf unter derselben Interruptsperre

Bei TX bis 84 und ohne zusätzliche Mindestfrist für die erste Auswahl
entfallen zwei weitere Paare. Das gilt im breiten Fall, bei fortgesetzter
Fahrt und in den jeweiligen Z15-Varianten. Bei TX bis 74 und in den
separaten Rechnungen mit Frühgrenzen von 1.450 und 2.531 Takten bleiben
die Zahlen unverändert.

| Alter Timer1 | Vordergrund | Erste Öffnung bisher | Geprüfte Grenze | Zusätzlich abgedeckte Phasen |
|---|---|---:|---:|---:|
| `0x31464` | `0x15686` | 171 | 169 | 10.196 |
| `0xe7f6` | `0x29b16` | 173 | 171 | 12 |

[solo_auto_joint.py](solo_auto_joint.py) prüft beide Wege ab CLI im
verknüpften RF2000-X44 aus #2995. Sie rufen über `0xd850` zweimal
unmittelbar nacheinander dieselbe Funktion bei `0x1ebce` auf. Der erste
Aufruf setzt den Wert 3 an `0x043c` auf 2. Alle anderen Werte bleiben
erhalten. Beim zweiten Vergleich scheidet der Wert 3 für alle 256
Anfangswerte aus. Die Verzweigung bei `0x1ebf2` kostet daher zwei Takte
weniger als der längste isoliert betrachtete Weg. Der Prüfer verfolgt
auch die kürzeren Zweige ohne Doppelaufruf und zählt den Befehl nach
dem äußeren Wiederherstellen von SREG mit. Die innere Wiederherstellung
übernimmt das bereits gelöschte I-Bit. Die sechs späteren
Vordergrundgrenzen bleiben unangetastet.

Bei `0xe7f6` greifen außerdem die [gemeinsamen Timer1-Grenzen](solo_tx_reentry_clock.md).
Bis zur ersten Auswahl schreibt keiner der beiden Vordergrundwege die
Restzeit oder den Timer um. Ein neuer regulärer Eintritt mit Restzeit
null kann nur bei einer alten Rückkehr bis 501 Takte oder mit einem
Vergleichswert ab `0xff00` folgen. Im zweiten Fall entfällt der erneute
Vergleich vor `0xe796`. Die gemeinsame Grenze spart zwei Takte gegenüber
505 plus dem vollen neuen Eintritt. Dies gilt nur für den neuen
Null-Eintritt ohne vorangehende Auswahl im Vordergrund. Bei positiver
Restzeit und nach einer Auswahl bleiben sämtliche bisherigen Möglichkeiten
erhalten. Bei `0x31464` genügt die erste Vordergrundgrenze allein.

Der Prüfpunkt übernimmt die geprüften Masken des regulären X44-Modells
mit den ursprünglichen Rückkehrkosten. `prepare(root,archive)` kontrolliert
die Archivbindung, die vollständigen lokalen Wege und sechs veränderte
Operanden. `refine(proof,case)` schneidet die neuen Masken mit den alten.
Bei der Kontrolle aller 24 Varianten erzeugte ein zweiter Durchgang keine
weitere Änderung. Die isolierten Tests laufen mit
`python3 -B solo_auto_joint_test.py`. Alle bisherigen Annahmen zu Stack,
Registern, Objekten, Timerbetrieb und zur ersten RX-Lücke gelten weiter.
`releaseProof=False`.
