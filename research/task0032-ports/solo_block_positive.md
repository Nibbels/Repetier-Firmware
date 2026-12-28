# RF2000 Solo · Abstand bis zum nächsten E-Vorwärtspuls

**Im F5880-Mischprofil dürfen unter den unten genannten Bedingungen höchstens 216 weitere X-Flanken ohne E-Vorwärtspuls auftreten.** Erreicht die Fahrt eine 217. weitere X-Flanke, muss davor schon mindestens ein positiver E-Puls gekommen sein. Bei einem früheren Druckende begrenzt die Rechnung lediglich den verbleibenden Weg. Beim Start mit ausgeglichenem Saldo und Vorhalt null sind höchstens zehn X-Flanken bis zum ersten positiven Puls möglich.

| Annahmen für die 256 G1 auf #2995 | Höchstens X-Flanken ohne positiven E-Puls | Davon beim Start höchstens |
|---|---:|---:|
| Nur die maximale Rate, ohne Zeitgutschrift für den Eintritt | 342 | 27 |
| Änderung des Ratenquadrats bis 457.140 pro X, ohne Gutschrift | 209 | 10 |
| Gleiche Änderung mit 338 Takten für den Eintritt | 209 | 10 |
| Mit Übergangsfehler bis insgesamt 480.000 pro X und 338 Takten für den Eintritt | 216 | 10 |

Es gelten die [Bedingungen für den E-Saldo](solo_block_service.md), insbesondere die feste X-Geometrie mit 734 positiven Grundbuchungen, Vorhalt 0 bis 34, Verstärkung 147 bis 152, Timer1-Anker und ununterbrochener E-Dienst bei I = 36. Positive ECMP-Zusatzbuchungen und Rückpulse dürfen auftreten. Ein stationärer Übergang darf zwei Nullaufrufe und eine beliebig lange Pause enthalten. Vorausgesetzt bleiben die jeweilige Energiegrenze über den Übergang und unveränderte Zuständigkeit. Es folgt keine Zeitgrenze bei ausbleibendem Nachschub, keine Garantie über das Schicksal einer einzelnen Anforderung und keine mechanische Toleranz.

## Weshalb ein hoher Vorhalt die Lücke begrenzt

1. Unmittelbar nach einem Vorwärtspuls bei X-Index **i** ist der offene Saldo p mindestens null. Bei Vorhalt h gilt daher für q = p − Vorhalt die Grenze q ≥ −h. Ohne weiteren Vorwärtspuls erhöhen Grundbuchungen, positive Zusatzbuchungen und Rückpulse diesen Wert. Änderungen des Vorhalts lassen q unverändert.
2. Zwischen X-Index i und einem späteren Index k liegen mindestens B Grundbuchungen mit Indizes strikt zwischen i und k. Für p ≤ 1 darf der Vorhalt bei k deshalb höchstens 1 + h − B betragen. Beim Start zählt die erste Grundbuchung bei Index null mit.
3. Ein hoher Anfangsvorhalt erlaubt keine beliebig niedrige Anfangsenergie. Bei h > 0 muss die ganzzahlige Rate mindestens `floor((h−1) × 65536 / 152) + 1` betragen. Umgekehrt bedeutet Vorhalt höchstens l eine Energie unter `ceil((l+1) × 65536 / 147)²`. Für den Wechsel zwischen diesen Grenzen stehen höchstens k − i + 1 Energieänderungen zur Verfügung. Ein Vorhalt kann noch zur jeweils vorherigen X-Flanke gehören.
4. Ab dem letzten Wechsel zu p ≥ 2 muss der nächste positive Puls spätestens nach 19.585 Takten folgen, sofern p ≥ 2 bleibt. Der [Prüfer](solo_block_positive.py) lässt an jedem noch erreichbaren Index k eine neue Frist zu, falls p ≤ 1 dort rechnerisch möglich ist. Für das erste angebrochene Intervall und den ersten Schritt jeder G1 zählt er null Takte. Für weitere X-Flanken begrenzt der zuletzt mögliche kleine Vorhalt auch die Geschwindigkeit. Ein Puls genau an einer Grenze darf erst danach zählen.
5. Die Rechnung beginnt für jeden X-Index und jeden Vorhalt separat. Jede Verlängerung behält den weiter entfernten Endpunkt. Damit können auch unvereinbare Möglichkeiten zusammenkommen. Die Zahlen sind Obergrenzen. Der höchste Wert bei 480.000 ergibt sich in der Rechnung ab Index 2.399 mit Vorhalt 22.

## Gegenprüfung

Ein zweiter Durchlauf zählt die Grundbuchungen und die verbleibenden Intervalle für alle 140 Maximalfälle einzeln. In den [23 vollständigen F5880-Fahrten der Referenz](solo_block_stop_intervals.md) liegt das beobachtete Maximum jeweils bei 73 X-Flanken zwischen den positiven E-Pulsen bei X 1.472 und 1.545. Diese Beobachtung geht in keine der Grenzen ein.

Die letzten vier Argumente sind nur für den Vergleich mit den Fahrten nötig. Die Umgebung entspricht der [Dienstrechnung](solo_block_service.md) mit den [Eingabeordnern der Intervallprüfung](solo_block_stop_intervals.md#wiederholung).

```sh
python3 -B "$R/solo_block_positive.py" "$CURRENT" "$ARDUINO" "$BLOCK_ROOT/reference" "$GAP_ROOT/reference" "$SUPPLY_ROOT/reference" "$p"
```
