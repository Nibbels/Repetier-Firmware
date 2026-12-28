# RF2000 Solo · Advance-Raten aus Weg und Geschwindigkeitsgrenzen

**Alle 179.006 Eingaben der Vorhaltberechnung in den 28 Blockfahrten lassen sich ohne die aufgezeichneten Geschwindigkeiten rekonstruieren.** Der [Prüfer](solo_block_envelope.py) benötigt dafür die [Geometrie](solo_block_geometry.md), die vom Planer veröffentlichten Obergrenzen und die Lage tatsächlicher Leerläufe. Er berechnet im Nachhinein die größte durchgehende Bewegung, die diese Bedingungen erlaubt. Erst danach vergleicht er das Ergebnis mit den Aufrufen von `updateAdvanceSteps`.

## Weshalb X 4.899 auf die Pause reagiert

Nach der X-Flanke 4.899 verbleiben in G1 160 sieben X-Schritte. G1 161 fügt 31 hinzu. Bis zum Übergang bei X 4.937 sind es also 38. Die X-Beschleunigung beträgt ganzzahlig 228.570 Schritte/s² bei 1.500 mm/s² und 152,38 Schritten/mm. Die E-Grenze von 6.000 × 280 schränkt die X-Beschleunigung in diesen Profilen nicht ein. Der größtmögliche Unterschied der quadrierten Raten pro X-Schritt beträgt damit 457.140.

| F5880 und [Pausenfolge](solo_block_supply.md) | Bedingung ab X 4.937 | Bindender Wert bei X 4.899 | Rate in Schritten/s |
|---|---|---:|---:|
| Ursprüngliche Folge, beide Programme | G1 162 erlaubt 4.752 | 4.752² aus G1 160 | 4.752 |
| 400 ms, beide Programme | Leerlauf | 38 × 457.140 | 4.167 |
| last, Referenz | G1 162 erlaubt 1.291 | 1.291² + 38 × 457.140 | 4.363 |
| last, halber Zuschlag | G1 162 erlaubt 1.437 | 1.437² + 38 × 457.140 | 4.408 |

Die Rate ist die abgerundete Quadratwurzel. Mit dem Faktor 152 liegt die [Grenze für zehn Schritte Vorhalt](solo_block_lead.md) bei 4.312 Schritten/s für positiven Saldo. Bei 400 ms fällt die Rate darunter. Die Rate allein bestimmt weder die E-Richtung noch den Zeitpunkt eines Pulses.

## Rekonstruktion aus den 256 Bewegungen

1. Je Zeile gilt das am passenden Warteschlangenplatz veröffentlichte `vMax`. Die Anlaufeinträge beim Füllen einer leeren Queue haben eigene Plätze. Bei den insgesamt 568 Wiederholungen ohne neue Veröffentlichung bleibt der vorherige Platz mit derselben Geometrie, Verstärkung und Obergrenze maßgeblich. Jede Wiederholung behält eine eigene Wegstrecke.
2. An einer gemeinsamen Grenze beginnt die Rechnung mit dem kleineren Quadrat der beiden Obergrenzen. Start und Ende sind stationär. Nur bei beiden 400-ms-Fahrten fällt die Belegung während der Bewegung auf null. Die Rechnung setzt dort die Grenze bei X 4.937 auf null. Der auslaufende Auftrag und der Wiederanlauf haben jeweils einen eigenen Aufruf mit null. Diese Trennung lässt sich an der Position des Leerstands erkennen. Weitere innere Halte wären gesondert einzutragen.
3. Im Vorwärtsdurchlauf darf der nächste Grenzwert höchstens um 457.140 × Zeilenlänge über dem vorigen liegen. Der Rückwärtsdurchlauf begrenzt entsprechend die Bremsung. Jede dieser Schranken folgt aus derselben maximalen Änderung pro Schritt. Auf der linearen Strecke liefern die beiden Durchläufe den kleinsten aller von links und rechts kommenden Deckel und damit die größte zulässige Folge.
4. Nach k Schritten einer Zeile der Länge n ist das Quadrat der Rate höchstens das Minimum aus `vMax²`, linkem Grenzwert plus `457140 × k` und rechtem Grenzwert plus `457140 × (n − k)`. Erst jetzt wird die Wurzel abgerundet. Ein erneutes Quadrieren der bereits abgerundeten Randrate kann einen Teil der über die Segmentgrenze übertragenen Energie verlieren.

