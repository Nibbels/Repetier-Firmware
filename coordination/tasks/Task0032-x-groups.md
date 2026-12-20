# X-Schritte im selben Timer1-Aufruf

Untersuchter Stand ist Testmerge 67dfd05ec956c7ec7939debe17346897646fde0e (#2952). Der diagnostische Quellstand für X-Budget und V1 ist 72f3a1e640d81fe1cf49f17f879e6377aefda7e7. Keine Firmwareänderung.

## Rechnung

Der bestehende statische Timer1-Graph des getesteten Checkouts gibt die Reihenfolge der Befehle und die Rückkehrkontexte vor. `task0032-x-group-floor.py` verwendet dieselben Eingangskontrollen wie `task0032-x-budget.py` auf dem Diagnosezweig. Das Skript berechnet den kürzesten Weg vom ersten Vektorbefehl bis einschließlich des Queue-X-SBI und separat vom Ende des SBI bis zum Ende von RETI. Ein dritter Wert minimiert die Summe bei übereinstimmendem Aufrufkontext. Die Kosten folgen dem vorhandenen ATmega2560-Modell für drei Byte PC. Bei Verzweigungen und Skips entscheidet die benutzte Kante. Das Ergebnis ist eine Untergrenze auch dann, wenn manche Pfade wegen der Registerwerte nicht ausführbar sind. Voraussetzung bleiben ein vollständiger Kontrollflussgraph, die bekannte Zuordnung von PF0 und die Kosten des Modells. Die Hardware- und Vektoreintrittszeit bleibt unberechnet. Zwei Gegenproben je Bild fügen Abkürzungen direkt zur Flanke bzw. zum Rücksprung ein.

Die zweite Auswertung verarbeitet die tatsächlichen Interruptzeiten und X-Flanken von N79 bis N206 des beheizten all75-Replays. Die Zeitstempel stammen aus dem Modell der unveränderten Firmware. Jede Kante zwischen zwei X-Flanken derselben Generation trägt die exklusive Timer1-Restarbeit ab der vorherigen Flanke plus die Arbeit bis zur nächsten Flanke. Eine Gruppe hält den Vordergrund vom ersten bis zum letzten Puls an. Sie darf beliebige konkurrierende Dienste währenddessen verschachteln. Eine Gruppe darf keine Generation überschreiten.

- Bleiben die zeitlichen Positionen der Flanken gleich, entfällt die bisherige Vordergrundzeit zwischen den zusammengefassten Handlern. Eine dynamische Optimierung wählt unter allen maximal großen Mengen disjunkter Zweiergruppen die kleinste Summe der verlorenen Zeit.
- Für eine bewusst optimistische Projektion darf sich jeder innere Abstand bis auf 1.401 Takte verkürzen. Andere Arbeit im Inneren kostet nichts zusätzlich. Nur der erste Teil vor der ersten Flanke und der letzte Teil nach der letzten Flanke bleiben erhalten. Die strukturelle Variante verwendet lediglich deren kürzeste Graph-Wege. Die zweite Variante setzt die beobachteten exklusiven Arbeiten dieser Teile ein. Bereits gemessene innere Rest- und Eintrittszeiten werden zuerst vollständig abgezogen. Damit gibt es keine Doppelzählung.
- Die dynamische Optimierung für höchstens zwei Pulsflanken je Gruppe kann auch auf das Gruppieren verzichten. Für beliebige Gruppengröße wird jede Grenze mit positivem rechnerischen Gewinn entfernt. Die getrennte Innenvariante lässt erste und letzte Flanke jedes Segments als eigene Aufrufe bestehen.

Die Kostenrechnung liefert keine Ausführungserlaubnis. Individuelle Profilzeit, Verschachtelung, mechanische Grenzen, Z- und E-Dienste, Sperrzeiten, Halt und Korrekturen können größere Abstände erzwingen. Falls ein anderer Aufbau auch die äußere Arbeit reduziert, muss die Rechnung mit dessen eigenen Bildern wiederholt werden. Die Annahmen gelten nicht für einen unabhängigen Pulsgeber, Verschiebungen in den Vordergrund oder eine andere Liniengeometrie.

## Ausführung

```sh
python3 -B tools/task0032-x-group-floor.py "$ZIP" "$CHECKOUT" tools/task0032-x-budget.py "$TARGET_SHA" "$ZIP_SHA"
python3 -B tools/task0032-v1-groups.py evidence "$ZIP" RF2000 all75
```

Die erste Zeile benötigt den Python-Suchpfad und NetworkX aus dem X-Budget-Workflow. Der lokale Lauf verwendete eine vereinfachte Graphbibliothek. Maßgeblich ist die Ausführung mit NetworkX 3.4.2 im [gemeinsamen Prüflauf](../../.github/workflows/task0032-ew-groups.yml). Die zweite arbeitet im V1-Workflow mit dessen unveränderten Quellen, Variablen und Argumenten anstelle des direkten Aufrufs von `tools/task0032-v1-rate.py`. Alle vorhandenen Prüfungen bleiben in Kraft. Mit jedem weiteren Board ist die zweite Zeile zu wiederholen.

## Befund am 20. Dezember 2026

Auf allen vier Boards beträgt die Untergrenze vom ersten Befehl bis zum Ende der SBI-Instruktion 381 Takte. Für das Stück ab dann bis einschließlich RETI ergeben sich 292 auf RF1000 und sonst 289. Die unabhängige Minimierung an einem gemeinsamen SBI-Kontext ergibt 673 bzw. 670 Takte. Der vorhandene Wert von 318 Takten ist konservativer. Er gilt vor dem SBI und rechnet einen engeren Satz von Mehrtaktbefehlen.

Die 128 mittleren G1 bestehen aus 61 Neuner- und 67 Zehnersegmenten. Damit sind innerhalb der einzelnen Segmente höchstens 579 disjunkte Paare möglich. Bei unveränderten Anfangs- und Endpfaden belegt diese feste Anzahl auf RF2000 mindestens 579 × 1.401 + 640 × 670 = 1.239.979 Takte, selbst wenn alle Arbeit zwischen den beiden Flanken eines Paares frei ist und verschachtelte Dienste darin Platz finden. Die Zahl ist eine optimistische Untergrenze für diese Variante. Das Zielbudget ist 128 × 19 × 800 = 1.945.600 Takte.

Für die folgende Rechnung bleiben die tatsächlich im Replay beobachteten äußeren Teilpfade erhalten. Die drei rechten Spalten sind Projektionen der blockierten Zeit, unter optimistischsten Annahmen im Inneren der Gruppen. Sie sind keine Messungen geänderter Software.

| Board | Beobachtete T1-Eigenzeit | Maximal zwei Flanken | Beliebig viele innerhalb eines Segments | Sogar mit freiem Übergang |
|---|---:|---:|---:|---:|
| RF1000 | 2.137.367 | 2.070.405 | 2.021.058 | 1.688.996 |
| RF2000 | 2.122.327 | 2.061.638 | 2.017.979 | 1.685.845 |
| RF2000v2 | 2.136.155 | 2.069.417 | 2.019.546 | 1.685.401 |
| RF2000-X44 | 2.125.240 | 2.063.707 | 2.017.463 | 1.685.916 |

Über alle 1.091 möglichen Nachbarschaften innerhalb eines RF2000-Segments lagen zwischen den Interrupts jeweils mindestens 1.181 Vordergrundtakte. Werden die beobachteten Zeiten der Flanken und die äußeren Handlerteile erhalten, verdrängen 579 optimal verteilte Paare mindestens 3.094.060 von 6.289.877 beobachteten Vordergrundtakten. Zwischen unterschiedlichen Segmenten lagen dagegen teilweise nur zwei Vordergrundtakte. Die 127 Übergänge enthalten 510.061 T1-Takte von jeweils unmittelbar nach der letzten bis einschließlich der nächsten ersten Flanke. Beim theoretischen Zusammenfassen ließen sich davon im Modell höchstens 332.134 Takte sparen. Das erfordert die kostenlose Abwicklung aller Reservierungen, E-Übergänge und Endprüfungen innerhalb des Mindestabstands. In der Praxis gelten deren vollständige Verträge.

Bei der Ableitung aus den vorhandenen Replays wurden Anfang und Ende des Bewegungsfensters sowie die T1-Eigenzeit gegen die vorhandenen SLOTS-Zeilen geprüft. Testdaten und Zeitspuren bleiben lokal. Für jede Boardvariante wurde ein verkürzter Sollabstand von 1.400 erkannt. Der bisherige Diagnoseablauf bleibt für die übrigen Prüfungen maßgeblich. Dieser Befund ist eine Gegenprobe für den Ansatz, lediglich weitere Pulse im selben Aufruf abzuwarten. Er widerlegt keine Variante, die auch die beobachteten Pfade am Beginn und Ende des Aufrufs aktiv verkürzt.

