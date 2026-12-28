# RF2000 Solo · Wenn sich Rate und Zeitpunkt gemeinsam ändern

**Die Grenze von −2 bis +4 offenen E-Schritten aus der [Zeitverschiebung bei festen Produkten](solo_block_jitter.md) lässt sich mit dieser Rechnung nicht auf wechselnde Produkte übertragen.** In der größten betrachteten Gruppe ergibt die Rechnung −5 bis +12, ohne Beschleunigungsgrenze −11 bis +14. Das sind äußere Grenzen. Weder ein Pulsverlust noch das tatsächliche Auftreten der Extremwerte ist damit belegt.

## Welche Änderungen sind zugelassen?

Die [Rekonstruktion der quadrierten Raten](solo_block_envelope.md) liefert für jeden Aufruf eine Eingabe. Alle 28 vollständigen Folgen durchlaufen zunächst einzeln den [Prüfer](solo_block_intervals_check.py). In den beiden 400-ms-Fahrten wird die Queue während der Fahrt leer. Ihr zusätzlicher Nullaufruf verhindert ein Vermischen mit den übrigen 26 Folgen. Diese haben dieselben 7.127 Ereignisse in derselben Reihenfolge mit denselben Verstärkungen, davon 734 Grundbuchungen.

Für jede Gruppe erlaubt die [Rechnung](solo_block_intervals.py) zwischen je zwei Ereignissen jede ganzzahlige Dauer von der kürzesten bis zur längsten beobachteten. Das letzte Intervall endet mit dem Eintritt in die Entleerung. Für jeden Vorhaltaufruf ist jedes Quadrat im Bereich der rekonstruierten Werte erlaubt, einschließlich der Zwischenwerte, aus denen erst dann die ganzzahlige Wurzel gezogen wird. Die engere Rechnung begrenzt zusätzlich die Änderung des Quadrats pro X-Schritt auf 457.140. Die weitere lässt auch diese Kopplung weg.

| Gruppe | Variable Ratenstellen | Offene Schritte mit Grenze | Ohne Grenze | Größtes Alter mit Grenze in Takten | Ohne Grenze in Takten |
|---|---:|---:|---:|---:|---:|
| Acht Vorschübe, #2995 | 5.729 | −4 bis +11 | −7 bis +11 | 828.907 | 828.907 |
| F5880, #2995, sechs Pausenfolgen | 3.872 | −5 bis +11 | −9 bis +12 | 1.020.361 | 1.020.361 |
| F5880, halber Zuschlag, sechs Pausenfolgen | 3.872 | −5 bis +11 | −10 bis +13 | 1.552.584 | 1.552.667 |
| Alle 26 durchgehenden Folgen | 5.729 | −5 bis +12 | −11 bis +14 | 1.654.204 | 1.654.287 |

Das Alter läuft von der Anforderung bis zum Puls oder zur Rücknahme. Bei der Entleerung mit Vorhalt null verbleiben in jeder Gruppe als mögliche Salden −2, −1 und 0. Die bedingte Grenze bis zum letzten Puls beträgt dann 25.196 Takte. Für alle 26 Folgen zusammen erlaubt die engere Rechnung vorher bis zu 103,388 ms Alter. Die Rechnung kann an jedem Schritt die Herkunft von Dauer und Rate wechseln. Ein einzelner realer Planer muss diese Kombinationen nicht erreichen. Umgekehrt müssen die rekonstruierten Bereiche andere Wartezeiten oder eine andere Sichtweite des Planers nicht einschließen.

## Zustände und Fristen

- Zu Vorhalt L, Saldo p und Richtung gehören die späteste verbleibende Frist, je offener Position das größte Alter und ein Intervall für das Quadrat der vorigen Rate. Gleiche Zustände übernehmen jeweils die ungünstigsten Werte und das umschließende Intervall. Auf eine positive Grundbuchung folgt dieselbe Rateninformation wie zuvor.
- Bei Verstärkung g ist die erste ganzzahlige Rate für mindestens r Vorhaltschritte für r > 0 normalerweise `ceil(r × 65536 / g)`. Für p ≤ 0 und L ≥ r genügt `floor((r − 1) × 65536 / g) + 1`. Die Quadrate dieser Schwellen zerlegen das erlaubte Intervall. Die resultierende Vorhaltänderung geht vorzeichenrichtig in den Saldo ein.
- Die [Fristen und Richtungsbedingungen](solo_block_jitter.md#voraussetzungen) bleiben gleich. Für n ≥ 1 Pulse vor dem nächsten Ereignis muss das Intervall mindestens `2304 × (n − 1) + 1` Takte enthalten, bei Richtungswechsel zusätzlich 2.560. Ein Puls genau an der rechten Grenze gehört schon zum folgenden Intervall.
- Bei Restbedarf und erster Restfrist D muss die Dauer höchstens D + n × 6.666 betragen. Für den nächsten Termin zählt die kürzeste zulässige Dauer, für das Alter die längste. Bei null Pulsen wird ein bereits erfolgter Richtungswechsel mitgeführt. Ein noch nicht bedienbarer Einzelschritt kann über das ganze Intervall warten.
- Pulse bedienen zuerst die älteste offene Position, Gegenbuchungen streichen zuerst die jüngste. Nach vollständigem Vorzeichenwechsel erhalten die neuen Positionen das Alter null.

## Gegenproben und Wiederholung

Alle 199.558 Ereignisse der 28 Einzelfolgen sind einbezogen. Die Ergebnisse für Saldo, Alter, Motorversatz, Restsaldo und Entleerung stimmen einzeln mit der bisherigen Rechnung bei null Zeitverschiebung überein. Vor jeder Buchung sowie vor der Entleerung prüft der Vergleich die tatsächlichen Zustände und Alterswerte und das rekonstruierte Ratenquadrat auch in den zugehörigen Gruppen. Der [separate Test](solo_block_intervals_test.py) prüft 47.520 Schwellenseiten und 7.216 konkret berechnete Nachfolger und verwirft drei verkleinerte Grenzen.

Die [Ausgangsserien](solo_block_jitter.md#wiederholung) wie beim [Ratenvergleich](solo_block_envelope.md#wiederholung) unter drei Wurzeln mit je `reference` und `half` anordnen. Die Prüfsummen gelten für die unveränderten Dateien.

```sh
set -eu
python3 -B "$R/solo_block_intervals_test.py"
python3 -B "$R/solo_block_intervals_check.py" "$OBJDUMP" "$g/reference" "$g/half" "$BLOCK_ROOT" "$GAP_ROOT" "$SUPPLY_ROOT" "$out/booking.json"
```
