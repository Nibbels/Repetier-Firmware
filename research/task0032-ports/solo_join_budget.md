# RF2000 Solo · Gemeinsame Zeitrechnung vor N238 und N239

Bei 275 ms Sendepause fehlen für zwei durchgehende Übergänge in der Rechnung mit fester Vorgeschichte mindestens **11.099 eigene Takte bis zur Prüfung von N238 und insgesamt 15.723 bis zur Prüfung von N239**. Die Beträge dürfen weder addiert noch unabhängig voneinander bewertet werden. Schon vor der ersten Prüfung eingesparte Zeit bleibt auch für den zweiten Übergang verfügbar.

## Ein gemeinsamer Anfang

Der [Prüfer](solo_join_budget.py) verwendet die [151 unveränderten Aufzeichnungen](solo_dual_cost.md) bei 271 bis 277 ms Pause. Er zählt ab dem letzten Paketbyte von N238 ausschließlich die Takte des Hauptprogramms. Timer1 schützt die ersten zwei Plätze. Die zweite Belegungsprüfung muss daher vor dem Ausscheiden von N235 bzw. N236 beginnen. Zwischen dem Eintritt in den freigebenden Interrupt und der eigentlichen Freigabe läuft kein Vordergrundbefehl.

Die Rechnung hält die gemessenen Intervalle aller Interrupts, die Freigabezeitpunkte und den jeweiligen Aufwand vor beiden Befehlsaufrufen fest. Für beide Planungen verwendet sie den **erfolgreichen** Pfad. Die Eigenzeiten ab Befehlsaufruf bis zur zweiten Belegungsprüfung stimmen bei allen erfolgreichen Übergängen der jeweiligen Zeile überein. Nach erfolgreicher Prüfung von N238 folgen bis zur Veröffentlichung noch 497 Takte. Der früh verworfene Pfad braucht weniger Arbeit. Das gemessene Zeitfenster vor N239 beginnt also im abgewiesenen Fall früher, als es bei erfolgreicher Verbindung beginnen würde.

| Abschnitt bei 275 ms | Eigene Takte | Summe seit letztem Byte von N238 |
|---|---:|---:|
| Bis zum Aufruf von N238 | 6.117 | 6.117 |
| Bis zur zweiten Prüfung von N238 | 24.971 | 31.088 |
| Bis zur Veröffentlichung von N238 | 497 | 31.585 |
| Bis zum Aufruf von N239 einschließlich Wartungsrunde | 29.536 | 61.121 |
| Bis zur zweiten Prüfung von N239 | 24.697 | 85.818 |

Bis zu den beiden Freigaben sind 19.990 und 70.096 Takte nutzbar. Die zweite Grenze ergibt sich unabhängig auch aus 26.778 Takten bis zur tatsächlichen Veröffentlichung plus 43.318 bis zur Freigabe. Die Zeit für beide Belegungsprüfungen wird jeweils nur bis zum Beginn des zweiten Lesebefehls gerechnet. Bei Gleichstand ist kein Vordergrundtakt mehr übrig, in dem das Lesen beginnen könnte.

Mit Einsparungen von `u` und `v` bei N238 und N239 muss hier daher `31088 − u < 19990` und `85818 − u − v < 70096` gelten. Wenn bei N238 genau 11.099 Takte eingespart werden, bleiben 4.624 bei N239. Der Test variiert beide Grenzen um einen Takt. Das letzte Byte von N239 liegt 14.080 CPU-Takte hinter dem von N238. Selbst bei vollständig kostenloser Arbeit von Befehlsaufruf bis Eintritt in `prepareCheckedMove` läge die erfolgreiche Veröffentlichung von N238 frühestens 16.687 eigene Takte nach dem ersten Paketende. Auf die Leitung muss die Rechnung an dieser Stelle nicht zusätzlich warten.

## Was eine lokale Einsparung im Raster bewirken könnte

Die beiden Spalten rechts zählen erfüllte Zeitbedingungen im Modell. Die erste Zeile reproduziert die beobachteten Übergänge. In 16 erfolgreichen Fällen endet die Spur nach der zweiten Veröffentlichung vor der Freigabe von N236. Die Rechnung verwendet dort ausschließlich den belegten Anteil der Reserve. Kein abgewiesener Fall ist abgeschnitten.

| Abzug N238 | Abzug N239 | Erste Verbindung | Beide Verbindungen |
|---:|---:|---:|---:|
| 0 | 0 | 38 | 17 |
| 3.255 | 0 | 61 | 34 |
| 3.255 | 3.256 | 61 | 61 |
| 11.881 | 11.827 | 103 | 103 |

Die mittleren Zeilen setzen die Größenordnung der [isolierten Einsparungen](solo_prepare.md) an. Die letzte Zeile streicht rechnerisch den gesamten Aufwand ab Aufruf bis `prepareCheckedMove`. Selbst dann bleiben 48 erste Übergänge außerhalb des Zeitfensters. Das ist eine Grenze für die untersuchte Abkürzung, keine Empfehlung, Prüfungen oder Dienste zu entfernen.

Weder spätere Freigaben noch eine geänderte Aufteilung der Interrupts oder der laufenden Dienste sind in diesem Vergleich zugelassen. Tatsächlich ändert eine schnellere Planung auch die Schätzung und den Verbrauch des Vorrats. Das [vollständig nachgespielte Programm](solo_prepare.md#vollständiger-lauf-ab-anwendungsstart) hielt bei 275 ms weiterhin zweimal an. Die Tabelle sagt keine Erfolgsquote für ein anderes Programm voraus.

## Wiederholung

Die [Eingaben der Einzelrechnung](solo_dual_cost.md#wiederholung) einschließlich der beiden Raster und der Vordergrundspur verwenden. Der Prüfer führt die ursprünglichen Vergleiche und die Kontrolle aller Prüfsummen erneut aus.

```sh
python3 -B "$R/solo_join_budget.py" "$OBJDUMP" "$g/reference" "$rx/stop275.json" "$rx/dual" "$rx/join" "$rx/costs"
```
