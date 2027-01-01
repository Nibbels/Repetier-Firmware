# RF2000-X44 Solo, Restauftrag von E am Schichtende

**In den sechs aufgezeichneten V1-Fahrten ist der zweite alte Rückpuls
am späteren TX-Schnitt ausgeschlossen.** An allen 100 untersuchten
Abschlüssen ist ein Rückpuls offen, DIR steht bereits rückwärts. Noch
vor der ersten TX-Auswahl nach der letzten XY-Flanke sind dieser Puls
und die leere Folgebedienung abgeschlossen. Das gilt damit auch für
eine spätere TX-Auswahl im leeren Timer1-Weg.

## Welche Abschlüsse gehören zusammen?

Die [sechs Fahrten](reloc_six.md) enthalten je 64 geometrisch aus
den Flanken rekonstruierte Ecken. Die 96 regulären Schichtenden ergeben
sich aus jeder vierten Ecke. Bei 90 davon sind noch Bewegungen
eingereiht. Die restlichen sechs sind der Endleerstand vor M114.
Hinzu kommen vier Leerstände mitten in der Kontur. Nur der bei
`ack` ist selbst eine Ecke, die elfte. `aligned` und `pause` teilen
sich die Vorgeschichte bis zum Zwischenhalt. Die Zählung umfasst
beide Aufnahmen.

| Ort bei der Entnahme | Anzahl | Saldo p | Vorhalt h | p − h |
|---|---:|---:|---:|---:|
| Laufende Ecken | 287 | 0 | 2 | −2 |
| Schichtenden | 96 | −1 | 0 | −1 |
| Zusätzlicher Leerstand an einer Ecke | 1 | −1 | 0 | −1 |
| Zusätzlicher Leerstand innerhalb einer Seite | 3 | −1 | 0 | −1 |

Der Wert −2 der laufenden Ecken beschreibt den bereits ausgegebenen
Vorhalt. Für den [zweiten Fall von B](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/final_arm.md)
müsste nach vollständiger Freigabe dagegen p = −2, h = 0 und DIR
vorwärts vorliegen. Die Rechnung über alle Entnahmen ergibt bei h = 0
ausschließlich p = 0 oder −1. Die Bilanz aus Motorstand plus p minus h
stimmt jeweils mit allen bis dahin gebuchten Grund- und ECMP-Schritten
überein.

## Zeitliche Zuordnung

Ab RETI der vorletzten XY-Flanke bis zur letzten bleiben in den 100
Fällen mindestens **46.323 Takte**. Das übertrifft Bs Anforderung von
26.508. Der Prüfer liest die Bedienfolge direkt aus denselben Spuren.
Nach der vorletzten Achsflanke folgen ein Rückpuls und ein leerer
Dienst. Beide enden vor der letzten Achsflanke. Die Richtung bleibt
rückwärts. Es gibt keine Buchung dazwischen. Die nächste COMPA gibt
den einen ausstehenden Rückpuls aus, der Folgedienst schaltet nach
dem Abklingen ab. Bis zur neuen Buchung bzw. bis M114 gibt es keine
weitere COMPA. Der gerichtete Motorstand deckt zu diesem Zeitpunkt
alle alten Buchungen.

| Gruppe | Spätestes Ende der leeren COMPA ab Entnahme | Kleinster Abstand von diesem Ende zur nächsten TX-Auswahl |
|---|---:|---:|
| Alle 100 Abschlüsse | 3.008 | 1.309 |
| Davon 10 mit leerer Queue | 3.008 | 7.923 |
| Davon 4 Zwischenhalte mit leerer Queue | 3.008 | 10.025.313 |

Alle Zeiten in CPU-Takten bei 16 MHz. Die Extrema der Spalten können
aus verschiedenen Ereignissen stammen. Die erste beliebige TX-Auswahl
nach der letzten Achsflanke ist eine Untergrenze für den späteren
[TX-Schnitt von D](https://github.com/Nibbels/Repetier-Firmware/blob/b4158e80e21b34e494b738421eeeebc49d2b100c/research/task0032-ports/parallel/d/old_e.md).
Der Vergleich erfordert keine Gleichsetzung verschiedener Firmwarezeiten.

Für eine Verschiebung des Nachschubs an den vier Zwischenhalten gilt
gesondert der [gebundene Bereich ab T − 771](reloc_tail.md). Dort steht
der alte Auftrag bereits fest. Die hier gemessenen Abstände gelten für
die unveränderten Spuren. Ein früherer Eingriff, andere Bremsrampen
oder weitere Vorhaltänderungen können die Vorgeschichte verändern.
Der zweite Fall bleibt dafür grundsätzlich zu berücksichtigen.

## Wiederholung

[reloc_endings.py](reloc_endings.py) liest die sechs vorhandenen
Rohspuren. Der Prüfer bindet die Prüfsummen des Aufnahmemanifests und
des lokalen ELF `9c95d83b` und gleicht `StepExecutor.cpp`,
`ExtrusionOutput.h` und `HAL.cpp` aus
[f37aed6b](https://github.com/Nibbels/Repetier-Firmware/tree/f37aed6bc53913fe7100cc0869e352e302e53b6a/Repetier)
mit dem übersetzten Sketch ab. Voraussetzungen wie bei der
[Auswertung der sechs Fahrten](reloc_six.md), CPython mit aktiven
Assertions. Die Parameter sind der Quellbaum, der lokale
RF2000-X44-Ordner und das Verzeichnis mit `capture.json` und den sechs
Hauptspuren. Kein neuer Modelllauf und kein Hardwareversuch.

```sh
python3 -B "$PORTS/parallel/a/reloc_endings.py" "$FW" "$PILOT" "$TRACES"
```

SHA-256 der sieben Ergebniszeilen mit LF
`a5c7bc31d5c047c4f32913ed3b190309bbb5e2608cd205a352102fb1830cfdc8`.
