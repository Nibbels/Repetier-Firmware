# Solo X44 · Variable Gruppen und die letzten Befehle vor X

**Auch frei wechselnde Gruppenbreiten und eine unabhängige Profilrechnung erreichen unter den folgenden Bedingungen kein lückenloses Raster von 1.072 Takten.** Für die 10.190 X-Abstände im mittleren Abschnitt der [80-mm-Gerade mit E](solo_group_long.md) bei F5880 sind mindestens **10.924.502 Takte** nötig. Das sind mindestens 822 Takte oder 51,375 µs über der Rasterzeit. Das ist eine Untergrenze der Abweichung. Wie nahe eine reale Variante dem Ziel kommt, bleibt offen.

## Geltungsbereich

Jeder einzelne Abstand von X[1000] bis X[11190] dauert mindestens 1.072 CPU-Takte. Ein späterer Schritt kann einen Rückstand daher nicht aufholen. Die [Rechnung für feste Gruppen](solo_cadence_joint.md) enthält mehrere Mindestkosten für die Aufrufe und die Profilrechnung. Hier darf diese gesamte übrige Arbeit entfallen. Zahl, Länge und Wechsel der Gruppen sowie der Zeitpunkt der Neuberechnung bleiben frei.

Es gelten folgende Bedingungen aus dem [Timer0-Modell](solo_steady_timer0.md).

- Timer1 bleibt während der Ausgabe gegen sich selbst gesperrt. Nur Timer1 erzeugt X, jeweils mit drei aufeinanderfolgenden, für Interrupts offenen Befehlen einschließlich STEP wie in #2995. Diese Bedingung muss **vor jedem einzelnen X** erhalten bleiben, auch innerhalb einer Gruppe.
- Timer0 läuft mit Vorteiler 64. COMPB (B, Vektor 22) bleibt freigegeben, jedes Flag im 4.096er-Raster führt zu einem Dienst, die Fortschaltung erfolgt rechtzeitig. Die Vektoren, ihre Prioritäten und die durchgehende Interruptsperre der anderen Dienste bleiben erhalten.
- COMPA (A, Vektor 21) trifft auf die ausgerichtete positive E-Richtung ohne Sperre oder Wechsel. A gibt einen Puls mit Intervall 36 aus oder schaltet bei leerem Auftrag ab. Der warme ADC läuft mit Vorteiler 128, gültigem Zähler und ohne fremde Eingriffe. Start, Stopp, Fehler und Eigentümerwechsel liegen außerhalb der Rechnung.

Damit betrifft die Aussage auch eine neue Gruppierung, die diese Eigenschaften bewahrt. Für einen geänderten Zugang zu Interrupts vor STEP, abweichende Timer0-Arbeit oder kürzere X-Abstände ist eine eigene Prüfung erforderlich. Die Schranken für feste Breiten und diese Schranke dürfen nicht addiert werden.

## Warum B vor X gewinnen muss

Der [Prüfer](solo_cadence_tail.py) zählt im verknüpften AVR-Graphen alle Vorgänger bis zwei Befehle vor den beiden X-Schreiborten. Auf allen neun Wegen sind die drei Grenzen offen, einschließlich der Prüfung auf verzögerte Freigaben. Acht Folgen kosten fünf Takte, eine vier. Die drei Befehle ändern keine Interruptmaske.

Steht B schon vor der ersten dieser Grenzen an, muss B vor X laufen. Selbst wenn die erste Grenze wegen des Pflichtbefehls nach RETI entfällt, bleiben zwei. Nur A hat innerhalb dieses Timer1-Abschnitts Vorrang vor B. Gewinnt A, wird nach RETI ein unterbrochener Befehl ausgeführt. Danach kann B an der letzten Grenze gewinnen. Ein zweites A ist ausgeschlossen. Nach Abschaltung aktiviert keiner der drei Befehle den Vergleich. Nach einem Puls liegt das neue Ziel 37 Timer0-Ticks weiter. Schon 36 × 64 Takte reichen weit über diesen Abschnitt hinaus.

Wird B erst bei oder nach der ersten Auswahl sichtbar und kommt X noch vor B, passen höchstens folgende Zeiten zwischen Flag und X.

| Beitrag | Höchstens Takte |
|---|---:|
| Rest des bereits ausgewählten, niedriger priorisierten Dienstes einschließlich des vorsorglich mitgerechneten Vektors 32 | 111 |
| Ein A, Puls oder Abschaltung | 231 |
| Die drei Befehle einschließlich STEP | 5 |
| Summe | 347 |

Ein schon laufendes A ist dabei das eine A. Sobald B wartet, kann kein neuer niedriger priorisierter Dienst gewinnen. Einen Überhang des vorigen B schließen wir für die verwendeten Flagtermine unten aus.

Ein B mit Veröffentlichung einer ADC-Serie benötigt einschließlich Eintritt und RETI mindestens 235 − 3 + 29 + 170 = **431 Takte**. Die durchgehende Sperre verhindert eine X-Flanke während B. Bei **350 bis 430 Takten vom Flag bis X** kann B weder bis nach X warten noch vor X fertig werden. Die Takte 348 und 349 bleiben für die Grenzbetrachtung ungenutzt.

## Weshalb die Veröffentlichungen regelmäßig kommen

