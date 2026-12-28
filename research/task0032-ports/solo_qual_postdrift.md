# Solo X44 · Initialisierung der Driftmessung

**Die einzige Schreibstelle mit Y-Fortschaltung im Vordergrund schreibt 28 Bytes in `Calibration::scanPressure`.** Der [Prüfer](solo_qual_postdrift.py) verfolgt auf Arduino #2997 und Native #1433 den Beginn der Stabilitätsmessung ab 0x1b9ee. Bei schon laufender Messung wird der Abschnitt übersprungen. Vor dem ersten Schleifeneintritt stehen Anfangsadresse und Länge fest. Nur der Rücksprung nach dem Dekrement erreicht den Speicherbefehl erneut.

| Stelle | Bereich einschließlich | Bytes |
|---|---|---:|
| 0x1ba3e mit Y+ | 0x09b6 bis 0x09d1 | 28 |
| 0x1ba48 mit X+ | 0x0972 bis 0x09b1 | 64 |
| 0x1ba4e bis 0x1ba5a mit STS | 0x09b2 bis 0x09b5 | 4 |

Die erste Schleife übernimmt die Anfangsadresse aus X. Sie lässt Z unverändert. Die zweite beginnt mit der Übernahme von Z in X. Beide speichern r1, danach folgen vier Bytes des Zeitstempels. Die drei Bereiche sind disjunkt und liegen innerhalb der 228 Bytes bei 0x0950 bis 0x0a33. Die Symboltabelle beider Archive bestätigt das Objekt. Für die Zählung der Y-Stellen zählt nur der erste Befehl und dieser nur einmal.

Die [Rahmenprüfung](solo_qual_frame.md) bleibt aktiv. Wie dort gelten die Voraussetzungen zu Registererhalt, unveränderten Ablagen und Speicherbesitz. Die Adressgrenzen sind unabhängig vom Wert in r1. Diese Prüfung bewertet weder die Messdaten noch die übrigen X-Zugriffe. Zehn Änderungen an Befehlen oder Operanden und drei zusätzliche Eingänge in den Kontrollfluss müssen pro Programm abgewiesen werden. `releaseProof=False`.

Mit Python ab 3.11 und aktiven Assertions aus diesem Verzeichnis ausführen.

```sh
python3 -IB solo_qual_postdrift.py 2997.zip 1433.zip
```
