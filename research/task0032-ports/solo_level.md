# Solo · Queue-Entscheidung auf level ohne früheren Vergleich

**Nur `levelinline` liegt in dieser Serie mit der Timer1-Eigenarbeit unter der [bisherigen Obergrenze](solo_due.md#was-selbst-bei-idealer-planung-fehlt).** Bei gemessenem Timer0-Aufwand fehlt selbst ohne UART und Hauptschleife noch Zeit. Die lange Fahrt mit dieser Variante erreicht 62,893 statt 98 mm/s. Bei der Sendepause treten fünf zusätzliche E-Rückpulse auf.

Der [lokale Versuch](solo_level_build.py) geht von [level](solo_due.md) auf RF2000-X44 aus. `levelreuse` ändert nur HAL.cpp. Die [Entscheidung über Bremsen und Pause](solo_dispatch.md) wird bei aktiver Zeile innerhalb derselben Interruptsperre wiederverwendet. `levelinline` erzwingt zusätzlich in PrintJob.h das Einbetten von `stopBraking()` an allen Aufrufstellen. Beide Bilder behalten einen X-Schritt pro Timer1-Aufruf und den unveränderten Vergleichszeitpunkt von `level`. Der Flashbedarf steigt von 248.106 auf 248.114 und 248.204 Byte. Alle drei belegen 5.594 Byte statisches SRAM.

## Fahrten bei F5880

Der [Prüfer](solo_level_check.py) bindet das Programm, die Queue-Schreiborte und alle sechs Messdateien je Bild. Die drei 20-mm-Fahrten umfassen jeweils 2.070 innere X-Abstände ohne E, mit E und auf zwei G1 verteilt mit E. Die 80-mm-Fahrt umfasst 10.190 innere X-Abstände mit E. Die Taktangaben gelten für diesen langen Ausschnitt.

| Bild | 20 mm in mm/s | 80 mm in mm/s | Timer1 bis X steigt | Timer1 nach X-Anstieg | Takte außerhalb der IRQ | Gesamtdauer in Takten |
|---|---:|---:|---:|---:|---:|---:|
| level | 66,473 / 61,206 / 61,210 | 61,232 | 5.443.514 | 4.917.858 | 5.431.738 | 17.473.720 |
| levelreuse | 67,901 / 62,216 / 62,178 | 62,216 | 5.178.574 | 4.917.858 | 5.443.175 | 17.197.542 |
| levelinline | 68,690 / 62,929 / 62,840 | 62,893 | 5.035.914 | 4.775.198 | 5.557.657 | 17.012.226 |

Bei `levelreuse` sinkt der Aufwand vor der X-Flanke um genau 26 Takte pro Abstand. Der Rückweg bleibt gleich lang. Bei `levelinline` entfallen pro Abstand 40 Takte bis zur X-Flanke und 14 auf dem Rückweg. Der Zeitgewinn von 550.260 Timer1-Takten verkürzt die Messung um 461.494 Takte. Außerhalb aller Interrupts bleiben insgesamt 125.919 Takte mehr.

Bei der ungeteilten 20-mm-Fahrt mit E auf `levelreuse` treffen der Timer0A-Vergleich und das erste Löschen des Flags in Takt 119.516.593 zusammen. Bereits seit 119.483.825 ist ein Flag gesetzt. Der [Lauf](solo_level_run.py) prüft beide Reihenfolgen im gesperrten Zustand. Beide löschen das alte Flag. Nur in einer Reihenfolge bleibt das neue Ereignis bis zum zweiten Löschen sichtbar. Nach 24 Takten stimmen die für die Fortsetzung relevanten Zustände überein. Das nächste Ereignis folgt in Takt 119.516.785.

## Zeitbedarf bei 10.190 × 1.072 Takten

Die [unveränderte IRQ-Inventur](solo_level_inventory.py) lehnt beide Bilder wie die Basis bei `queuedOnRamp=false` ab. Die gesonderte Prüfung der verlagerten Timer0-Graphen ergibt dieselben Mindestkosten von 195 Takten über den E-Schritt, 232 bzw. 301 für COMPB und 80 für den Überlauf. Unter den bisherigen Voraussetzungen benötigt Timer0 mindestens 908.351 Takte. Für Timer1 bleiben 10.015.329 der 10.923.680 Takte. Die Differenz ist Timer1-Eigenarbeit minus dieser Grenze. Ein negatives Ergebnis bedeutet rechnerischen Spielraum.

| Bild | Timer1 gemessen | Timer0 gemessen | Differenz | COMPB und Überlauf im Zielfenster | Fehlende Takte mit gemessener Last |
|---|---:|---:|---:|---:|---:|
| level | 10.361.372 | 1.678.973 | +346.043 | 872.877–873.797 | 592.193–593.113 |
| levelreuse | 10.096.432 | 1.656.420 | +81.103 | 872.977–873.797 | 327.353–328.173 |
| levelinline | 9.811.112 | 1.641.942 | −204.217 | 872.977–873.797 | 42.033–42.853 |

Die [Auswertung](solo_level_budget.py) findet im langen Ausschnitt jeweils 749 E-Buchungen im Abstand von 13 oder 14 X-Schritten. An beiden Grenzen ist der Saldo null und COMPA gesperrt. Der Vorhalt bleibt bei 21 Schritten. Auf jede Buchung folgt ein Pulsdienst mit 231 Takten und ein Abschaltdienst mit 145 Takten, zusammen 281.624 Takte. Die Abschaltung endet immer vor der folgenden Buchung oder dem rechten Rand.

Für die letzten zwei Spalten zählt der Prüfer die COMPB- und Überlaufzeiten in allen 10.923.680 Takte langen Fenstern der längeren Messung. Überlappungen am Rand zählen anteilig. Das Minimum und Maximum liegen an Fenster- oder Dienstgrenzen. 18.434 kurze Kontrollfälle vergleichen die Rechnung mit direktem Abzählen. Zur periodischen Last kommen die 749 gemessenen Paare und die gesamte Timer1-Eigenarbeit hinzu. UART und Hauptschleife zählen mit null. Bei anderer Zeitplanung können sich Dienstpfade und Phasen ändern. Die gesonderte [bedingte Untergrenze für Timer0](solo_steady_timer0.md) beschreibt, welche Dienste auch bei einer geänderten Zeitplanung anfallen müssen.

## Nachschub mit 256 G1

Jeweils links durchgängig und rechts mit 275 ms Sendepause vor N238. Das X-Tempo gilt für 7.709 Abstände. Die Streuung ist der Variationskoeffizient über 245 überlappende Fenster zu acht Zeilen. Die maximale E-Wartezeit zählt ab dem zweiten Schritt.

| Bild | X in mm/s | Streuung in % | Rückpulse | E-Wartezeit in Takten | Minimale Belegung bis N238 |
|---|---:|---:|---:|---:|---:|
| level | 32,045 / 30,061 | 12,1241 / 17,7436 | 7 / 18 | 35.597 / 51.722 | 39 / 1 |
| levelreuse | 32,583 / 30,235 | 12,9487 / 19,0203 | 7 / 22 | 35.868 / 51.472 | 39 / 1 |
| levelinline | 32,884 / 30,480 | 12,9346 / 19,0705 | 8 / 23 | 35.485 / 51.410 | 39 / 1 |

In allen vier Kurzfolgen kommen jeweils alle 5.734 Bytes an. Die Extrusion endet mit 896 Nettoschritten. Je Fahrt werden sieben Gegenproben für die Rate und zehn für die E-Buchung abgewiesen.

Der zusätzliche Rückpuls von `levelinline` in N44 beginnt in beiden Läufen bei E-Position 124. Gezählt wird ab N15 einschließlich der 1.402 anfänglichen X-Schritte in Gegenrichtung. Der Vorhalt sinkt von 19 auf 17 bei X-Zähler 2.277 und 2.286. Bei `levelreuse` setzt der Abbau bereits bei 2.275 ein, bei `level` bei 2.268. Hier fehlt der zusätzliche Rückpuls jeweils.

Mit Pause folgen bei beiden Varianten vier zusätzliche Rückpulse in N239 ab E-Position 792. Der Vorhalt fällt von vier auf null. Die beiden X-Abstände ab Zähler 8.228 dauern bei `level` 8.960 und 9.467 Takte. Bei `levelreuse` sind es 47.863 und 49.077, bei `levelinline` 47.923 und 48.934. Gleichzeitig wechselt die Reihenfolge der Queue-Zugriffe. Bei `level` erfolgt die Veröffentlichung von N240 genau 86.985 Takte vor dem Entfernen von N237, bei `levelreuse` 22.673 Takte und bei `levelinline` 21.951 Takte danach. Daraus allein folgt keine Ursache.

## Wiederholung

Die [Eingaben für level](solo_due.md#reproduktion) mit beiden Vergleichsordnern unter `g` vorbereiten. `BOOKING` bezeichnet dieselbe booking.json. `out` ist ein frisches Zielverzeichnis. Die Hostprüfung des Entscheidungszweigs vergleicht pro Bild 65.536 Fälle und verwirft zwei Gegenproben. Der allgemeine Hostlauf auf vier Boardkonfigurationen liefert dieselbe Ausgabe wie `level`. Die gesonderte E-Prüfung umfasst jeweils 1.920 Fälle, 3.996 abgewiesene Versuche und sechs Gegenproben.

```sh
set -eu
export PYPY_GC_MAX=1100MB PYPY_GC_MAJOR_COLLECT=1.2
for name in levelreuse levelinline
do
    b="$out/$name"
    python3 -B "$R/solo_level_build.py" "$CURRENT" "$CLI" "$b" "$name"
    python3 -B "$R/solo_dispatch_host.py" "$g/level/source/Repetier" "$b/source/Repetier"
    python3 -B "$CHECKER/tools/task0032/current-direct-energy-replay.py" \
        --source "$CURRENT/Repetier" --candidate "$b/source/Repetier" --out "$b-host"
    python3 -B "$R/solo_due_host.py" "$CURRENT/Repetier" "$b/source/Repetier" "$b-host"
    python3 -B "$R/solo_level_inventory.py" "$CHECKER" "$b"
    pypy3 -B "$R/solo_level_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-run"
    python3 -B "$R/solo_level_check.py" "$OBJDUMP" "$b" "$b-run" "$BOOKING" "$g/level" "$g/level-run"
done
```

Der Versuch bleibt lokal. Keine Übernahme, keine Hardwareprüfung. `releaseProof=False`.
