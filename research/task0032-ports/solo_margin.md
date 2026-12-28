# Solo X44 · Nachschubzuschlag abhängig von der Segmentlänge

**Die engste Grenze beseitigt beide Halte vor N238 und N239 bei 275 ms Nachschubpause. Im Wechsel zwischen 32 langen und 32 kurzen Segmenten verursacht sie bei F5880 einen zusätzlichen Halt und einen zusätzlichen E-Rückwärtsschritt.** Keine der drei Varianten ersetzt die [Referenz](solo_deep_supply.md).

## Eingriff und vollständige Fahrten

Bei aktiver Messung und mindestens 32 von 40 belegten Plätzen erhöht die Referenz das Limit um ein Achtel. Der [lokale Build](solo_margin_build.py) begrenzt nur diesen Aufschlag zusätzlich auf k × n Schritte pro Sekunde. Hier ist n die primäre Schrittzahl des kurzen XY-Befehls und k gleich 8, 12 oder 16 pro Sekunde. Beide geschützten Belegungsprüfungen, die Schätzung selbst und der Schutz bei niedriger Belegung bleiben unverändert.

Der [AVR-Lauf](solo_margin_run.py) verwendet X44 Auto, Vulcano, simulierte Temperaturen, gültiges Mesh, 250.000 Baud und fünf offene Binary-V2-Pakete. F5880 fordert 98 mm/s an. Die X-Messung umfasst die 7.709 Abstände von N17 bis N269 der kurzen Segmente. Die letzten fünf Spalten beziehen sich auf die Pause von 275 ms vor N238. Die beiden X-Abstände und die [CPU-Zeit außerhalb der Interrupts](solo_joint_cpu.md) vom Beginn von N15 bis zum Beginn von M114 nach M400 sind in Takten angegeben. Die E-Spalte zählt Rückwärtsimpulse in der ganzen Fahrt.

| k | X ohne Pause in mm/s | X bei 275 ms in mm/s | Belegung vor N238 und N239 | Abstand N238 | Abstand N239 | E rückwärts | Außerhalb der IRQ |
|---|---:|---:|---|---:|---:|---:|---:|
| Referenz | 30,468 | 28,811 | 2 und 2 | 49.214 | 49.214 | 20 | 15.276.366 |
| 8 | 29,346 | 28,195 | 3 → 3 und 3 → 3 | 6.207 | 7.267 | 8 | 14.904.087 |
| 12 | 29,708 | 28,203 | 2 und 2 | 49.447 | 49.214 | 18 | 14.925.043 |
| 16 | 29,969 | 28,311 | 1 und 2 | 48.884 | 49.267 | 17 | 14.833.271 |

Bei nur einem oder zwei Plätzen endet die Entscheidung bereits am ersten geschützten Lesen. Die zweite Prüfung ist bei k = 8 an beiden Übergängen erfolgreich. Die längste nach der ersten Forderung tatsächlich bediente E-Wartezeit bei 275 ms steigt von 39.293 auf 51.697 Takte für k = 8. Bei k = 12 und 16 sind es 39.123 und 51.517 Takte. Zurückgenommene Forderungen sind ausgenommen.

Bei 0, 200 und 275 ms bleibt die Queue bis zum geplanten Ende belegt. Bei 500 ms läuft sie nach N237 in allen Varianten leer. Der [Prüfer](solo_margin_check.py) bindet je vier vollständige Spuren an HEX und Textsektion. In allen zwölf Läufen stimmen die 5.734 empfangenen Bytes, 9.174 X-Anstiege, Z-Endposition 254, E-Saldo 896 und Positionsmeldung nach M400. Zu jedem Lauf gehören sieben Gegenproben an der Nachschubmessung und zehn am E-Verlauf. Die längste erste RX-Latenz nach einer Lücke beträgt 958 Takte, die längste Überlaufquittierung 1.013 Takte in diesen zwölf Läufen. Das sind Beobachtungen einzelner Fahrten. Die Referenzbedingungen des E-Prüfers ersetzen keine neue Zeitrechnung für die Kandidaten.

