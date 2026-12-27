# RF2000 Solo · Rechenzeit bis zum geschützten Vorgänger

Bei 275 ms Pause fehlt beiden Bewegungen Zeit. N238 hat selbst ab Ankunft des letzten Bytes nur 19.990 Takte außerhalb der Interrupts bis N235 ausscheidet. Die Strecke vom Befehlsaufruf bis zur ersten Prüfung beansprucht 20.303 Takte. Für N239 steht mehr Zeit zur Verfügung, aber eine regelmäßige Wartungsrunde fällt zwischen die beiden Befehle.

## 275 ms Sendepause

Die Zahlen sind eigene Takte des Hauptprogramms im [unveränderten Raster](solo_dual_join.md), ohne verschachtelte Interrupts. Ausgangspunkt ist das spätere Ereignis aus letztem Byte auf der Leitung und Veröffentlichung des vorigen Befehls. Bei N238 ist das die Byteankunft, bei N239 die Veröffentlichung von N238. Das Zeitfenster endet, sobald der Vorgänger unter die zwei geschützten Einträge fällt. Ab Eintritt in den dafür zuständigen Timer1-Aufruf bleibt bis zum Freiwerden des Platzes kein Takt im Hauptprogramm.

| Abschnitt | N238 | N239 |
|---|---:|---:|
| Insgesamt bis zur Schutzgrenze | 19.990 | 43.318 |
| Davon vor Aufruf von `executeGCode` | 6.117 | 29.536 |
| Ab Befehlsaufruf verfügbar | 13.873 | 13.782 |
| Bis `prepareCheckedMove` verbraucht | 11.881 | 11.827 |
| Ab dort noch verfügbar | 1.992 | 1.955 |
| Ab dort bis zur ersten Prüfung benötigt | 8.422 | 8.444 |
| Bereits zur ersten Prüfung fehlend | **6.430** | **6.489** |
| Zusätzlicher Aufwand bis zur zweiten Prüfung in den Fällen, die sie erreichen | 4.668 | 4.426 |

Von den 29.536 Takten vor N239 verbraucht `checkForPeriodicalActions` 23.302. Darin enthalten sind 12.008 für den Temperaturdienst, 4.069 für die Z-Korrektur, 1.196 für die Kraftmessung und 2.251 für `loopFeatures`. Die serielle Verarbeitung nach der Wartungsrunde kostet weitere 5.086. Die Zeitanteile der Funktionen schließen Unteraufrufe und den Aufrufbefehl ein. Das Weglassen eines ganzen Dienstes wäre keine zulässige Zeitersparnis.

## Alle 151 Sendestarts

| Ergebnis | N238 | N239 |
|---|---:|---:|
| Schutzgrenze vor dem Befehlsaufruf erreicht | 1 | 4 |
| Schon bei der ersten Prüfung verworfen, einschließlich der vorigen Zeile | 84 | 105 |
| Erst bei der zweiten Prüfung verworfen | 29 | 29 |
| Fehlende eigene Takte bei diesen 29 Fällen | 173–4.595 | 18–3.971 |
| Beide Prüfungen bestanden | 38 | 17 |
| Vollständiger Temperaturdienst im beobachteten Abschnitt | 30 | 151 |

Bei 51 Sendestarts reicht für N238 die Zeit ab dem letzten Byte selbst ohne Vorarbeit nicht für den gemessenen Weg ab Befehlsaufruf bis zur ersten Prüfung. Setzt man zusätzlich die 4.668 Takte der tatsächlich ausgeführten Paarrechnung an, sind es 81. Die Rechnung hält die Interruptzeiten und den bisherigen Zweig fest. Sie sagt nicht voraus, wie sich andere Ausführungskosten auf die nächste Bewegung auswirken. Das zeigt der [Vergleich mit beschleunigter Vorbereitung](solo_prepare.md).

Der [Beobachter](solo_dual_cost_run.py) prüft jede der 151 Teilfahrten auf vollständige Übereinstimmung mit der bisherigen Aufzeichnung und den ungeteilten 500-ms-Lauf auf seine Prüfsumme. Der [Prüfer](solo_dual_cost_check.py) gleicht die Takte aller Vordergrundbefehle bis zur Veröffentlichung von N239 mit den Unterbrechungen ab. Er ordnet Unteraufrufe über die tatsächlich ausgeführten Aufruf- und Rücksprungbefehle zu. Bei 16 erfolgreichen Verbindungen vor N239 liegt die Schutzgrenze nach Aufzeichnungsende. Dafür gilt nur die bis zur Veröffentlichung beobachtete Untergrenze der Reserve. Kein abgewiesener Fall ist abgeschnitten.

## Wiederholung

Die [beiden Raster](solo_dual_join.md#umfang-und-wiederholung) und die [lokal binärgleiche Referenz](solo_rate.md#wiederholung) vorbereiten. `$rx/costs` muss neu sein. Die PC-Daten bleiben lokal. Für die Textsektion, die Eingangsspuren und das Ergebnis sind Prüfsummen gebunden. `releaseProof=False`.

```sh
set -eu
pypy3 -B "$R/solo_dual_cost_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$rx/stop275.json" "$rx/dual/grid.jsonl" "$rx/costs"
python3 -B "$R/solo_dual_cost_check.py" "$OBJDUMP" "$g/reference" "$rx/stop275.json" "$rx/dual" "$rx/join" "$rx/costs"
```
