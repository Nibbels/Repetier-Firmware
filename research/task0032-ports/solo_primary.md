# Solo · Konstante Phase der führenden XY-Achse

**Die vereinfachte XY-Rechnung spart im gleichförmigen Abschnitt der 80-mm-Fahrt durchschnittlich 37 Takte pro Schritt.** Die Verbesserung steckt im Teil des Aufrufs vor dem X-Anstieg. Der Rest nach dem X-Anstieg bleibt in der Summe unverändert. Die reguläre Inventur erkennt den neuen Y-Zweig noch nicht. Auf den kurzen Linien steigt die Geschwindigkeitsschwankung. Beide Varianten bleiben lokale Versuche.

## Was konstant bleibt

Beim Aktivieren einer Bewegung setzt `StepExecutor` die Schrittzahl D der führenden Achse als Nenner. Für X und Y beginnt der Fehler bei ⌊D/2⌋. Die normale Rechnung zieht den Betrag der Achsbewegung vom Fehler ab und addiert D, wenn das Ergebnis negativ ist. Auf der führenden Achse ist der Betrag selbst D. Für 1 ≤ D ≤ INT32_MAX und 0 ≤ e < D gilt −D ≤ e − D < 0 und anschließend (e − D) + D = e. Beide Operationen sind darstellbar. Der nominale Schritt ist immer fällig und der Fehler bleibt unverändert.

Der [lokale Generator](solo_primary_build.py) nutzt diese Identität nur für die führende X- oder Y-Achse eines Queue-Auftrags. Die Richtungs-, Endschalter- und Schrittfreigaben bleiben erhalten. Auch bei unterdrücktem physischem Puls bliebe der nominale Fehler gleich. Die zweite Achse durchläuft die bisherige Rechnung, auch bei gleich großen Wegen. E, Z, direkte Bewegungen und Scans bleiben unverändert.

Die Voraussetzungen stammen aus `MotionPlanner::prepareCheckedMove`, der Festlegung der führenden Achse in `Motion.cpp` und dem Setzen von `queuedPrimarySteps` samt Startphase in `StepExecutor.cpp`. Wiederholungen und direkte Übergänge zum Nachfolger initialisieren die neue Geometrie. Ein vorübergehender direkter Auftrag verwendet einen getrennten Fehlerzustand. Beim Fortsetzen ändert sich die angehaltene Geometrie nicht. Die Abkürzung entfernt auf diesen Schritten einen Lesezugriff auf das volatile SRAM-Feld `queuedPrimarySteps`. Die Zeitlage anderer Dienste ist daher neu zu messen.

## Prüfung des Quellcodes

Der [Hostlauf](solo_primary_host.py) ergänzt die bestehende Prüfung des echten Ausführers. Für beide führenden Achsen, vier Richtungspaare, D von 1 bis 64 und jeden Betrag der zweiten Achse von 0 bis D werden nach **jedem** Aufruf die physischen Positionen und beide Fehler mit einer unabhängigen ganzzahligen Rechnung verglichen. Für Achsbetrag d und Schritt k lautet die Sollzahl der Impulse ⌊(k d + ⌊(D−1)/2⌋) / D⌋. Der Fehler ist ⌊D/2⌋ + Impulse × D − k d.

Auf RF1000, RF2000, RF2000v2 und RF2000-X44 bestehen jeweils 17.152 Linien mit 732.160 Schritten. Hinzu kommen 28 gespiegelte Fälle mit führender Y-Achse, Bremsung und Wiederanlauf. Die bisherigen Prüfungen für E, Übergabe, Stopp, Wiederanlauf, direkte Bewegungen und die führende X-Achse laufen weiter. Der Quelltest verwendet den Build ohne Vorlauf. Die AVR-spezifische Terminänderung wird in der Simulation getrennt untersucht. Aus dieser Prüfung folgt kein Zeitnachweis für ein anderes Board.

## Verknüpfte Programme

