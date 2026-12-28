# Solo X44 · Aufschub im aktiven Schritt und erste Timer1-Fortsetzung

**Mit Z-Wiederholung und Aufschub wegen E-Kapazität genügt eine erste Timer0-COMPA-Auswahl frühestens 1.362 Takte nach der Auswahl von TX.** Bei einem angeforderten TOP unter 3.000 für jeden solchen Aufschub reichen 1.131 Takte, wenn OCF1A zwischen den Abfragen gesetzt bleibt. Das schließt auch die [zuletzt offenen zehn Phasen](solo_tx_capacity.md) bei 0xe7a8 mit 0xe438.

[solo_tx_retry.py](solo_tx_retry.py) benötigt dieselben drei Eingaben und aktiven Assertions wie [solo_tx_handoff.py](solo_tx_handoff.md). Er wiederholt die verknüpfte Rechnung und geht für die neuen Fälle zurück zu den 659 Paaren der warmen Vordergrundrechnung. Die Voraussetzungen von [solo_tx_capacity](solo_tx_capacity.md) bleiben bestehen. Dazu gehören die normale freie Queue-Übernahme, eine belegte Queue nach der Rückgabe, die ausgeglichene Korrektur an den sechs dort betrachteten Timerenden und die [warme Heizfreigabe](solo_tx_heater.md). Es gelten weiterhin nominell 640 Takte je Byte, kein älterer Empfangsrückstand und die erste RX-Folge bis zur Empfangslücke. Die 10.196 gemeinsamen Phasen setzen erste Flags von Timer0-COMPB und Überlauf frühestens bei Takt 1.532 voraus.

## Auswahlen vor der Rückkehr

An 0xe7a6, 0xe7a8 und 0x2d216 kann der alte Timer1 vor sieben Auswahlen nur über einen der drei Aufschübe zurückkehren. Das prüft bereits der Fall `no_retry` in [solo_tx_slots](solo_tx_slots.md). Die neue Rechnung verwendet die drei kürzeren Auswahlschranken nur für diese Rückwege. Wenn der alte Timer1 weiterläuft, gilt seine bisherige Zeitrechnung.

Ab 0xe7a8 führt der direkte Weg in höchstens 175 eigenen Takten zur Auswahl bei 0x2d216. Über die zusätzliche E-Auswahl bei 0xe7ba ergeben sich höchstens 9 und 177 Takte. Der Prüfer zählt die erreichten Auswahlen im verknüpften Graphen bis 0x2d216 getrennt. Für die gemeinsame Obergrenze genügen daher 175 und 177. Der NOP bei 0xe7a6 fügt vorn eine Auswahl nach einem Takt ein und verschiebt die folgenden Werte um eins. Zuvor war bei einer einzigen Auswahl auch die Zeit danach bis fünf Takte vor RETI in der Schranke enthalten.

## Drei Wege ab 0x2d216

| Grund für den Aufschub | Adresse | Eigene Takte bis dorthin, höchstens | Weiterer Verlauf |
|---|---|---:|---|
| Z-Frist noch nicht erreicht | 0x2dc8c | 76 | Rückgabe der Frist |
| Vergleich bei der Z-Abfrage bereits sichtbar | 0x2d27c | 52 | Erneute Zählerprobe plus 512 |
| E-Kapazität erschöpft | 0x2dcd4 | 131 | Fester Wert 512 |

Alle drei Wege bleiben ab dem CLI bei 0x2d216 bis RETI gesperrt. Die gemeinsame Rückkehrfolge erhält r22 bis r25 bis zur Übernahme des Sollwerts. Bei Z liefert die [Prüfung des aktiven Eintrags](solo_adc_z.md) auf dem langen Weg eine Korrekturfrist von null. Damit ist der Sprung bei 0xe82c nach 0xe83a zwingend. Für E erfolgt immer die kurze Programmierung. Ab 0xff00 wird auf dem langen Weg zunächst nur 0x8000 angefordert. Ohne diese Aufteilung erreicht der geschriebene TOP mindestens den Sollwert.

