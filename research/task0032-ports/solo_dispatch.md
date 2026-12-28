# RF2000 Solo · Auswahl der aktiven Bewegung in Timer1

**Der erste Vergleich am aktiven Block bleibt gültig, solange keine Interrupts freigegeben wurden.** Die lokale Variante liest beim Eintritt in die normale Queue-Ausführung die Brems- und Pausenentscheidung nur einmal. Ist keine Zeile aktiv, kann der Z-Dienst andere Interrupts zulassen. Dann muss Timer1 nach den beiden Öffnungen neu entscheiden. Die nächste Prüfung nach dem Schritt bleibt ebenfalls bestehen.

Die [Ausgangsbilder](solo_due.md) sind `due` mit der vorgezogenen E-Prüfung und `ahead` mit den weiteren Änderungen einschließlich des um 320 Takte vorgezogenen Vergleichs auf passenden X-Abschnitten. [branchdue und branch](solo_dispatch_build.py) ändern jeweils nur die Auswahl in HAL.cpp. `directcheck` baut zusätzlich die Funktion `stopBraking()` an allen Aufrufstellen unmittelbar ein. Dadurch können sich auch andere Abschnitte verändern. Die Firmware im Entwicklungszweig bleibt unverändert.

## Entscheidung und verknüpftes Programm

Der [Hostvergleich](solo_dispatch_host.py) kompiliert die beiden tatsächlichen Ausschnitte aus der Timer1-Auswahl mit vorgegebenen Zuständen. Je Bild stimmen 65.536 Kombinationen aus Eingangsbedingungen, Zustand an der ersten Öffnung und Zustand nach der zweiten Öffnung in der Reihenfolge der Dienste und im Rückgabewert überein. Zwei Gegenproben verwerfen eine bis nach dem Z-Dienst gespeicherte Entscheidung und das Auslassen der Queue-Bremsung. Der Test modelliert die Aufrufe der Dienste, nicht deren Innenleben.

Die unveränderte bedingte IRQ-Inventur besteht für `branchdue` mit 38.304 Timer1-Zuständen. Für die beiden auf `ahead` aufbauenden Bilder bleibt die bisherige Ablehnung an der Quellbedingung `queuedOnRamp=false` bestehen. Der [Prüfer](solo_dispatch_check.py) bindet das jeweilige Ausgangsprogramm und die sechs bisherigen Fahrten an ihre Prüfsummen. Er prüft die geänderten Dateinamen, das neue Programm und alle sechs neuen Fahrten je Bild. Die [Aufzeichnung](solo_dispatch_run.py) verwendet dieselben Messstellen für die Belegung, die Raten und die E-Schritte wie die Ausgangsserie.

## Geschwindigkeit und Arbeit in Timer1

Die E-Fahrten verwenden F5880 und damit einen Sollwert von 98 mm/s. Bei der 20-mm-Rampe werden 2.070 X-Abstände ausgewertet. Für die längere Fahrt beziehen sich alle Zahlen auf die mittleren 10.190 X-Abstände, beginnend und endend an einer steigenden X-Flanke. Eintritt zählt vom Beginn eines Aufrufs bis zur steigenden X-Flanke. Der Rest des Aufrufs gehört zum Rückweg. Verschachtelte Interrupts zählen getrennt.

| Bild | 20 mm in mm/s | 80 mm in mm/s | Eintritt in Takten | Rückweg in Takten | Timer1 gesamt | Außerhalb aller IRQ |
|---|---:|---:|---:|---:|---:|---:|
| due | 59,512 | 59,480 | 5.820.544 | 6.516.294 | 12.336.838 | 21,85 % |
| branchdue | 60,411 | 60,427 | 5.555.604 | 6.516.294 | 12.071.898 | 22,23 % |
| ahead | 75,136 | 75,222 | 5.442.866 | 5.274.508 | 10.717.374 | 14,66 % |
| branch | 76,861 | 76,850 | 5.177.136 | 5.274.508 | 10.451.644 | 14,89 % |
| directcheck | 76,867 | 76,897 | 5.034.578 | 5.131.848 | 10.166.426 | 16,90 % |

Bei `branchdue` sinkt die Summe bis zur steigenden Flanke um 264.940 Takte. Das entspricht im Mittel 26 Takten pro X-Schritt. Der Rückweg kostet gleich viel wie bisher. Bei `branch` liegen die 265.730 eingesparten Takte ebenfalls vollständig vor den X-Flanken. Trotz des höheren prozentualen Anteils verbleiben der Hauptschleife durch die kürzere Fahrt in diesem Fall insgesamt 11.722 Takte weniger.

Bei `directcheck` entfallen vom Rückgang um 550.948 Timer1-Takte gegenüber `ahead` insgesamt 408.288 auf den Eintritt und 142.660 auf den Rückweg. Die tatsächliche Messdauer fällt nur um 309.798 Takte. Der Hauptschleife bleiben 265.930 Takte mehr. Die übrigen Interrupts verändern ihren Anteil ebenfalls. Selbst die stärkste gemessene Variante erreicht den Sollwert nicht.

Bei der langen Fahrt mit `branch` fallen in Takt 122.947.761 der Timer0-Vergleich und das Löschen des zugehörigen Flags zusammen. Die [getrennte Rechnung beider Reihenfolgen](solo_dispatch_tie.py) prüft die gesperrte Übernahme bis zum zweiten Löschen. Beide Zustände stimmen nach 24 Takten überein. Das nächste Ereignis ist für Takt 122.947.953 vorgesehen.

## Mindestbedarf bei 98 mm/s