Beide Varianten verwenden genau einen physischen Schritt je Aufruf. `plain` ersetzt in 1a nur die Rechnung der führenden Achse, `prefix` in 1b entsprechend. Die Vorlaufbedingung ist identisch mit der [vorherigen Untersuchung](solo_group_feed.md). Die Hex- und Textabschnitte sind im [Runner](solo_primary_run.py) fest vorgegeben. Gegenüber 1a und 1b steigt der Flash-Bedarf um 20 bzw. 18 Byte auf 248.016 bzw. 248.080 Byte. Statisches SRAM bleibt bei 5.594 Byte.

**Beide Bilder fallen bei der regulären Inventur durch.** Die Beschreibung `queueNominalY` erwartet direkt hinter dem Test des Richtungsbits ein LDS auf `queuedPrimarySteps`. Jetzt folgt zuerst die Prüfung auf Y als führende Achse. Die [getrennte Zuordnung](solo_primary_graph.py) verlangt die konkrete Befehlsfolge einschließlich Achsenvergleich, Abzweig auf die vier Ladebefehle für den Nenner und die vier für die Phase, Eintritt in den Pulszweig und beide Ausgänge. Alle Zweige bleiben im Graphen. Der Beginn des Y-Zweigs liegt bei `0x2d362` bzw. `0x1d340`. Je acht Änderungen an den Befehlen werden verworfen. Mit dieser isolierten Zuordnung schließt die Inventur über 38.266 bzw. 33.458 Timer1-Zustände. Die kürzesten Wege ab dem Rumpf zu X betragen in beiden Bildern mindestens 341 Takte. Der reguläre Prüfer im Repository ist unverändert. Die zusätzliche Auswertung ist keine P0-Freigabe.

## Bewegung mit E

Alle Geschwindigkeiten sind in mm/s angegeben. Für 20 mm gelten dieselben 2.070 Abstände wie bei den [drei Rampen](solo_group_run.md), für 80 mm dieselben 10.190 Abstände wie im [Vergleich mit Vorlauf](solo_group_long.md).

| Variante | 20 mm ohne E | 20 mm mit E | 20 mm geteilt mit E | 80 mm mit E | Timer1 eigen auf 80 mm im Messfenster | Günstigstes Intervall eigen |
|---|---:|---:|---:|---:|---:|---:|
| plain | 66,44 | 59,77 | 59,76 | 59,74 | 12.250.232 | 1.192 |
| prefix | 81,30 | 70,93 | 70,85 | 70,91 | 12.606.876 | 1.227 |

Für 80 mm sinkt die Summe vom jeweiligen Timer1-Eintritt bis zum nächsten X-Anstieg ohne Vorlauf von 6.110.968 auf 5.733.938 Takte und mit Vorlauf von 6.111.396 auf 5.733.932 Takte. Für die Reste bleiben 6.516.294 bzw. 6.872.944 Takte. Die Eigenzeiten allein überschreiten das Ziel von 10.190 × 1.072 Takten um 1.326.552 bzw. 1.683.196. Die E-Fahrten erreichen netto 224 bzw. 896 Schritte. Der Vorhalt erreicht 21, der offene Saldo bleibt zwischen −2 und +2.

Die geteilte Fahrt mit Vorlauf stoppt im strikten Modell beim ersten gleichzeitigen Timer0-Vergleich und Löschen des Flags nach 121.559.921 Takten ab Timerstart. Die [gesonderte Auswertung](solo_primary_tie.py) lässt beide Reihenfolgen bis zur nächsten Löschung parallel laufen. Es gibt bis dahin keine Beobachtung des Flags und keine Freigabe. OCR0A wechselt nach 22 Takten von 109 auf 112. Nach 24 Takten stimmen Zähler, Flags, Ereignisse und offene Anforderungen wieder überein. Das nächste Flag folgt nach 192 Takten ab dem ersten Ereignis. Der Lauf erreicht M114. Die separate trockene Fahrt stimmt in beiden Auswertungen bytegenau überein.

## Kurze Linien

Gemessen wie beim [V2-Strom mit fünf Sendefreigaben](solo_group_feed.md) von der ersten X-Flanke in N17 bis zur letzten in N269. Die letzte Spalte zählt die E-Rückschritte im vollständigen Drucklauf.