Betrachtet wird ein Block von n X-Abständen mit insgesamt D Takten Mehrzeit. Ab D = 385 genügt diese Mehrzeit bereits für jede unten verwendete Blockschranke. Sei also D kleiner als 385.

Zwischen B-Flag und Dienstende kann höchstens ein X liegen. Spätestens vor dem zweiten X steht das Flag schon vor allen drei offenen Grenzen an. Auch ein früheres B muss vor einer X-Flanke zurückgekehrt sein. Bei mindestens zwei noch verfügbaren nominalen X-Abständen endet der Dienst daher nach höchstens 2 × 1.072 + D Takten. Das ist weniger als 4.096. Ab dem zweiten Flag im Block ist ein Überhang ausgeschlossen.

Die erste Probe bleibt frei. Ein Neustart der Wandlung erfolgt mindestens 72 Takte vor Ende des jeweiligen B, eine schon laufende Wandlung begann früher. Die nächste Prüfung liegt frühestens 153 Takte nach dem nächsten Flag. Die Wandlung benötigt höchstens 14 × 128 Takte. Selbst bei ungünstig gewerteter Gleichzeitigkeit erforderte ein Fehlschlag somit mindestens

```text
D ≥ 4.096 + 153 + 72 − 14 × 128 − 2 × 1.072 = 385
```

Damit ist jede nachfolgende Probe erfolgreich. Spätestens beim Flag mit Index 32 ab dem ersten Flag (Index 0) liegt die erste verwendete Veröffentlichung vor, anschließend alle 32 × 4.096 Takte. Für m Veröffentlichungen genügen folglich ⌈(4.095 + m × 32 × 4.096) / 1.072⌉ + 2 Abstände. Die beiden letzten Abstände sichern das rechte Ende ab.

## Alle Phasen und alle zulässigen Verzögerungen

Für jeden der 1.072 möglichen Startreste wird die kleinste bisher notwendige Mehrzeit d fortgeführt. Beim Flag f liegt die nächste um d verschobene nominelle Flanke j × 1.072 + d um r Takte nach f. Liegt r zwischen 350 und 430, muss genau diese Flanke mindestens um weitere 431 − r Takte nach hinten. Ein früherer Termin wäre wegen der bereits notwendigen Mehrzeit ausgeschlossen. Die betrachteten Flankenindizes steigen streng an, da zwei Veröffentlichungen 131.072 Takte auseinanderliegen. Außerhalb des verbotenen Bereichs wird keine zusätzliche Zeit verlangt.

Zur Gegenprobe verwaltet eine zweite Rechnung alle noch möglichen Mehrzeiten von 0 bis 384 als Bitmenge. Sie entfernt für beide benachbarten nominellen X-Flanken sämtliche verbotenen Zeitpunkte und erlaubt vor dem nächsten Termin jede weitere Verzögerung. Für alle 1.072 Phasen und alle 83 betrachteten Veröffentlichungen stimmen beide Minima bis zur Grenze 385 überein. Nach 14 Veröffentlichungen lässt die Rechnung noch eine Phase ohne Mehrzeit zu, nach 15 verlangt sie mindestens 34 Takte.

| X-Abstände je Block | Veröffentlichungen | Mehrzeit je Block mindestens | Verwendete Blöcke |
|---:|---:|---:|---:|
| 3.797 | 31 | 354 | 2 |
| 2.329 | 19 | 114 | 1 |

Die drei Blöcke belegen zusammen 9.923 der 10.190 Abstände. Sie dürfen sich nur einen Endpunkt teilen. Für jeden Block sind die Phasen wieder frei. Die übrigen 267 Abstände erhalten keinen Zuschlag. Das ergibt 2 × 354 + 114 = 822 Takte. Der Prüfer bestimmt zusätzlich das Maximum dieser addierbaren Blockschranken über alle passenden Zerlegungen.

## Wiederholung und Messkontrolle

Python ab 3.11 mit aktiven Assertions und NetworkX 3.4.2 verwenden. R enthält die Forschungsprüfer. CHECKER ist der Firmware-Checkout mit den unveränderten Interruptprüfern, hier getestet an `1b16d032`. ARDUINO bezeichnet das vollständige Archiv #2995. Das optionale letzte Argument ist die [unveränderte Langfahrt 1a](solo_group_long.md#reproduktion).

```sh
python3 -B "$R/solo_cadence_tail.py" "$CHECKER" "$ARDUINO" "$g/1a-long/wet.json"
```

Der Lauf bindet Archiv, ELF-Text, Maschinenlisting und die verwendeten Quellstücke über [solo_steady_timer0.py](solo_steady_timer0.py). Eine Gegenprobe sperrt eine STEP-Grenze und muss verworfen werden. In der erneut ausgeführten 1a-Fahrt dauern die 10.190 Abstände 18.303.268 Takte. Von 4.468 vollständigen B-Diensten dauern 140 mindestens 431 Takte, genau jeder 32. Der kürzeste dieser 140 Dienste dauert 485 Takte, der kleinste Abstand seines Flagtyps zur nächsten X-Flanke beträgt 563 Takte. Keine gemessene Phase geht in die Schranke ein.

Keine Firmwareänderung, kein Hardwareversuch, `releaseProof=False`.
