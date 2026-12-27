# Solo · Was bleibt bei mehreren Schritten je Timer1-Aufruf?

**Zwei Schritte reichen bei den beobachteten Kosten mit Extrusion selbst bei kostenlosem Wiederanlauf nicht aus.** Der günstigste der drei untersuchten Einsprünge verfehlt das Zeitbudget um 33.649 CPU-Takte. Ein zweites, unabhängiges Hindernis ist der Zeitpunkt des Einsprungs. Wer vor dem erneuten Eintritt in den inneren Schrittpfad bis zum bisherigen Anker plus Sollperiode wartet, verliert danach noch mindestens 212 Takte bis zum X-Anstieg mit E.

Geltungsbereich sind die [drei Rampen](solo_ramp.md) auf RF2000-X44, Arduino #2995, `1b16d032`, im AVR-Modell. Nach deren Vorbereitung und der [Timer0-Prüfung](solo_timer_chunks.md) mit denselben Variablen und aktiven Assertions ausführen.

```sh
python3 -B "$R/solo_group_floor.py" "$CURRENT" "$ARDUINO" "$out/ramp/booking.json" "$out/ramp"
```

Der [Prüfer](solo_group_floor.py) wiederholt die Rampenprüfung und wertet die verknüpften Interruptgraphen mit den [AVR-Kosten je Kante](edge_floor.py) aus. Alle Zeiten sind CPU-Takte. Die folgenden Rechnungen haben verschiedene Voraussetzungen. Ihre Verluste werden nicht addiert.

## Gemessene Eigenzeit pro normalem Schritt

Von der Auswahl bei X-Index 488 bis vor die Auswahl bei Index 2.558 ergeben sich 2.070 Aufrufe. Eingeschobene Dienste zählen separat. Q ist der Eintritt in `performQueueMove` bei `0x313ca`, M der in `performMove<1>` bei `0x2d1f8`, L das erste SEI nach dessen Prolog bei `0x2d212`. Der Kontrollfluss bis L kostet ab Q auf jedem erfolgreichen Weg 73 Takte. Das Setzen von X endet bei `0x2d660`.

| Weg | dry | wet und split |
|---|---:|---:|
| Timer1-Auswahl bis Q | 265 | 265 oder 267 |
| Q bis M, M bis L | 48 + 25 | 48 + 25 |
| L bis X | 124 | 252, bei E-Buchung 382 |
| X bis Eintritt in updateAdvanceSteps | 217 | 217 |
| Von dort bis zur Übergabe der Periode bei 0x2d9c0 | 191 | 271 |
| Übergabe bis Ankeraddition bei 0x2dc54 | 11 | 11 |
| Addition bis Rückkehr bei 0xe8d0 | 35 | 35 |
| Rückkehr bis zum letzten TOP-Schreiben und weiter bis RETI | 27 + 78 | 27 + 78 |

Ab der positiven Periode belegt die gemessene Zeit von 73 Takten bis zum TOP-Schreiben genau die Summe der drei verknüpften Mindestwege 11, 35 und 27. Vier Z-Korrekturen verteuern X bis zum Advance-Eintritt dreimal auf 500 und einmal auf 512. Bei split kostet die anschließende Strecke zur Periodenübergabe 489-mal 292 statt 271. Beim eigentlichen Segmentwechsel gelten ab X die Teilzeiten 982, 1.295, 78 und 78 bis RETI mit Übergabe an `0x2cf98`. Der Prüfer summiert alle Fälle inklusive der ersten neuen Periodenberechnung zurück zur Timer1-Eigenzeit.

## Bedingte CPU-Rechnung ohne Wartezeit

Betrachtet werden jetzt **2.071 X-Flanken** von Index 488 bis 2.558 einschließlich. Zwischen ihnen liegen 2.070 Intervalle und bei höchstens g Schritten je Aufruf mindestens `floor(2070/g)` Aufrufwechsel, auch mit angeschnittenen Gruppen. Jeder Abstand enthält den hinteren Teil des alten und den vorderen Teil des nächsten Schritts. Die Rechnung verlangt mindestens die jeweiligen normalen Teilkosten aus der Tabelle. Für Z, neue Perioden und den Segmentwechsel wird kein Aufpreis verlangt. Schleife, Prüfungen, Wartezeiten, UART und Vordergrund sind kostenlos angesetzt.

