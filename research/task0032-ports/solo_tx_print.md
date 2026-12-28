# Solo X44 · UART bei laufender Queue und Segmentwechsel

**Im bisherigen Gültigkeitsbereich bleiben 868 von 1.626 Adresspaaren offen.** Für eine Teilmenge des laufenden Drucks ist erstmals die gesamte betrachtete RX-Folge an allen 2.661 TX-Stellen und 84.515 Vordergrundadressen für dieselben 10.196 Timerphasen abgedeckt. Bei kurzen Perioden genügt dafür unter anderem ein vorbereiteter Nachfolger. Bei bloß weiter belegter Queue bleiben in diesem Fall drei Paare offen. Die Anzahl ist eine Eigenschaft der Abschätzung. Sie liefert keine beobachteten Fehler oder Häufigkeiten.

## Unveränderte Voraussetzungen

[solo_tx_print.py](solo_tx_print.py) wiederholt die [Zeitrechnung](solo_tx_chain.md) für das verknüpfte RF2000-X44 aus #2995. Mit aktiven Assertions dieselben drei Eingaben wie bei [solo_tx_grid.py](solo_tx_grid.py) verwenden. Der Stand gilt für diese Befehlsfolge und die dort verknüpften Prüfungen. Die folgenden Grenzen sind wichtig.

- Das erste Byte endet während eines in Timer1 verschachtelten TX ohne älteren Rückstand. Die Drahtzeit beträgt nominell 640 Takte. Das Fenster endet beim ersten RX-RETI strikt vor dem nächsten möglichen Byteabschluss.
- Die [Queue- und Schrittbedingungen](solo_tx_axes.md) und die [Bedingungen für den erkannten alten Vergleich](solo_tx_spacing.md) bleiben erhalten. Die Queue ist beim geschützten Wartetest belegt. Der Vordergrund schaltet den E-Vergleich nicht erneut frei. Für I = 36 gilt der geprüfte autonome Mindestabstand.
- COMPB und Überlauf von Timer0 setzen ihr erstes Flag jeweils frühestens 1.532 Takte nach der TX-Auswahl. Das ergibt 10.196 von 16.384 Phasen. Die Vergleichsgruppe mit 6.200 Phasen erfordert jeweils mindestens 2.531 Takte. Der warme COMPB darf erneut lesen. Seine vier Preise bleiben 739, 850, 808 und 808.

## Ohne weitere Einschränkung der Bewegung

Die 2.605 Stellen ohne frühe Rückkehr aus dem alten Timer1 behalten ihren Nachweis. Die Prüfung beginnt mit den bisher offenen Paaren der übrigen 56 Stellen. Jede weitere Stufe verkürzt Obergrenzen oder beschränkt die zulässigen Abläufe. Der Prüfer kontrolliert bei jedem Schritt, dass kein neu offenes Phasenbit innerhalb der nachgerechneten Paare entsteht. Jede Zeitreihe durchläuft sowohl die Zustandsrechnung als auch die unabhängige Prüfung der 210 Reihenfolgen.

| Aufeinanderfolgende Stufen | Offen bei 10.196 | Davon DMS | Offen bei 6.200 | Davon DMS |
|---|---:|---:|---:|---:|
| Bisherige Einzelgrenzen | 1.626 | 197 | 830 | 98 |
| Gemeinsame Aufrufreihenfolge und getrennte Restzeit | 1.087 | 156 | 655 | 90 |
| Verknüpfte Vektorzeiten und letzte RX-Auswahl | 1.053 | 149 | 642 | 89 |
| Wiederholter Zeigertest in altem und neuem Timer1 | 890 | 140 | 581 | 80 |
| Zusammenpassende SenseOffset-Zweige | 868 | 118 | 575 | 74 |

Es gelten die [verknüpften Preise](solo_tx_prices.md) mit 84 Takten für TX einschließlich möglichem Marker, 82 für RX, 33 bis zur UDR-Lesung und 233 für Timer0-COMPA. Die Auswahl des letzten RX muss vor dem zweiten möglichen autonomen COMPA liegen. Für die späteste Rückkehr bleiben strikt weniger als 2.560 Takte.

