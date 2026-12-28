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

## Wenn der vorherige Vergleich bereits erkannt wurde

Die zusätzliche Ausgabe `pending` erlaubt auch einen Timer1 weniger als 13 Takte nach RETI. Ein so früher Aufruf setzt hier voraus, dass das Flag des früheren TOP spätestens beim zweiten Test nach dem Umschreiben sichtbar ist. Die Addition zum Zählerstand darf weiterhin nicht überlaufen. Außerdem darf der nominale TOP nicht 0xffffffff sein und kein anderer Vorgang darf die gespeicherte Restzeit bis zum erneuten Lesen verwerfen. Ein erst nach dem zweiten Test sichtbar werdendes altes Flag, andere Timerbesitzer und ein zwischenzeitlicher Queue-Abbruch gehören zur weiteren Prüfung.

Bei gesetztem OCF1A überspringen 0xe862 und 0xe920 den jeweiligen Sprung. Die anschließende Subtraktion von 0xffffffff addiert eins zum noch in r12 bis r15 stehenden Sollwert. Beide Wege schreiben das Ergebnis ab 0xe92e. Die einzige direkte Schreibstelle außerhalb von Timer1 ist die Löschung bei 0x2741c im Zuge von `discardQueuedMoves`. Es gelten die bisherigen Objekt-, Register- und Stackbedingungen.

Der nächste Timer1 lädt den Wert ab 0xe6fe. Bei den regulären Betriebsbedingungen ohne Stopp, Direktfahrt oder Pause bleibt er ungleich null. Der Prüfer verfolgt beide Tests bei 0xe716 und 0xe7c4 und prüft auf allen 144 Zuständen bis 0xe7d2 die Register und die Öffnungen. Die ersten drei Auswahlen kosten einschließlich Eintritt höchstens 204, 205 und 206 Takte. Noch vor der Z-Korrektur folgen vier weitere bis Takt 224, 225, 226 und 227. Die mögliche zusätzliche E-Auswahl bei 0xe7ba wird für diese Mindestzahl nicht benötigt.

Ein solcher früher Aufruf erreicht vor der siebten Auswahl kein RETI. Daher gilt der Abstand von 13 Takten weiterhin für jeden **vollständig zurückgekehrten** neuen Timer1 im betrachteten Präfix. Der letzte, noch aktive Aufruf darf jederzeit beginnen, wenn dafür die sieben Preise des Restzeitpfads gelten. Der Prüfer kontrolliert für alle 5.094 Vordergrundkurven und alle sieben Längen, dass die neuen Preise zwischen beiden bisherigen Rechnungen liegen.

| B und Überlauf frühestens ab Takt | Phasen | Zeitlich offen | Mit möglichem Warten auf Ausgänge | Mit allen sechs Aufrufstellen |
|---:|---:|---:|---:|---:|
| 1.532 | 10.196 | 1.626 | 1.870 | 2.860 |
| 1.600 | 9.924 | 1.490 | 1.738 | 2.742 |
| 1.720 | 9.444 | 1.343 | 1.600 | 2.623 |
| 1.800 | 9.124 | 1.199 | 1.460 | 2.491 |
| 1.900 | 8.724 | 1.095 | 1.356 | 2.392 |
| 2.200 | 7.524 | 1.047 | 1.308 | 2.352 |
| 2.531 | 6.200 | 830 | 1.092 | 2.137 |

Am oberen Rand der geprüften Phasenmenge bleiben dieselben 1.626 Adresspaare wie mit durchgehendem Abstand. Die strengere Zeitbedingung von 2.531 Takten hält B und Überlauf aus dem gesamten Fenster heraus. Dort verbleiben jetzt 830 statt 781 Paare.

## Eingrenzung auf 319 Vordergrundadressen

Für die 10.196 Phasen ab 1.532 Takten genügt bei belegter Queue und unter den Bedingungen von `pending` eine einzige Reihe von Vordergrundkosten. Die Grenzen beziehen sich auf die **kumulierte** eigene Laufzeit F ab der unterbrochenen Vordergrundadresse, einschließlich der angrenzenden gesperrten Abschnitte.

| Offene Befehle | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| F höchstens in Takten | 12 | 73 | 185 | 186 | 870 | 872 | 874 |
| Erste Überschreitung an so vielen Adressen | 159 | 64 | 47 | 49 | 0 | 0 | 0 |
| Gegenprobe mit einem Takt mehr scheitert unter anderem bei | 0xe7a8 | 0xec26 | 0xec24 | 0xec26 | – | – | – |

Für die letzten drei Werte genügen bereits die globalen Maxima. Der Prüfer testet die gesamte obere Reihe gegen alle 56 TX-Stellen mit möglicher Rückkehr. Kleinere Vordergrundkosten können nur weniger Eintritte zulassen oder deren Gesamtkosten senken. Für die anderen 2.605 Stellen ist die Rückkehr im Fenster ausgeschlossen.

**84.196 von 84.515 Vordergrundadressen** halten die Reihe ein. Für alle übrigen 319 ist bei 0xec26 tatsächlich mindestens eine der 10.196 Phasen in der Einzelrechnung offen. Somit betreffen die 1.626 offenen Paare genau diese 319 Vordergrundadressen und 16 TX-Stellen. Die vier Gegenproben betreffen die gemeinsame Schranke, nicht zwingend einzelne physisch ausführbare Wege. Mögliche E-Neufreigaben im Vordergrund bleiben separat zu zählen.

## Vordergrund bei der Kraftmessung

[solo_tx_sites.py](solo_tx_sites.py) ordnet die 1.626 und 830 Paare nach der Rückkehradresse im Hauptprogramm. Die Argumente entsprechen dem obigen Prüfer. Die Auswertung berechnet die Zeit für jede der übrigen 319 Adressen getrennt an allen 56 TX-Stellen neu. Sie verwendet den Bereich von `Commands::serviceStrainGauge()` aus der Symboltabelle des verknüpften X44 und verwirft keine Adresse aufgrund eines Funktionsnamens.

31 dieser Adressen liegen in der Kraftmessung. Auf sie entfallen 197 offene Paare für die 10.196 Phasen, davon 98 auch für die 6.200 Phasen ohne B und Überlauf im Fenster. Die Ausgabe nennt je Adresse beide Anzahlen und die ersten vier Vordergrundzeiten. Für die vier größten Posten ergibt sich folgende Zuordnung.

| Vordergrund | Paare bei 10.196 Phasen | Davon auch bei 6.200 | F(1) höchstens |
|---|---:|---:|---:|
| 0x93aa | 14 | 12 | 453 |
| 0x9d1e | 13 | 10 | 244 |
| 0x91e0 | 12 | 11 | 341 |
| 0x92aa | 12 | 11 | 352 |

Alle vier Adressen stehen vor der Ausführung eines CLI. Hier ist als Nächstes zu prüfen, welche Zweige der SenseOffset-Verarbeitung bei gleichzeitiger Queue-Fahrt überhaupt zusammen erreichbar sind. Der Name der umgebenden Funktion allein belegt weder einen langen tatsächlichen Ausführungspfad noch ein Problem des Sensors.