| Wiederholung | Je Abstand dry / mit E | Zusätzlich je Aufrufwechsel |
|---|---:|---:|
| Q bis Rückkehr | 651 / 859 | 370 |
| M bis Rückkehr | 603 / 811 | 418 |
| L bis unmittelbar vor die Ankeraddition | 543 / 751 | 478 |

Die 153 E-Basisbuchungen nach dem ersten bis einschließlich des letzten X-Anstiegs kosten zusätzlich je 130. Der Vorhalt ist an beiden Rändern 21. Mit höchstens drei Schritten Zuwachs des offenen Saldos müssen mindestens 150 E-Pulse innerhalb des Fensters liegen. Dies ist eine Annahme für den Vergleich. In beiden ursprünglichen E-Fahrten sind es 152. Kein COMPA kann eine X-Flanke umschließen. Pro pulsgebendem COMPA werden über den Weg durch `0xda44` nur 195 Takte verlangt.

In einem Fenster von 2.219.040 Takten bei regulärem durchgehendem Timer0-Raster bleiben nach Abzug der letzten zwei möglichen unvollständigen Dienste mindestens 539 COMPB und 133 Überläufe. Bei einem kürzeren X-Verlauf wird dasselbe Zeitfenster mit weiterlaufendem Raster angesetzt. Die Untergrenzen aus den Graphen betragen einschließlich fünf Takten Eintritt, drei für JMP und fünf für RETI jeweils 232 und 80. Der private Heizungszähler steigt je B um zwei. Bit 2 ist in jeder Viererfolge zweimal gesetzt, daher führen mindestens 269 der 539 B durch die Tastenabfrage bei `0xe14a` und kosten mindestens 301 statt 232. Zusammen sind das mindestens 154.249 Takte ohne E und 183.499 mit E.

| g | Mindestens so viele Wechsel | Rest dry bei L | Rest mit E bei Q | Rest mit E bei M | Rest mit E bei L |
|---:|---:|---:|---:|---:|---:|
| 1 | 2.070 | −48.679 | −528.379 | −528.379 | −528.379 |
| 2 | 1.035 | 446.051 | −145.429 | −95.749 | −33.649 |
| 3 | 690 | 610.961 | −17.779 | 48.461 | 131.261 |
| 4 | 517 | 693.655 | 46.231 | 120.775 | 213.955 |

Positive Reste sind Obergrenzen für noch bezahlbare Arbeit. Falls außerdem jeder X-Abstand mindestens 1.072 Takte betragen muss, kostet der unveränderte Aufrufwechsel mit E schon in Eigenzeit mindestens 1.229 Takte. Selbst bei g = 4 verbleiben dadurch mindestens `517 × 157 = 81169` Takte über dem Soll. Diese Teilkosten sind beobachtungsabhängig.

## Getrennter Graphnachweis bei unverändertem Anker

Hier gehen keine gemessenen Normalpreise ein. Für einen fortgesetzten X-Auftrag ohne nominales Z liegen zwischen X und dem frühesten Lesen des Ankers mindestens 27 Takte. Beginnt der nächste Schritt frühestens bei Anker plus 1.072, fehlen danach ab L mindestens 124 Takte ohne E oder 212 mit E. Ab dem ersten Timer1-Rumpfbefehl sind es mindestens 383 oder 471. Die E-Variante verwendet die geprüften Zweige des gesperrten Richtungszugriffs. Der Außenwechsel addiert damit für beide Untergrenzen 259 Takte. Eintritt, inklusive Zählung des TOP, eingeschobene Dienste und weitere Wartezeit bleiben unberechnet. Bei split entfallen vorsichtshalber ein ganzer Abstand und ein Wechsel aus der Mindestzeit.

| g | Höchstens dry in mm/s | Höchstens wet in mm/s | Höchstens split in mm/s |
|---:|---:|---:|---:|
| 1 | 70,85 | 66,88 | 66,91 |
| 2 | 77,63 | 72,89 | 72,93 |
| 3 | 80,19 | 75,14 | 75,18 |
| 4 | 81,54 | 76,33 | 76,37 |

Die Geschwindigkeiten sind gerundet, mit 152,38 Schritten/mm und 16 MHz. Vorausgesetzt sind die jeweiligen verknüpften Wege, gültige Anker, intakte Vergleiche und eine durchgehende Bewegung. Jede Änderung von Einsprung, Zeitabzug oder Binärbild braucht eigene Nachweise. Elektrische und mechanische Grenzen, Extruderfolge, Z, Abbruch, Bedienfristen und Vordergrund bleiben gesondert zu prüfen. `releaseProof=False`.
