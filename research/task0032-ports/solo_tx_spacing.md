# Solo X44 · Mehrere Timer1 während des Empfangs

**Mit regulärem Vergleich bleiben bei 10.196 gemeinsamen Phasen 1.626 Adresspaare zeitlich offen.** Die Beschränkung auf [höchstens einen weiteren Timer1](solo_tx_fresh.md) entfällt. Der [Prüfer](solo_tx_spacing.py) berechnet zum Vergleich auch den Fall ohne Mindestabstand. Die sonstigen Eintrittsbedingungen gelten weiter. Insbesondere muss jeder neue Timer1 zur geprüften Klasse gehören.

## Zeitpunkt der alten Rückkehr

Für die 56 TX-Stellen mit möglicher Rückkehr ermittelt der Prüfer die längste eigene Laufzeit bis einschließlich RETI für jede mögliche Zahl j vorangehender Auswahlen. Die Pfade behalten ihre Aufrufkontexte, die nachgewiesenen Verzweigungen und die Trennung der Z-Wiederholung. Beispielsweise ergeben sich folgende Takte ab der Rückkehr aus TX.

| Adresse | j = 0 | j = 1 | j = 2 |
|---|---:|---:|---:|
| 0xe7a8 | 441 | 568 | 570 |
| 0xec26 | 649 | – | – |
| 0x28454 | 562 | – | – |
| 0x2d216 | 393 | – | – |

Für eine Auswahl nach RETI kommen nur die Kosten der jeweils noch fehlenden Auswahlen hinzu. Für eine Auswahl im alten Timer1 gilt weiterhin die [frühere obere Schranke](solo_tx_retire.md). Als Gegenprobe setzt der Prüfer an jeder Rückkehr die frühere Fortsetzung wieder ein. Keine dieser Summen darf die bisherige Schranke überschreiten.

## Mindestabstand und weitere Aufrufe

Die vorher geprüfte Laufzeit vom Lesen von TCNT1 bis einschließlich RETI beträgt höchstens 115 Takte. Für alle betrachteten Rückwege kontrolliert der Prüfer die beiden Schreibstellen. Die längere Folge bei 0xe83c bildet das vorzeichenlose Maximum aus angefordertem TOP und TCNT1 + 128, die kürzere bei 0xe8fa verwendet TCNT1 + 160. Wenn die Addition nicht überläuft und auch beim Umprogrammieren kein älterer Vergleich ansteht oder nachwirkt, kann der nächste Timer1 frühestens 13 Takte nach RETI zum Zuge kommen. Das gilt bei regulärem CTC-Takt ohne fremden Zugriff auf den Timer. Die erste Ergebnisspalte unten verzichtet auf diesen Abstand.

Jeder vollständig zurückgekehrte neue Timer1 hat mindestens drei garantierte Öffnungen verbraucht. Vor der siebten Auswahl können daher höchstens zwei vollständige Aufrufe und ein noch laufender hinzukommen. Der Prüfer zählt die Auswahlen in jedem dieser Aufrufe einzeln. Für f Auswahlen im Vordergrund und e neue Timer1-Eintritte kostet der Vordergrund höchstens F(f + e). Jeder Eintritt darf eine zusätzliche Öffnung beanspruchen. Der letzte Schritt ist entweder eine Auswahl im Vordergrund oder die letzte betrachtete Öffnung des noch laufenden Timer1.

Vor jedem Eintritt ohne dazwischenliegende Auswahl im Vordergrund müssen mindestens 13 Takte allein im Vordergrund vergangen sein. Diese Abschnitte überlappen sich nicht. Deshalb müssen mindestens e − ⌊F(f + e) / 13⌋ Auswahlen vor den Eintritten im Vordergrund liegen. Bei F(1) < 13 liegt vor dem ersten Eintritt mindestens eine. Eine abschließende Auswahl im Vordergrund zählt dafür nicht. Auch mit mehreren Aufrufen bleiben höchstens sieben offene Vordergrundbefehle und die bisherige Prüfung möglicher E-Freigaben ausreichend.

## Noch nicht für alle jeweiligen Phasen nachgewiesene Paare

| B und Überlauf frühestens ab Takt | Phasen | Ohne Abstandsbedingung | Mit 13 Takten | Dazu mögliches Warten auf Ausgänge | Stattdessen alle sechs Freigabestellen möglich |
|---:|---:|---:|---:|---:|---:|
| 1.532 | 10.196 | 254.904 | 1.626 | 1.870 | 2.860 |
| 1.600 | 9.924 | 254.848 | 1.422 | 1.670 | 2.674 |
| 1.720 | 9.444 | 254.770 | 1.245 | 1.502 | 2.525 |
| 1.800 | 9.124 | 86.181 | 1.134 | 1.395 | 2.426 |
| 1.900 | 8.724 | 86.001 | 1.023 | 1.284 | 2.320 |
| 2.200 | 7.524 | 85.952 | 975 | 1.236 | 2.280 |
| 2.531 | 6.200 | 85.142 | 781 | 1.043 | 2.088 |

Die beiden Zeitspalten setzen die belegte Queue beim geschützten Test voraus. Die beiden letzten Spalten sind Vereinigungen mit der 13-Takte-Spalte. Bei 1.532 Takten verteilen sich die 1.626 offenen Paare auf 16 TX-Adressen. Davon entfallen 319 auf 0xec26, 232 auf 0xe7a8, 207 auf 0x2d216 und 198 auf 0x28454. Die Tabelle zählt Kombinationen aus Rückkehradressen, keine gemessenen Ereignisse.

Mit den drei Eingaben von [solo_tx_grid.py](solo_tx_grid.py) und aktiven Assertions ausführen. Die Ausgabe nennt nach Mindestabstand, Phasengrenze und Phasenzahl die Zeitfälle, dann alle sechs möglichen Aufrufstellen, dann nur die Wartestelle. Keine Aussage über die reale Verteilung der Ankünfte, andere Betriebsarten oder den Empfang nach einer Lücke. `releaseProof=False`.