| Variante | Pause vor N238 | Zeit in Takten | X in mm/s | Streuung über acht Linien | Kleinste Belegung bis N238 | E rückwärts |
|---|---:|---:|---:|---:|---:|---:|
| #2995 | 0 ms | 26.566.895 | 30,468 | 11,96 % | 39 | 7 |
| plain | 0 ms | 25.988.283 | 31,147 | 12,88 % | 39 | 8 |
| prefix | 0 ms | 26.204.746 | 30,889 | 13,61 % | 38 | 8 |
| #2995 | 275 ms | 28.094.749 | 28,811 | 16,94 % | 2 | 20 |
| plain | 275 ms | 27.643.291 | 29,282 | 18,08 % | 1 | 19 |
| prefix | 275 ms | 27.851.420 | 29,063 | 18,55 % | 1 | 19 |

Beide lokalen Bilder lesen in beiden Läufen alle 5.734 Bytes. Der größte Abstand bis zum Registerlesen beträgt 934 Takte. Kein vorzeitiger Leerlauf. Die Position und die 896 Netto-E-Schritte sind vor M114 erreicht. Gegenüber #2995 spart die Fassung ohne Vorlauf im Messfenster 36,16 bzw. 28,22 ms. Die schnellere Ausgabe kostet bei 275 ms einen der beiden letzten belegten Plätze. Ohne Pause steigt die Zahl der E-Rückschritte von sieben auf acht, mit Pause sinkt sie von 20 auf 19. Die beiden Zeitlagen reichen nicht für eine allgemeine Grenze des Nachschubs oder des UART-Empfangs.

## Reproduktion

[Ausgangsstand und Eingaben der Vorlaufversuche](solo_group_stop.md#reproduktion) vorbereiten. Aktive Assertions, Python ab 3.11 und jeweils neue Ausgabeverzeichnisse verwenden. Die beiden erwarteten Abbrüche der regulären Inventur sind zu protokollieren.

```sh
set -eu
mkdir "$g/xy"
for mode in plain prefix
do
    b="$g/xy/$mode"
    python3 -B "$R/solo_primary_build.py" "$CURRENT" "$CLI" "$b" "$mode"
    if python3 -B "$R/solo_primary_run.py" graph "$FW" "$NEW" "$BOOT" "$OBJDUMP" \
        "$b" "$b-unused" >"$b-graph.log" 2>&1
    then
        exit 1
    fi
    grep -F 'AssertionError(set())' "$b-graph.log"
    python3 -B "$R/solo_primary_graph.py" "$OBJDUMP" "$b"
    for job in long 0 275
    do
        pypy3 -B "$R/solo_primary_run.py" "$job" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-$job"
    done
done
python3 -B "$R/solo_primary_host.py" "$CURRENT" "$g/xy/plain/source" "$g/xy/host"
b="$g/xy/plain"
pypy3 -B "$R/solo_primary_run.py" ramp "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-ramp"
b="$g/xy/prefix"
if pypy3 -B "$R/solo_primary_run.py" ramp "$FW" "$NEW" "$BOOT" "$OBJDUMP" \
    "$b" "$b-strict" >"$b-strict.log" 2>&1
then
    exit 1
fi
grep -F "('coincident same-bit event/clear outside model', 121559921, 2, 'W1C')" "$b-strict.log"
pypy3 -B "$R/solo_primary_tie.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-ramp"
for mode in plain prefix
do
    b="$g/xy/$mode"
    python3 -B "$R/solo_primary_check.py" "$mode" "$OBJDUMP" "$b" "$b-ramp" "$b-long" "$b-0" "$b-275"
done
```

Der [Prüfer](solo_primary_check.py) bestimmt die beiden Schreibstellen der Bewegungsschlange aus den gebundenen Programmen. Die PC-Werte bezeichnen den folgenden Befehl. Die bisherigen Prüfer für die drei Rampen, die 80-mm-Fahrt und die unterbrochene V2-Folge werden weiterverwendet. `releaseProof=False`.