Den [zweiten Zeigertest](solo_tx_slots.md) erreicht auch ein neuer regulärer Timer1 nur über 0xe7a8. Über den Nullzweig liegen schon vor diesem Test mindestens sieben Auswahlen. Bei einer früheren Ankunft muss der Zeiger weiterhin gesetzt sein. Damit entfällt das RETI nach nur drei Öffnungen. Es bleiben höchstens 742 und 744 Takte nach vier und fünf Öffnungen. Der Einstieg mit positiver Restzeit bleibt gesondert möglich. Die [DMS-Rechnung](solo_tx_sense.md) verwendet allein die Spalte `any`. 191 Vordergrundadressen bleiben in den 868 Paaren vertreten.

## Zusätzliche Betriebsbedingungen

Die erste Zeile übernimmt die Ausschlüsse aus der [fortgesetzten ADC-Fahrt](solo_adc_queue.md) für die gesamte betrachtete Vordergrundarbeit. Insbesondere keine neuen Fehler- und Stopppfade an den dort genannten Stellen und kein Aufruf bei 0xdc16. Jede gesperrte Momentaufnahme darf höchstens einmal synchronisieren. Ausreichend ist der [reguläre Vorlauf](solo_adc_wrap.md) mit mindestens einer abgeschlossenen Veröffentlichung und weniger als einer Timer3-Periode bis zum Fensterende. Der Prüfer wiederholt die Vordergrundrechnung bis zur siebten Öffnung für jede Adresse und nimmt je Spalte die kleinere der gleichzeitig geltenden Obergrenzen. Die Maxima betragen 555, 557, 559, 561, 563, 565 und 705 Takte.

Alle folgenden Bedingungen betreffen jeweils den alten Timer1, wenn die betreffende Entscheidung erreicht wird. Sie bauen zeilenweise aufeinander auf. Die genauen Sprünge und Aufrufkontexte stehen im [Prüfer für die Queue](solo_tx_slots.md).

| Zusätzliche Bedingung | Offen bei 10.196 | Davon DMS | Offen bei 6.200 | Davon DMS |
|---|---:|---:|---:|---:|
| Fortgesetzte Vordergrundarbeit wie oben | 659 | 118 | 409 | 74 |
| Nach Aufwärmen, normale freie Übernahme ohne Warten auf CMP | 280 | 59 | 177 | 39 |
| Kein erneuter Versuch wegen Z | 228 | 43 | 162 | 36 |
| Kein Aufschub wegen fehlender E-Kapazität | 188 | 39 | 136 | 32 |
| Motorfreigabe gelingt und Z-Korrektur ist ausgeglichen | 23 | 0 | 18 | 0 |
| Queue nach Rückgabe des vorderen Eintrags weiter belegt | 12 | 0 | 9 | 0 |
| Restzeit null und angeforderter TOP unter 3.000 | 3 | 0 | 3 | 0 |
| Vorbereiteter Nachfolger bei der Rückgabe | 0 | 0 | 0 | 0 |

Die drei Paare sind 0x28454 mit 0xe436 oder 0xe438 sowie 0x2ca4e mit 0xe438. Das sind die Rückgabe des Queue-Eintrags und die unterbrochene Heizfreigabe.

## Weitere hinreichende Bedingungen

Ab der Zeile mit zwölf Paaren genügt **je eine** der folgenden Bedingungen für die volle Abdeckung der 10.196 Phasen, auch ohne kurzen TOP oder vorbereiteten Nachfolger.

- Keine Timer3-Synchronisierung im Vordergrund und entweder kein Resync-Marker beim TX-Test oder Restzeit null beim alten Timer1. Ohne die zweite Bedingung verbleiben drei Paare bei 0xe7f6.
- Die erste Auswahl von Timer0-COMPA liegt frühestens bei Takt 1.125 ab TX-Auswahl. Bei 1.124 verbleibt ein Paar. In der Zeile mit drei Paaren genügen 1.098 Takte, bei 1.097 verbleibt mindestens eines.

Diese Gegenproben betreffen die Grenzen der Rechnung. Sie belegen keine reale Ankunft zu genau diesem Zeitpunkt. Andere Phasen, Freigaben, Fortsetzungen nach einer Empfangslücke und Fehlerfälle bleiben gesondert zu prüfen. `releaseProof=False`.
