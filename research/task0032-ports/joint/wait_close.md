# X44 · Die drei Fälle bei unmittelbar vorhergehendem X-Abschluss

**Alle drei [offenen Startfälle](wait_release.md) scheiden aus, wenn
der unmittelbar vorhergehende Timer1 die X-Fahrt regulär beendet hat.**
Die Richtung hätte mindestens 1.086 Takte vor dem nächsten Vergleich
gewählt werden müssen. Im vorherigen Timer1 und bis zum Treffer sind
höchstens 1.049 Takte möglich. Die kleinste Reserve beträgt **37 Takte**.

| Vergleich | Offene Rückschritte | Nötige Vorgeschichte nach Freigabe | Erforderlich bis zum Treffer | Reserve |
|---|---:|---|---:|---:|
| 15 | 3 | Richtungswahl | 1.086 | 37 |
| 16 | 2 | Richtungswahl | 1.527 | 478 |
| 16 | 2 | Richtungswahl und Rückpuls | 4.087 | 3.038 |
| 16 | 3 | Richtungswahl | 1.527 | 478 |

## Bedingungen

Es gelten die [Bedingungen für den alten E-Dienst](wait_settle.md)
und den [letzten X-Aufruf](wait_return.md) zusammen. Der erste
Treffer nach dessen regulärer Rückkehr ist der betrachtete Vergleich
bei −5.962 oder −2.961. Keine ältere Vergleichsanforderung, kein
anderer Timer1 dazwischen. Die Tabelle verwendet die Zeit bis zum
**Treffer**, unabhängig von der Wartezeit bis zur Vektorauswahl.

Schon vor der Vorhaltfreigabe gelten die [warmen PWM- und
UART-Bedingungen](wait_counts.md). Die Auswahlen innerhalb des letzten
Timer1 erhalten die geprüften Befehlsgrenzen. A bezeichnet COMPA
des Extruders, B den PWM-Dienst COMPB und O den Timer0-Überlauf.
Die Richtungswahl D ist ein A mit 183 Takten. Die anderen Kosten
sind B bis 423, O bis 111, RX bis 82 und TX hier sogar bis 84.
Für die spätere Wartefolge gelten weiterhin deren eigene Bedingungen
einschließlich der dort angesetzten TX-Dauer. Die PWM-Preise des
Referenzprogramms sind Voraussetzung für die Übertragung.
Im Fenster gibt es keine weiteren Interruptquellen.

## Kann eine weitere A-Auswahl vor den Treffer passen?

Wählt der Vordergrund D nach der Rückkehr aus Timer1, bleiben
höchstens 610 Takte. Auch bei einer Auswahl im Timer1 gilt dieselbe
Grenze für den unveränderten TOP 1.000. Die [letzte Zählerprobe](wait_return.md)
kann den Treffer allerdings nach hinten verlegen.

Ab D bleiben höchstens 16 weitere Öffnungen. Bis zum ersten weiteren
A, dritten B oder dritten O dürfen je zwei B und O die Plätze
belegen. Alle übrigen Plätze werden mit jeweils 84 Takten bezahlt.
Mit D und 36 eigenen Takten liegt die letzte Öffnung spätestens bei
**183 + 36 + 2 × 423 + 2 × 111 + 12 × 84 = 2.295**.
Selbst mit altem Flag wären für ein drittes B mindestens 4.096,
für ein drittes O 16.384 nötig. Ersetzt man die 36 durch 207
bis zur TCNT1-Probe und weitere 163 bis zum Treffer, erhält man
**2.629**. Ein weiteres A braucht [mindestens 2.744](../advance/spacing.md).
Damit scheidet der Weg über Richtungswahl und Rückpuls schon hier aus.

## Wie alt dürfen wartende Timerflags sein?

Die drei letzten Öffnungen vor der Freigabe liegen vier eigene
Takte auseinander. Die alte E-Uhr ist zu diesem Zeitpunkt bereits
aus. Wäre O schon bei der ersten Öffnung fällig, müssten für einen
noch wartenden Überlauf alle drei Stellen an B gehen. Vier eigene
Takte und zwei B zu je 423 reichen für den dritten Treffer nicht.

