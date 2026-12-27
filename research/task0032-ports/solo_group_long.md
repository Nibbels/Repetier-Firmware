# Solo · 80 mm mit E bei F5880

**Der einzelne Schritt mit Vorlauf ist für die weitere Untersuchung günstiger als das Paar.** Auf 80 mm gewinnt das Paar im mittleren Abschnitt weitere 0,52 mm/s. Gleichzeitig bleiben von 982.632 Takten für alle Arbeit außerhalb der Interrupts noch 277.994 übrig. Kein Bild erreicht die angeforderten 98 mm/s.

## Ablauf

Der [Versuch](solo_group_long.py) ersetzt in der [einteiligen E-Fahrt](solo_ramp.md) nur N15 durch X89,4 E3,2 bei F5880. Davor steht die X-Achse bei 9,4 mm. Die vier folgenden Pakete bleiben M105, M400, M114 und M104 S0. Die Bilder sind die [unveränderte Referenz](solo_group_run.md) und die [beiden auf 20 mm durchgelaufenen Vorlaufvarianten](solo_group_stop.md). 1a wurde aus dem unveränderten Quellstand lokal neu gebaut. Das Programm-HEX stimmt mit #2995 überein.

Der [Prüfer](solo_group_long_check.py) lässt an beiden Enden jeweils 1.000 X-Abstände weg. Zwischen X-Anstieg 1.001 und 11.191 bleiben genau 10.190 Abstände. Damit wird derselbe Streckenausschnitt verglichen, ohne die Grenzen der kurzen Rampe auf die längere zu übertragen. Die Eigenzeiten nehmen nur den Schnitt des jeweiligen Aufrufs mit diesem Fenster. Alle Zeitangaben sind CPU-Takte.

| Bild | mm/s im Ausschnitt | Gesamt im Ausschnitt | Timer1 eigen | Außerhalb aller IRQ | Anteil | Vollständig vom ersten zum letzten X-Anstieg |
|---|---:|---:|---:|---:|---:|---:|
| 1a | 58,46 | 18.303.268 | 12.627.262 | 3.929.238 | 21,47 % | 22.903.780 |
| 1b | 69,08 | 15.489.478 | 12.984.340 | 982.632 | 6,34 % | 19.806.993 |
| 2b | 69,60 | 15.373.917 | 13.582.148 | 277.994 | 1,81 % | 19.744.192 |

Die Zeitersparnis des Paars gegenüber 1b über alle X-Abstände beträgt nur 62.801 Takte, rund 3,93 ms. Die Zahl der beteiligten Timer1-Aufrufe im mittleren Abschnitt sinkt von 10.191 auf 5.167. Die CPU-Zeit für Timer1 steigt dort um 597.808 Takte. Für 1b ist die messbare Verbesserung gegenüber 1a vor allem ein früherer Vergleichstermin.

## Bewegung und Fortschritt

Alle drei Fahrten enden nach 12.191 positiven X-Schritten, neun negativen und acht positiven Z-Korrekturschritten. Es ergeben sich 896 zum X-Raster passende Basisbuchungen und 901 positive sowie fünf negative E-Pulse. Der Vorhalt erreicht 21, der offene Saldo bleibt zwischen −2 und +2. Jede der drei Abfragen M114 sieht die Endposition X13.623, Y0, Z255 und E896 in Motorschritten. Die letzte physische Flanke liegt mindestens 18.949 Takte vor dem Aufruf.

| Bild | Timer5 größter Schreibabstand | Timer5 kleinster Abstand zur Sperrgrenze | Timer3 größter Schreibabstand | Timer3 kleinster Abstand zur Sperrgrenze |
|---|---:|---:|---:|---:|
| 1a | 1.748.329 | 1.450.420 | 1.683.087 | 1.515.720 |
| 1b | 1.821.692 | 1.377.109 | 1.749.312 | 1.449.487 |
| 2b | 2.064.292 | 1.134.555 | 1.987.298 | 1.211.587 |

Die Abstände gelten für Erneuerungen, deren Intervall die X-Bewegung schneidet. Die letzte verbleibende Zeit bis zum Bewegungsende wird getrennt geprüft. Die Rechnung verwendet die alten OCR-Werte und die Phase des Vorteilers. Die Sperrgrenze beginnt vier Timer-Ticks vor der Gleichheit, also fünf vor dem zugehörigen Flag. Die Reserve ist eine Messung bei einem festen Startzustand. Die Abfragen während M400 und der Zeitpunkt der Erneuerungen unterscheiden sich bei anderer Last.

## Reproduktion

Nach der [Vorbereitung für den Vorlauf](solo_group_stop.md#reproduktion) mit einem neuen Verzeichnis für jede Fahrt ausführen. Die Einstellung 1 mit `plain` lässt alle kopierten Quellen unverändert.

```sh
set -eu
python3 -B "$R/solo_group_build.py" "$CURRENT" "$CLI" "$g/1a" 1 plain
for name in 1a 1b 2b
do
    pypy3 -B "$R/solo_group_long.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" \
        "$g/$name" "$g/$name-long"
    python3 -B "$R/solo_group_long_check.py" "$g/$name-long/wet.json"
done
```

Der [gemeinsame E-Prüfer](solo_group_check.py) übernimmt die Zahl der Basisschritte als Parameter. Alle 21 abgeschlossenen 20-mm-Fahrten und die 17 Gegenproben auf 2a und 2b wurden nach dieser Änderung nochmals ausgewertet. Keine Hardwareprüfung. `releaseProof=False`.
