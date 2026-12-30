# X44 · Temperaturdienst beim zweiten ASCII-Block

**Am Schleifenkopf bei 114.628.895 ist kein Temperaturtick offen.**
Bis einschließlich 114.680.494 kann kein neuer hinzukommen. In diesem
Fenster läuft daher auch kein `Extruder::manageTemperatures()`.
Die letzte Grenze liegt 1.279 Takte nach dem LF von N14.

Der [Prüfer](wait_rxtick.py) verbindet das Programm von Arduino #2995
mit den vier [Referenzpräfixen](wait_actual.py) und den zugehörigen
[Timer5-Protokollen](wait_rxlease.md). Für die Zeit nach der
[Hostfreigabe](wait_activeascii_host.md) benötigt er weder gemessene
Dienstzeiten noch eine Annahme über rechtzeitige UART-Lesungen.

## 65 Veröffentlichungen und 65 Entnahmen

Im Graphen von Timer0 COMPB führt jeder vollständige Weg genau einmal
über den Zähler bei `0xdfe6`. Er beginnt bei null. Der Sonderfall 196
setzt nur `featureTick`. Beim Erreichen von 391 setzt der Vektor den
Zähler zurück und schreibt bei `0xe2e4` eine Eins nach `0x04d0`.
Die verknüpfte Prüfung durchläuft alle 391 Startwerte mit beiden
möglichen alten Werten des Temperaturbits.

| Vor der Freigabe am Schleifenkopf | Ergebnis je Lauf |
|---|---:|
| Abgeschlossene COMPB-Aufrufe | 25.460 |
| Gesetzte Temperaturticks | 65 |
| Letzter setzender Aufruf | B25415 |
| Dessen RETI | 114.442.008 |
| Erneuerungen des Timer5-Vergleichs bei `0xefce` | 65 |
| Letzte Erneuerung | 114.459.912 |
| Rest des COMPB-Zählers | 45 |

Der erste mögliche Tick und alle gezählten Erneuerungen liegen nach
dem ersten Besuch des äußeren Schleifenkopfs. Unter den
[Dispatcherbedingungen](wait_activedirect.md) bleibt der alternative
Aufruf bei `0x3b158` unerreichbar. Der ungefilterte Graph lässt ihn zu.
Die [Prüfung der Aufrufer](wait_activepoll.md) zeigt für jede gezählte
Erneuerung einen eigenen Eintritt über `0x70d2`. Dieser Weg verlangt
ein zuvor gelesenes gesetztes Bit, löscht es bei `0x70dc` und kann
höchstens einmal erneuern.

Die Anfangsbelegung ist null. Zwischen zwei erfolgreichen Entnahmen
muss COMPB das Bit mindestens einmal gesetzt haben. Auch wenn COMPB
zwischen Lesen und Löschen unterbricht, kann dies nur einen Tick
zusammenfallen lassen. Die 65 Erneuerungen benötigen bereits alle
65 Veröffentlichungen. Damit ist das Bit bei der Freigabe null.
Ein bloßer Zeitvergleich der jeweils letzten Veröffentlichung und
Erneuerung würde dafür nicht reichen.

`manageTemperatures()` hat genau den Aufrufer bei `0x70e0`.
Weder der Dienst noch seine Unteraufrufe erreichen den äußeren
Schleifenkopf bei `0x36304`. Beim Hostereignis läuft daher kein
früherer Dienst mehr. Die Aufrufe zur Prüfung des Bits bleiben möglich.

## Obergrenze bis zum Ende des Fensters

Ab dem Schleifenkopf bleiben 51.599 Takte. Für alle 1.077 Zustände
des verknüpften COMPB-Graphen werden PUSH, POP, LDS und STS mit
zwei Takten bewertet, andere Befehle mit einem. Eintritt und RETI
bleiben unberechnet. Selbst der kürzeste Weg kostet so 206 Takte.
Der Zähler kann auch in einem nur teilweise ausgeführten Aufruf
höchstens einmal fortschreiten.

Damit sind höchstens `1 + ⌊51.599 / 206⌋ = 251` weitere Fortschaltungen
möglich. Der Stand erreicht höchstens 296 und bleibt unter 391.
Diese Rechnung benötigt nach dem Schleifenkopf kein festes COMPB-Raster.
Sie setzt gültige Speicherobjekte, das AVR-Aufrufprotokoll, intakte
Register und Rückkehradressen, die geprüften Schreiber und einen
ununterbrochenen Betrieb ohne Neustart voraus. Die Aussage betrifft
den Temperaturtick und den daran gebundenen Regleraufruf. M104, M105
und die laufende Heizungs-PWM erfordern eigene Betrachtungen.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2
und Quellstand `1b16d032`. Die Verzeichnisse enthalten die vier
`pause-*.json` und die vier `t5-*.json` mit den geprüften SHA-256-Werten.

```sh
python3 -B -m unittest joint.wait_rxtick_test
python3 -B joint/wait_rxtick.py "$W/source" "$W/2995.zip" "$W/observe4" "$W/joined8" | tail -1 | sha256sum
```

Der Prüfer verwirft neun Operandänderungen. Die
[vier Tests](wait_rxtick_test.py) prüfen auch verlorene Ticks und
den letzten möglichen Teilaufruf. SHA-256 der Ergebniszeile samt LF
`c92762d4cb0f391525b8260d40f1229604dc6b612e3bdbfa05d906491db14c14`.
Keine Hardwarefreigabe.
