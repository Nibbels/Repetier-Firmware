# RF2000 Solo · Bis zu welchem Übergang reicht der neue Nachschub?

**Der zweite Lesezugriff vor N176 entscheidet hier über den Halt bei X 4.937.** Bei drei belegten Plätzen bleibt eine Verbindung mit 674 Schritten/s möglich. Bei zwei Plätzen setzt die Planung den Übergang auf null. In dieser zweiten Fahrt sind beim letzten X-Schritt der alten Bewegung bereits wieder sieben Plätze belegt. Mit der Freigabe bleiben sechs. Die Schlange läuft zu keinem Zeitpunkt zwischen erster und letzter X-Flanke leer.

## Sechs vollständige Fahrten

Die [Eingaben](solo_block_pair.py) bestehen aus drei Paaren mit je einem Takt Unterschied beim Sendestart. N176 ist die 162. Bewegung. Der [Prüfer](solo_block_visibility.py) rekonstruiert für alle Bewegungen die Obergrenzen der Übergänge und daraus die ganzzahligen Raten für Advance. Die Belegung für die Geschwindigkeitsplanung wird vor den beiden Prüfungen des Übergangs gelesen. Die Spalte „vor Veröffentlichung“ zählt nur die älteren Einträge. Alle Raten sind in Schritten/s angegeben.

| Fahrt | Bei Planung | Beide Prüfungen | Vor Veröffentlichung | Obergrenze N176 | X 4.899 | X 4.906 | X 4.937 |
|---|---:|---|---:|---:|---:|---:|---:|
| rate0 | 6 | 5 / 5 | 5 | 1.142 | 4.321 | 3.933 | 1.142 |
| rate1 | 5 | 5 / 5 | 5 | 990 | 4.283 | 3.892 | 990 |
| balance0 | 5 | 4 / 4 | 4 | 990 | 4.283 | 3.892 | 990 |
| balance1 | 4 | 4 / 4 | 4 | 834 | 4.250 | 3.855 | 834 |
| join0 | 3 | 3 / 3 | 3 | 674 | 4.167 | 3.764 | 674 |
| join1 | 3 | 3 / 2 | 2 | 674 | 4.167 | 3.764 | 0 |

## Ein Übergang bleibt geschützt

In join0 sind nach Veröffentlichung von N176 vier Plätze belegt. Die vordersten beiden bleiben geschützt. `MoveQueue::extendLookahead` kann die Grenze nach N175 bei X 4.937 anheben. Um zuvor auch die Grenze nach N174 bei X 4.906 zu ändern, wären mindestens fünf Plätze erforderlich. Hier bleibt als Bremsweg ab X 4.906 nur die Länge von N175 mit 31 Schritten. Die Rate beträgt folglich `isqrt(31 × 457140) = 3764`. Die [Rechnung mit dem gesamten späteren Weg](solo_block_envelope.md) ergäbe `isqrt(31 × 457140 + 674²) = 3824`. Der Unterschied betrifft bereits X 4.888 bis 4.906.

In join1 verwirft schon `MotionPlanner::updateLookahead` die Verbindung bei der zweiten Prüfung. Bei X 4.937 gehören die zwei aufeinanderfolgenden Nullaufrufe zum auslaufenden und zum neu gestarteten Eintrag. Der Halt ändert die Raten ab X 4.888. Die frühere Auswertung allein nach Leerstand erreicht für 51 Aufrufe andere Werte. In beiden Fahrten bleibt X 4.899 durch die 38 Schritte bis X 4.937 begrenzt.

## Ein weiterer Unterschied bei X 5.043

In join0 beginnt N189 bei X 5.036 mit der tatsächlich erreichten Energie 5.603.145, auch wenn am vorherigen Ende 3.196² erlaubt waren. Der reservierte Ausgang nach acht Schritten liegt bei 2.954². Die Hälfte der nach der notwendigen Änderung übrigen Energie beträgt abgerundet 267.074. Das liegt unter der Grenze von 272.691 für die Abflachung in `StepExecutor::reserveQueuedExit`. Daher bleibt die Rate bei X 5.043 auf 2.954 beschränkt. Ohne diese Regel läge sie bei 2.967. Das Abschalten der Abflachung nur in der Rechnung ändert von 217.365 Eingaben genau diese eine.

## Reichweite und Wiederholung

Der Prüfer ordnet jede Veröffentlichung dem zugehörigen Platz und den geschützten Lesezugriffen zu. Bei F5880 wird die Obergrenze zusätzlich aus der Belegung für die Planung und dem Zustand der [Nachschubschätzung](solo_block_supply.md) geprüft. Eine Wiederholung verlängert den letzten Eintrag. Von seinem Ende aus wächst der verfügbare Bremsweg rückwärts, bis entweder eine alte Grenze schon ausreicht oder die beiden geschützten Plätze erreicht sind. Der Vorwärtslauf übernimmt über jede verbundene Grenze die erreichte quadrierte Rate. Ein Halt beginnt die nächste Bewegung aus dem Stand.

Für diese Rechnung gilt die Belegung unmittelbar nach Veröffentlichung, bei einer Zusammenfassung die letzte geschützte Belegung. Die Protokolle enthalten keine einzelnen Schreibzeitpunkte für alle nachträglichen Erweiterungen der Vorschau. Die Rechnung beschreibt deshalb eine aus den Beobachtungen gebildete Vorschau. Sie beweist weder, dass jeder interne Schreibzugriff zu diesem Zeitpunkt stattfand, noch dass andere zeitliche Abläufe dasselbe Profil zulassen.

Der Abgleich verwendet die aufgezeichneten Geschwindigkeiten erst beim Vergleich. Alle 38.359 Aufrufe der sechs neuen und die 179.006 Aufrufe der 28 früheren Fahrten stimmen einschließlich Platz, X-Zähler und Verstärkung überein. Je Fahrt werden acht Änderungen der Aufrufe und vier der Planereingaben erkannt. Die bisherigen drei Eingabeverzeichnisse folgen der [ersten Rekonstruktion](solo_block_envelope.md#wiederholung).

```sh
python3 -B "$R/solo_block_visibility.py" "$PAIRS" "$BLOCK_ROOT" "$GAP_ROOT" "$SUPPLY_ROOT"
```
