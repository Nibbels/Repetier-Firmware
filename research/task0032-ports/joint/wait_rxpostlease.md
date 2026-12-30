# X44 · Timer3 und Timer5 am Temperaturtermin B28152

**Für das gesamte Paket N66 reicht der ältere Rückkehrpunkt nach
X457.** Die ab dort feststehenden Vergleiche bleiben bis einschließlich
C + 5.270.553 innerhalb ihrer Frist. Die erste Lesung von N66 wird
ab +5.178.333 benötigt. Selbst nach dem letzten Byteende +5.191.773
und weiteren 1.919 Takten ist noch kein neuer Heizauftrag nötig.
Auf Arduino #2995 gilt C = 120.474.342.

## Verlängerung ohne neue Erneuerungsannahme

Der [Prüfer](wait_rxpostlease.py) verwendet die
[verknüpfte Schreiberprüfung](wait_rxcruiselease.md) einschließlich
der Timerstarts, des Teilers 256 und der Vergleichsregeln. Am
[Schleifenkopf in N16](wait_rxjoincut.md) vergleicht er das vollständige
Speicher- und Registerpaar. TIMSK3 ist 2, die Anforderungen betragen
250 und 0. Nur der erste Heizvergleich ist freigegeben. Heizuhr und
Watchdog laufen, der Fehlermerker ist null. Die vier Referenzfahrten
liefern die gleichen letzten Schreibtermine vor diesem Schnitt.

| Vergleich | Letzter Schreibabschluss ab C | OCR | Rest bei +4.398.221 | Rest bei +6.782.137 | Erste Guard-Verletzung ohne Erneuerung | Flag |
|---|---:|---:|---:|---:|---:|---:|
| Timer3 A | +3.772.234 | 64.264 | 10.054 | 742 | +6.970.906 | +6.972.186 |
| Timer5 A | +3.788.183 | 64.297 | 10.117 | 805 | +6.987.034 | +6.988.314 |

Beide Restwerte zählen Timer-Schritte. Die übrigen Zeiten zählen
CPU-Takte. Die neue Grenze reicht bis 2.528 Takte nach dem letzten
Takt vor B28543. Auch bei einer Erneuerung mit Überlauf des
16-Bit-Zielwerts bleibt der neue Vergleich auf der fortlaufenden
Zeitachse mindestens so spät wie der alte. Ohne Erneuerung müssen
mindestens fünf Zählerschritte verbleiben. Bereits bei vier scheitert
die Prüfung. Die Gegenprobe für den älteren Rückkehrpunkt prüft genau
diesen Übergang auf +5.270.554.

Die Berechnung verwendet die Vorgeschichte von Timer3 und
[Timer5](wait_rxlease.md) nur bis zum jeweiligen Schleifenkopf. Sie
verlangt ordnungsgemäße Schreiber, laufende Timer ohne Reset und
die übrigen Bedingungen der verknüpften Prüfung. Die Ausführung der
Temperaturregelung, die Lesefristen und das reale Heizverhalten sind
gesondert zu prüfen. Keine Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions. Der Prüfer
erwartet die Verzeichnisse der vier Referenzfahrten und der vier
Timer5-Spuren, die einzelnen Zeilen `CRUISELEASE` und `JOINCUT`
mit LF, dann die beiden Dateien des Speicher- und Registerpaars
von JOINCUT. Alternativ sind anstelle dieses Paars die sechs
Simulationseingaben von JOINCUT zulässig.
[Grenztests](wait_rxpostlease_test.py) prüfen auch ein zu altes
Vergleichspaar und geänderte Vorgängerdaten.
SHA-256 von `WAIT_RXPOSTLEASE` mit LF
`f7feb81805c0d96d5a7ae0bcec2b57a0c025e2bd01957a301b6bc7e5b94588f2`.