Der Weg zum Schritt setzt den vorherigen Restzeittest bei 0xe7c4 mit Ergebnis null voraus. Auf dem kurzen Weg bleibt es bei null, wenn der zweite Vergleichstest frei ist. Auf dem langen Weg entscheidet dann der Vergleich des geschriebenen TOP mit dem Sollwert. Bei kleinerem TOP wird die positive Differenz gespeichert. Ein gesetztes Flag beim zweiten Test bewirkt auf beiden Wegen die Speicherung des Sollwerts plus eins. Die bisherigen Bedingungen von [solo_tx_spacing](solo_tx_spacing.md) für den Vergleich, den überlauffreien Zählerzuschlag und den Erhalt der Restzeit gelten weiter. Zusätzlich muss ein gesetztes Skip-Byte bis zum ersten erneuten Lesen erhalten bleiben.

## Alte Rückkehr und neuer Timer1

Die Zahlen in der Tabelle enthalten RETI und beginnen bei 0x2d216. Die beiden Werte für positive Restzeit unterscheiden, ob der erste Flagtest nach dem Umschreiben des TOP das Skip-Byte gesetzt hat. Eine in diesem Schritt fehlende Veröffentlichung schließt ein früher gesetztes Byte nicht aus.

| Bedingung für den Aufschub | Restzeit null | Positiv, ohne Veröffentlichung | Positiv, mit Veröffentlichung |
|---|---:|---:|---:|
| Alle Flagkombinationen | 388 | 386 | 388 |
| OCF1A bleibt gesetzt | 386 | 386 | 381 |
| Dazu Sollwert unter 0xff00 | 382 | 375 | 377 |
| Statt der Sollwertgrenze ausgeglichene Korrektur auch beim Aufschub | 337 | 337 | 332 |
| OCF1A bleibt gesetzt und Sollwert unter 3.000, auch bei ausschließlich E | 271 | 283 | 285 |

„OCF1A bleibt gesetzt“ gilt hier ab der ersten Beobachtung eines gesetzten Bits bis zur zweiten Abfrage nach dem Umschreiben. Bei 0x2d27c ist die erste Beobachtung schon vor der Rückgabe erfolgt. Die Zeile mit allen Flagkombinationen lässt auch ein zwischenzeitliches Verschwinden zu.

Bei Restzeit null verwendet der erste neue Timer1 die reguläre Folge mit mindestens 13 Takten Abstand. Bei positiver Restzeit sind auch sofortige Eintritte zugelassen. Die sieben Öffnungen kosten dann höchstens 204, 205, 206, 224, 225, 226 und 227 Takte einschließlich Eintritt. Mit erhaltenem Skip-Byte sinken sie auf 162, 163, 164, 182, 183, 184 und 185. Die zusätzliche E-Auswahl bleibt in beiden neuen Folgen ungezählt. Alle drei Verläufe werden einzeln mit den zugehörigen alten Rückkehrzeiten geprüft. Eine Einschränkung des ersten neuen Timer1 gilt nicht automatisch für weitere Aufrufe.

## Erste Auswahl des Extruderdienstes

| Fall | TX bis 84 | Offene Phasen einen Takt früher | TX bis 74 | Offene Phasen einen Takt früher |
|---|---:|---:|---:|---:|
| Alle Flagkombinationen | 1.362 | 256 | 1.352 | 216 |
| OCF1A bleibt gesetzt | 1.362 | 256 | 1.352 | 216 |
| Dazu Sollwert unter 0xff00 | 1.351 | 212 | 1.341 | 172 |
| Statt der Sollwertgrenze ausgeglichene Korrektur auch beim Aufschub | 1.313 | 15 | 1.303 | 5 |
| OCF1A bleibt gesetzt und Sollwert unter 3.000, auch bei ausschließlich E | 1.131 | 464 | 1.121 | 424 |

Die Zeitangaben sind Untergrenzen für die erste A-Auswahl ab der TX-Auswahl. Für TX bis 74 ist zusätzlich der [freie Resync-Marker](solo_tx_marker.md) erforderlich. Die Gegenproben betreffen ausnahmslos das Paar 0x2d216 mit 0xe438. Der Prüfer kontrolliert die übrigen Adresspaare jeweils bei der kleinsten angegebenen Untergrenze.

Die tatsächliche Lage des vorherigen COMPA, seine nächste Freigabe und die Erreichbarkeit der Pfade bei realen Ankünften bleiben gesondert nachzuweisen. Ein zeitlich offenes Paar ist kein beobachteter Byteverlust. Die Rechnung ergibt keine allgemeine Freigabe. `releaseProof=False`.
