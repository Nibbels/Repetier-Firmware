# X44 · Welche Heizaufrufe bleiben zwischen zwei Temperaturticks?

**Beim zweiten ASCII-Block nach G28 entfällt die Sperre bei
`0xe438`, wenn kein Temperaturtick ansteht und keiner hinzukommt.**
Für die [Vordergrundrechnung](wait_rxfront.md) gilt dann unter deren
übrigen Voraussetzungen die Zeile `noHeater`. Die kürzere Sperre bei
`0xe40c` bleibt enthalten. Auch ein positiver Sollwert durch M104 S210
ist zulässig.

## Grenze des Nachweises

Der [Prüfer](wait_rxgrant.py) startet im Arduino-Bild #2995 bei
`0x36304` in der äußeren Schleife nach erfolgreichem G28. Es muss
feststehen, dass keine frühere Temperaturverwaltung mehr läuft und
jede Abfrage bei `0x70d4` bis einschließlich der untersuchten Stelle
null liefert. Die [Zeitrechnung zum Tick](wait_rxtick.py) ist eine
eigene Prüfung. Ein leerer Tick nach einer bereits begonnenen
Temperaturverwaltung würde allein nicht reichen.

Es gelten die [Register-, Speicher- und Kontrollflussbedingungen](wait_activedirect.md)
einschließlich intakter Aufrufrahmen, erhaltener Register und Flags
über Interrupts sowie des AVR-Nullregisters bei Funktionsaufrufen.
Kein Reset und keine ausgeführte Bedienaktion bei `0x15700`. Für die
ASCII-Anwendung gelten weiterhin die normalen Pfade ohne Scan,
Pause oder Fehler gemäß [Vordergrundmodell](wait_rxfront.md).

## Gelinkter Kontrollfluss

Der breite Graph verfolgt Aufrufe samt Fortsetzung ab der äußeren
Schleife. Er lässt den gesamten M-Dispatcher stehen. Vor der
Tickprüfung enthält er 75.762 Adressen. Einziger indirekter Sprung
oder Aufruf ist der ausgeschlossene Reset bei `0x70ca`. Alle fünf
Aufrufer von `serviceTemperatureTick` erreichen dieselbe Abfrage.
Bei null in `0x04d0` nimmt `BREQ` bei `0x70da` den Weg nach
`0x70e4`. Damit entfällt der einzige Aufruf von
`manageTemperatures` bei `0x70e0`.

| Aufrufer von `setHeaterDuty` | Ergebnis |
|---|---|
| `0x2b876`, `0x2b908`, `0x2b9ac`, `0x2b9ba`, `0x2bf78` | Ohne Temperaturverwaltung unerreichbar, einschließlich des PID-Aufrufs |
| `0x393e8`, `0x3a026`, `0x3ad80` | Autotune ist ohne Bedienaktion unerreichbar |
| `0x2b04c`, `0x2b28c` | Beide übergeben den Tastgrad null |

Die letzten beiden Stellen bleiben auch im separaten M104-Graphen.
Auf beiden Wegen steht unmittelbar vor dem Aufruf `LDI r22,0`
gefolgt von `LD r24,Y`. Dabei enthält r24 den Kanal. Kein anderer
Pfad kann zwischen diese Befehle eintreten. Der Prolog ab `0xe3de`
lässt r22 unverändert. Ein ungültiger Kanal führt direkt zum
Epilog, sonst überspringt `CPSE r22,r1` bei `0xe406` den Sprung zum
positiven Zweig. Das gilt unabhängig vom alten Tastgrad und vom
Ergebnis des Sollwertvergleichs.

Ohne Prüfung des Arguments bleiben 72.298 Adressen einschließlich
`0xe438` möglich. Mit der Nullprüfung bleiben 71.972 Adressen und
davon 35.779 im ASCII-Teilgraphen. Beide Graphen schließen `0xe438`
aus. Die Gegenprobe mit erlaubter Bedienaktion erreicht wieder alle
drei Autotune-Aufrufe. Die Prüfung umfasst keine Hardwarefreigabe.

## Wiederholung

```sh
export PYTHONPATH=$PWD/research/task0032-ports
python3 -B -m unittest joint.wait_rxgrant_test joint.wait_rxfront_test
python3 -B research/task0032-ports/joint/wait_rxgrant.py SOURCE 2995.zip | sha256sum
```

SHA-256 der Ergebniszeile einschließlich LF
`70a1b3f0db038faaf50f4aff5a54044601eeafbdde997e8e03ce366ef95be6eb`.
