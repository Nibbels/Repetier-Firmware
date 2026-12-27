# Hostprüfung der beiden Wachstumsvarianten

[solo_growth_host.py](solo_growth_host.py) prüft den Quellstand und das Archiv von #2995. Anschließend erzeugt es `growth` und `xygrowth` mit [solo_growth_build.py](solo_growth_build.py). Für beide muss der erzeugte MotionPlanner exakt `change(text, 'growth')` entsprechen. Der Test zählt bei der Wiedergabe zusätzlich, wie oft die neue Begrenzung greift.

Alle acht Ergebniswerte stimmen in jedem Fall mit #2995 überein. Das gilt je Variante für 936 Solo-Rasterfälle, 204 Solo-Phasen, drei gemischte Solo-Fahrten und neun Zweitool-Kontrollen. Die neue Begrenzung greift in **keinem der 1.152 Fälle**. Diese Matrix prüft daher nur auf Nebenwirkungen.

### Gezielte Prüfung des Zählers und der Begrenzung

[solo_growth_window.py](solo_growth_window.py) kompiliert `ShortRun` und `recordSupply` direkt aus dem ursprünglichen und dem geänderten MotionPlanner mit C++11 und UBSan. Uhr, Warteschlange und Bewegungsdaten sind vorgegeben. Beide Varianten verwenden denselben geänderten Code für die Schätzung.

Je Fassung prüft das Programm 69.552 Kombinationen aus Intervallzahl 1 bis 8, möglicher gespeicherter Teilsumme und nächster Länge 2 bis 64. In 49.959 Fällen wird die Summe weiter gespeichert. Ihr Höchstwert beträgt 192, damit reicht ein Byte. Fünf Kombinationen ergeben vor der Auswertung 256. In allen fünf Fällen wird die volle Summe ausgewertet und das Fenster zurückgesetzt.

Die Belegung vor der Veröffentlichung wächst in den drei simulierten Fahrten ohne Pause von 22 bei N37 auf 29 bei N44. Ab N38 ergeben sieben Abschnitte mit abwechselnd 30 und 31 Schritten zusammen 213 Schritte. Der Test übernimmt die Zeitabstände der Veröffentlichungen ab N37, auf Millisekunden gerundet. Er setzt für alle drei Fälle eine **synthetische Anfangsschätzung von 8.800 Schritten/s** und legt den Überlauf der 32-Bit-Uhr ins Fenster.

| Zeitverlauf bei 0 ms Pause | Dauer N37–N44 | Beobachtung in Schritten/s | Schätzung #2995 | Schätzung mit Begrenzung |
|---|---:|---:|---:|---:|
| #2995 | 125 ms | 1.704 | 7.026 | 7.700 |
| XY plain | 117 ms | 1.820 | 7.055 | 7.700 |
| XY prefix | 142 ms | 1.500 | 6.975 | 7.700 |

Die Begrenzung greift dreimal. Bei einem fehlenden Belegungszuwachs (22 bis 28) sowie bei niedriger (6 bis 13) und hoher Belegung (25 bis 32) bleiben alle neun Gegenproben auf Referenzwerten. Die interne AVR-Uhr, der tatsächliche Schätzwert bei N37 und die Wirkung auf die Bewegung lassen sich aus dieser gezielten Hostprüfung allein nicht bestimmen.

### Wiederholung

`R` enthält die Prüfskripte neben `solo_growth_build.py`, `CURRENT` den Quellstand von #2995 und `ARDUINO` den Pfad zum zugehörigen ZIP-Archiv. Beide Aufrufe laufen nacheinander mit Python ab 3.11.

```sh
python3 -B "$R/solo_growth_host.py" "$CURRENT" "$ARDUINO"
python3 -B "$R/solo_growth_window.py" "$CURRENT"
```