Die [separate Auswertung der drei Timer0-Graphen](solo_due_inventory.py) ergibt auch an den verlagerten Einsprungstellen dieselben kürzesten Wege. Die [bedingte Rechnung](solo_due_floor.py) übernimmt die [Annahmen des früheren Vergleichs](solo_due.md#was-selbst-bei-idealer-planung-fehlt). Bei 10.190 Abständen zu 1.072 Takten kosten die periodischen Dienste und mindestens 745 Motorpulse zusammen mindestens 908.351 Takte. Für Timer1 bleiben höchstens 10.015.329 Takte. UART und Hauptschleife kosten in dieser Rechnung null.

| Programm | Tatsächliche Timer0-Arbeit | Fehlende Takte bei gleicher Timer1-Arbeit | Mindestdauer in Takten |
|---|---:|---:|---:|
| branchdue | 1.697.487 | 2.056.569 | 13.134.959 |
| branch | 1.395.073 | 436.315 | 11.392.928 |
| directcheck | 1.394.206 | 151.097 | 11.086.237 |

Die Mindestdauer berücksichtigt die zusätzlichen periodischen Aufrufe, die bei einer Verlängerung des Zeitfensters hinzukommen. Selbst beim günstigsten der drei Programme fehlen im Mittel 14,83 Takte je X-Abstand. Die 26 eingesparten Takte aus der geänderten Auswahl sind bereits in der Messung enthalten. Dieser Vergleich ist an die vorliegende Timer1-Arbeit, das Raster, den unveränderten Vorhalt und die Begrenzung des Saldozuwachses auf vier Schritte gebunden. Die Ablehnung der beiden Programme in der regulären Inventur bleibt bestehen.

## Nachschub auf 256 kurzen Zeilen

Je Zelle steht links der durchgängige Nachschub und rechts die Sendepause von 275 ms vor N238. Das X-Tempo gilt für 7.709 Abstände. Die Streuung ist der Variationskoeffizient über Fenster von acht Zeilen. Die längste spätere Wartezeit umfasst die erfüllten E-Anforderungen nach dem ersten Schritt einschließlich einer gegebenenfalls nötigen zweiten Anforderung vor einem Richtungswechsel.

| Bild | X in mm/s | Streuung in % | E-Rückpulse | E-Wartezeit in Takten | X-Abstand vor N238 in Takten |
|---|---:|---:|---:|---:|---:|
| due | 30,812 / 29,042 | 11,90 / 17,19 | 7 / 19 | 36.063 / 39.164 | 4.167 / 48.887 |
| branchdue | 31,375 / 29,480 | 12,33 / 17,69 | 8 / 19 | 35.571 / 51.615 | 4.309 / 49.358 |
| ahead | 32,056 / 30,057 | 12,10 / 17,70 | 7 / 18 | 35.682 / 51.597 | 4.149 / 49.409 |
| branch | 32,149 / 30,133 | 11,73 / 17,50 | 7 / 18 | 36.159 / 51.334 | 4.149 / 48.817 |
| directcheck | 32,612 / 30,550 | 12,25 / 17,91 | 7 / 18 | 36.191 / 51.344 | 4.063 / 48.967 |

`branchdue` erhöht gegenüber `due` die E-Wartezeit nach der Unterbrechung um 12.451 Takte. Bei gleichmäßigem Nachschub kommt ein Rückpuls hinzu. `directcheck` hält die Zahl der E-Rückpulse gegenüber `ahead` und verkürzt das Maximum mit Unterbrechung um 253 Takte. Ohne Unterbrechung steigt es um 509 Takte. Die Streuung nimmt in beiden Fällen zu. Bei `branch` sinkt sie dagegen zweimal. Die Wartezeit ohne Pause steigt um 477 Takte. Bei allen sechs neuen Kurzfolgen bleiben die 5.734 Bytes vollständig, die Warteschlange bleibt bis zum regulären Ende belegt und die Extrusion endet mit 896 Nettoschritten. Keine der drei Varianten wird übernommen.

## Wiederholung

Die [Eingaben für due und ahead](solo_due.md#reproduktion) einschließlich der beiden vollständigen Vergleichsordner bereitstellen. `g` enthält die Ausgangsprogramme und Messungen. `out` ist ein frisches Zielverzeichnis. `BOOKING` bezeichnet dieselbe booking.json wie bei den Ausgangsfahrten. Wie zuvor sind die Aussagen auf die lokalen simulierten Fahrten beschränkt. Keine Hardwareprüfung und kein Nachweis für das vollständige Zeitbudget.

```sh
set -eu
for name in branchdue branch directcheck
do
    base=ahead
    if test "$name" = branchdue
    then
        base=due
    fi
    b="$out/$name"
    python3 -B "$R/solo_dispatch_build.py" "$CURRENT" "$CLI" "$b" "$name"
    python3 -B "$R/solo_dispatch_host.py" "$CURRENT/Repetier" "$b/source/Repetier"
    python3 -B "$R/solo_dispatch_check.py" --inventory "$CHECKER" "$b"
    if ! pypy3 -B "$R/solo_dispatch_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-run" > "$b.log" 2>&1
    then
        test "$name" = branch
        grep -F "('coincident same-bit event/clear outside model', 122947761, 2, 'W1C')" "$b.log"
        pypy3 -B "$R/solo_dispatch_tie.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-long"
        test ! -f "$b-run/wet.json"
        cp "$b-long/wet.json" "$b-run/wet.json"
    fi
    python3 -B "$R/solo_dispatch_check.py" "$OBJDUMP" "$b" "$b-run" "$BOOKING" "$g/$base" "$g/$base-run"
done
```