Für k = 16 trifft bei Takt 139.213.937 ein Timer0-Vergleich auf das Löschen desselben Flags. Der Prüfer berechnet beide Reihenfolgen im gemeinsamen Vorlauf. Die Interrupts und der Vergleich sind gesperrt. Bis zum zweiten Löschen wird das Flag weder gelesen noch freigegeben. Nach dem Schreiben von OCR0A = 244 bei 139.213.959 und dem Löschen bei 139.213.961 stimmen Zähler, Ereignisse, Flags, Puffer und nächster Vergleich bei 139.214.129 überein. Nur dieser konkrete Zusammenfall darf so zusammengeführt werden.

## Gegenprobe am Host

Der [Hostvergleich](solo_margin_host.py) prüft 2.596 Eingaben je Fassung. Bei 2.440 davon stimmen die Zahlen der Rückwärtsimpulse, Entleerungen und inneren Halte mit der Referenz überein. Bei 52 alternierenden Folgen bleiben diese drei Zähler ebenfalls gleich. Bei 52 Folgen kurzer Segmente entfällt jeweils ein Rückwärtsimpuls. In den übrigen 52 Folgen wechseln Blöcke von 32 Segmenten mit 0,20 und 0,05 mm. Zusätzliche 150 ms Pause treten alle 64 Befehle auf. Der Vorschub ist F5880 sowie F6000 bis F9000 in Schritten von 60.

| k | Mehr E rückwärts | Weniger E rückwärts | Mehr innere Halte | Weniger innere Halte | Weniger Entleerungen |
|---|---:|---:|---:|---:|---:|
| 8 | 11 | 10 | 4 | 6 | 10 |
| 12 | 12 | 10 | 5 | 6 | 10 |
| 16 | 36 | 0 | 20 | 6 | 10 |

Bei F5880 bleiben die Endwerte 6.392 und 734 Schritte sowie eine Entleerung gleich. Die 30 E-Rückwärtsimpulse der Referenz werden bei allen drei Kandidaten zu 31. Die fünf inneren Halte steigen bei k = 8 und 16 auf sechs. Obwohl der größte X-Abstand bei k = 8 von 385.527 auf 226.527 Takte sinkt, verschlechtert sich somit die Zahl der Übergänge. Keine Fassung erzeugt zusätzliche Entleerungen.

## Wiederholung

Die [Eingaben der lokalen Referenz](solo_rate.md#wiederholung) verwenden. CURRENT ist der unveränderte Stand 1b16d032, FW der Beobachterstand 35798809 für die Drucksimulation mit NEW = #2992. CLI ist Arduino CLI 1.2.2 mit AVR 1.8.6. BOOT und OBJDUMP stammen aus der zugehörigen Installation. R verweist auf dieses Verzeichnis, g auf ein neues Arbeitsverzeichnis. Python-Assertions aktiv lassen. Die lokale Referenz hat den gleichen HEX-SHA-256 wie #2995, 20daeb0b74b0e431ee7d3003e095a37a9f29a55b68ad650d572967f8d2d4d16d. Die drei lokalen Builds belegen 248.004, 248.016 und 248.016 Byte Flash gegenüber 247.996 Byte. Alle vier haben 5.594 Byte statisches SRAM. Die Timer1-Inventur besteht jeweils mit 38.254 Zuständen. `releaseProof=False`.

```sh
set -eu
export SOURCE_DATE_EPOCH=1798372800
python3 -B "$R/solo_group_build.py" "$CURRENT" "$CLI" "$g/reference" 1 plain
python3 -B "$R/solo_booking.py" "$CURRENT" 2995.zip >"$g/booking.json"
python3 -B "$R/solo_margin_host.py" "$CURRENT" 2995.zip
for k in 8 12 16
do
    b="$g/q$k"
    python3 -B "$R/solo_margin_build.py" "$CURRENT" "$CLI" "$b" "$k"
    python3 -B "$R/solo_margin_check.py" --inventory "$CURRENT" "$b"
    pypy3 -B "$R/solo_margin_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-run"
    python3 -B "$R/solo_margin_check.py" "$OBJDUMP" "$b" "$b-run" "$g/booking.json"
done
```