Von der ersten dieser Stellen bis D im selben Timer1 genügen
4 + 3 × 423 + 209 + 193 + 423 + 36 = **2.134** Takte. Der Ansatz
enthält sogar die volle Dauer bis zum frischen A-Flag ab der ersten
Öffnung nach der Freigabe. Ein genau dann noch laufender Dienst
kann seine vollständige Zeit benötigen. Danach hat A Vorrang.
Ein nach D noch offenes O bei −13.632 passt somit bereits nach der
groben Grenze 2.629 nicht mehr.

Für B reicht die letzte der drei Stellen. Ein nach D noch offenes B
kann dort noch nicht fällig gewesen sein. Ab dem B-Flag kann vor D
höchstens ein bereits gewählter Dienst fertiglaufen. Es bleiben
höchstens 209 eigene Takte über die Freigabe und 36 bis D. Mit einem
Takt für Gleichzeitigkeit darf B bei D höchstens **669** Takte alt
sein. Ein nach D eintreffendes B verlangt einen noch früheren Beginn
von D. Die vorletzten B beider Raster sind bereits zu alt.

## Serielle Dienste nach D

Bis zur letzten Öffnung sind die angenommenen RX- und TX-Zahlen
in folgender Tabelle selbsttragend. Die Spalte mit der letzten
Öffnung enthält D und alle dort noch zugelassenen Dienste.

| B nach D | RX | TX | Letzte Öffnung bis | Nächster RX frühestens | Nächster TX frühestens | Treffer bis |
|---|---:|---:|---:|---:|---:|---:|
| keines | 4 | 2 | 715 | 1.248 | 823 | 1.049 |
| eines | 4 | 3 | 1.222 | 1.248 | 1.463 | 1.556 |

Bei drei fertigen Bytes ist das Schieberegister belegt. Der vierte
Abschluss braucht ab D noch mindestens 608 und der fünfte weitere
640 Takte. Bei zwei fertigen Bytes und sofortigem Neuabschluss
braucht der fünfte mindestens 1.280. Für TX darf die erste Übergabe
schon bei Ende von D erfolgen. Eine dritte Auswahl benötigt dann
mindestens einen vollen Zeichenabstand, die vierte zwei. Auch
eine leere letzte Auswahl wartet auf das freie UDR. Sie sperrt
weitere TX bis zur nächsten Veröffentlichung im Vordergrund.

Eine Überschreitung der Tabellenwerte würde daher eine erste
zusätzliche Auswahl später als die letzte Öffnung verlangen.
Die [Tests](wait_close_test.py) rechnen die Plätze bei beliebiger
Reihenfolge der zugelassenen Dienste vorwärts. Für TX bis 74
liegen die Treffergrenzen bei 1.029 und 1.526.

| Vergleich | Letztes B-Flag davor | Erforderlicher Abstand D bis Treffer bei B nach D | Höchstens möglich |
|---|---:|---:|---:|
| 15 | −9.472 | 3.510 − 669 = 2.841 | 1.556 |
| 16 | −5.376 | 2.415 − 669 = 1.746 | 1.556 |

Damit entfällt das B nach D bei beiden Vergleichen. Die erste
Zeile der vorherigen Tabelle liefert die gemeinsame Grenze 1.049.
Sie sagt nichts über einen späteren B-Dienst im Vordergrund aus,
der die schon feststehende Trefferzeit nicht mehr ändern kann.

## Wiederholung

Der [Prüfer](wait_close.py) führt die beiden verknüpften
Vierbildprüfungen erneut aus und vergleicht ihre vollständigen
Berichte vor der Rechnung mit den hinterlegten Prüfsummen.
Mit aktiven Assertions und den [Eingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` verwenden.

```sh
python3 -B -m unittest joint.wait_close_test
python3 -B joint/wait_close.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

SHA-256 der sortierten JSON-Zeile mit LF ist
`679c02adcb2f8c02702dbcc84fabe70ece731194bc0c3cf36611bd675893e310`.
Der [vorbereitete UART-Test](wait_prior.md) bleibt ein eigener
Positivfall. Andere frühere Timer1-Aufrufe, neue E-Aufträge und
andere Pulsphasen benötigen zusätzliche Nachweise.

`conditional=True`, `immediate=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
