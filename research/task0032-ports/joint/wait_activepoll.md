# X44 · Timer5 und der Abstand der TX-Prüfungen

Im [V2-Profil](wait_activedirect.md) liegt **höchstens eine reguläre
Erneuerung bei `0xefce` zwischen zwei aufeinanderfolgenden aktiven
TX-Proben**. Eine Ausnahme bleibt bei der Rücknahme einer Z-Korrektur
durch `setHomed`. Die Aussage gilt für die verknüpfte Firmware #2995
mit intaktem Stapel, korrekten Speicherzugriffen und einem Vordergrund.
Für den betrachteten Abschnitt bleiben Terminal, Wiederholungsphase,
Verlustbits und der Fehler beim blockierenden Schreiben null.

## Welche Wege einen Poll erzwingen

Der [Prüfer](wait_activepoll.py) verfolgt alle Aufrufe von
`serviceTemperatureTick` bei `0x70d2`. Über `0x70e0` und `0x2ba12`
kann jeder Aufruf höchstens einmal das Vergleichsregister von Timer5
erneuern. Die Fortsetzungen erreichen keinen zweiten Schreibzugriff.
Der weitere Zugang zum Watchdog bei `0x3b158` gehört zur
PID-Selbstkalibrierung und entfällt im geprüften Befehlsprofil.

| Aufruf | Herkunft | Vorangehende Transportprüfung |
|---|---|---|
| `0x9ed4` | Periodischer Dienst | `0x9ecc` |
| `0x3635c` | Äußere Schleife | `0x3634e` |
| `0x8fee` | Thermischer Sonderdienst | Alle elf Zugänge führen über `0x70ea` |
| `0x1f5ee` | EEPROM-Dienst | Im Profil unerreichbar |
| `0x1fee0` | Warten auf die Z-Korrektur | Kein Poll in der Schleife |

Die Rückwärtssuche endet an den Aufrufen von `0x70ea`. Beim
Sonderdienst umfasst sie 53 Knoten einschließlich des Sprungs
`0x9e1c`. Auch die beiden dort vorangestellten Helfer erreichen
keine Erneuerung. Der Dienst bei `0x70ea` ruft zwingend `0xf258`
auf und erneuert selbst nie.

Auch ohne vorgemerktes ACK erreicht der gesunde Transportdienst die
Zeitprobe bei `0xd3de` oder er deaktiviert die Fortschrittsfrist bei
`0xf27c`. Die zweite Möglichkeit unterbricht die Folge der aktiven
Proben. 128 vorbereitete Durchläufe prüfen beide ACK-Zustände und alle
64 Belegungen des TX-Rings. Bei einem Fehler kann der Dienst früher
zurückkehren. Die Schranke gilt nur vor einem solchen Fehler.

## Verbleibende Ausnahme und Zeitgrenze

Von sieben Zugängen zu `disableCMPnow(true)` erreicht das Profil nur
`0x5614` aus `setHomed`. Dessen sechs erreichbare Aufrufe gehören zum
Homing und zum Abschalten der Schrittmotoren. Nach dem Löschen des
Zielwerts prüft `0x1fed4`, ob noch eine Korrektur möglich ist.
Bei gleichen 32-Bit-Werten für Ziel `0x046a` und Ist `0x046e` ergibt
der geschützte Vergleich null. Dann entfällt `0x1fee0` vollständig.
Es genügt diese Gleichheit bei jeder ersten Prüfung auf diesem Weg.
Die Kompensation während der Druckbewegungen bleibt zulässig.

Bei einer vorbereiteten Restkorrektur von einem Schritt und freier
Bewegungsrichtung liefert der verknüpfte Test dagegen wahr. Die
Schleife über `0x1fefc` erlaubt wiederholte Temperaturdienste ohne
TX-Prüfung. Der Graph allein liefert dafür keine endliche Obergrenze.

Sei k die Zahl der **tatsächlichen** Erneuerungen über `0x1fee0`
zwischen zwei aufeinanderfolgenden aktiven Proben ohne Rücksetzung.
Dann liegen höchstens 1 + k Erneuerungen dazwischen. Bei durchgehend
gültiger thermischer Frist und maximaler Dauer D eines Intervalls
ohne Erneuerung folgt für [H](wait_activereplay.md) die Grenze
`H ≤ (2 + k) · D` in derselben Zeitbasis. Anfang und Ende können
jeweils ein ganzes Intervall beitragen. Für k = 0 genügen zwei
Intervalle. Die Umrechnung in Millisekunden, das Einhalten der
thermischen Frist und die Voraussetzungen für k bleiben getrennt
nachzuweisen.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2,
Quellstand `1b16d032` und Arduino-Archiv #2995. Optional folgt als
drittes Argument das Elternverzeichnis von `Repetier`.

```sh
python3 -B -m unittest joint.wait_activepoll_test
python3 -B joint/wait_activepoll.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile einschließlich LF
`f9798d9cad737dff228ceffe2161773c3f62a1d135be1d2d5a736fb6f0150a92`.
Die [Gegenproben](wait_activepoll_test.py) prüfen zusätzliche Zugänge,
ausgelassene Dienste und die Intervallgrenzen. Keine bedingungslose
Kürzung der Paarliste und keine Hardwarefreigabe.