Das Verfahren folgt den Grenzen in `MotionPlanner::prepareAcceleration`, `StepExecutor::reserveQueuedExit` und `queuedNextBoundary`. Die Prüfung für kleine Geschwindigkeitsspitzen greift rechnerisch an 473 Paaren rekonstruierter Randwerte. In 338 Fällen benötigt schon die Änderung zwischen den beiden Enden die volle Beschleunigung oder Bremsung. In 135 Fällen liegt das höhere Ende bereits an der Obergrenze. Dort bleibt kein Platz für eine weitere Spitze.

Die Rekonstruktion prüft je Aufruf die Position relativ zu den X-Flanken, die Zuordnung zum Timer1-Aufruf, den Platz, den Faktor und die Rate. Jeder X-Flanke folgt ein passender Aufruf im selben Timer1-Durchlauf. Der Start und die beiden Wiederanläufe werden getrennt erfasst. An kontinuierlichen Übergängen gilt der Faktor der neuen Zeile. Die beobachteten Raten stimmen mit den Wurzeln überein. Das belegt keine Gleichheit aller internen Energiezustände.

## Nur ganzzahlige Randraten behalten

Für einen zweiten Vergleich wird an jeder Grenze nur die ganzzahlige Wurzel r der rekonstruierten Energie behalten. Dann ist jede Energie von r² bis (r+1)² − 1 zunächst möglich. Die Eintritts- und Austrittsraten jeder Zeile einschließlich der Wiederholungen bleiben hierbei fest. Bei einem Leerlauf bleiben beide Nullaufrufe erhalten.

- `bounds(d)` setzt für das Zeileninnere die unteren und oberen Grenzen getrennt in die Minimumformel ein. An 14.264 der 171.808 inneren Stellen sind zwei benachbarte Raten möglich. Bei 23 davon unterscheiden sich der ganzzahlige Anteil des Q16-Produkts oder das Vorliegen eines Rests.
- `bounds(d,tight=True)` schneidet die Bereiche mit den benachbarten Obergrenzen und überträgt zusätzlich alle Unter- und Obergrenzen in beide Richtungen. Es bleiben 618 offene Ratenpaare. Keines ändert den ganzzahligen Anteil oder den Test auf einen Rest. Bei X 4.899 bleibt nur im Referenzfall last die Wahl zwischen 4.362 und 4.363. Beide liefern bei positivem Saldo zehn Schritte Vorhalt.
- `exact(d)` liefert die vollständige Rekonstruktion. Alle drei Ausgaben haben die Reihenfolge der aufgezeichneten Aufrufe.

Diese Bereiche variieren den nicht aufgelösten Rest im beschriebenen Bewegungsmodell. Eine andere Veröffentlichung, ein geänderter Nachschub, eine Geschwindigkeitsreduktion oder ein Halt trotz belegter Queue kann schon die Randraten verändern. Der Planer der Firmware kennt die Zukunft nur im Rahmen des tatsächlich sichtbaren Puffers. Die Übereinstimmung in diesen Fahrten ist kein allgemeiner Nachweis seiner Vorausschau.

## Wiederholung

Die [drei geprüften Serien](solo_block_jitter.md#wiederholung) in je einem Ordner mit den Unterverzeichnissen `reference` und `half` bereitstellen. Die Prüfung kontrolliert die Serienprüfsummen und verwirft acht Änderungen je Fahrt, insgesamt 224. Sie braucht keine neue Simulation.

```sh
python3 -B "$R/solo_block_envelope.py" "$BLOCK_ROOT" "$GAP_ROOT" "$SUPPLY_ROOT"
```
