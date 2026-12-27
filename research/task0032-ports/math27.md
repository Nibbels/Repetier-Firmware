# C27/C28 und vollständige synthetische Rampen auf dem Solo-Link vom 27. Dezember

Für das RF2000-X44 mit ELF `044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0` und HEX `371b1308dbf4d10de69b83b02c73d3fcfcc1a9cc68a41cc1a322e3591d3c12eb` stimmen ELF-Text, HEX und die Bytes aller 98.318 geprüften Disassemblierungszeilen überein. Der [Prüfer](joint_arithmetic.py) verwendet den Periodenprüfer aus `92c853c8` und die unveränderten Rechenroutinen aus der Messung zu #2979. Die Ergebnisse gelten für die vier gebundenen Builddateien. Der Status des vollständigen CI-Laufs wird separat geprüft.

Der AVR-Interpreter berechnet C27 für alle 65.536 Eingaben. Für d > 0 stimmt der Rückgabewert stets mit ⌈32.000.000 / d⌉ überein. Bei d = 0 gibt die Funktion die reservierte Null zurück. Die beiden Quotiententabellen mit 225 und 513 Einträgen und die 193 Wurzelstützwerte stimmen mit den ganzzahligen Referenzen überein und liegen komplett unter 64 KiB.

| Direkte AVR-Prüfung | Eingaben | Takte min / Median / max | Stack inkl. Rücksprung |
|---|---:|---:|---:|
| C27, 0 bis 511 | 512 | 33 / 640 / 658 | 6 B |
| C27, 512 bis 8.191 | 7.680 | 69 / 113 / 118 | 3 B |
| C27, 8.192 bis 65.535 | 57.344 | 60 / 65 / 68 | 3 B |
| C28, schneller Pfad | 7.487 | 152 / 181 / 185 | 11 B |
| C28, Rückfall | 701 | 292 / 304 / 325 | 9 B |

Die aus den verknüpften AVR-Befehlen übersetzte Hostrechnung hat alle 2.147.483.648 nichtnegativen int32-Eingaben geprüft. Für jedes Ergebnis q gilt q² ≤ x < (q + 1)². Die 1.056.964.608 Werte von 2²⁴ bis 2³⁰ − 1 benötigen 152 bis 185 Takte. Für die übrigen 1.090.519.040 Werte sind es 292 bis 325. Bei 3.842 Randwerten prüft der separate AVR-Interpreter zusätzlich Ergebnis und Taktzahl. Die Stackwerte in der Tabelle stammen aus den direkten AVR-Proben.

Die sieben Profilpaare benutzen die Energiefolge min(k·2a, v²) vom Stillstand bis zur Höchstrate v. Bremsen kehrt diese Folge um. Der Periodenteiler ist die Summe der beiden abgerundeten Randwurzeln. Am Ziel steht die Rate fest, sodass der letzte Schritt ohne Wurzelaufruf auskommt. Die Summen gelten für jede Richtung einzeln.

| v | a | Schritte | C27-Takte | C28-Takte | Gemeinsame Spitze auf / ab |
|---:|---:|---:|---:|---:|---:|
| 31.250 | 100.000 | 4.883 | 311.190 | 823.220 | 956 / 643 |
| 31.250 | 228.570 | 2.137 | 136.065 | 360.423 | 434 / 434 |
| 31.250 | 512.000 | 954 | 60.584 | 159.808 | 432 / 431 |
| 31.250 | 1.500.000 | 326 | 20.795 | 54.627 | 428 / 426 |
| 11.520 | 128.000 | 519 | 36.205 | 101.764 | 568 / 437 |
| 7.000 | 1.680.000 | 15 | 1.195 | 3.053 | 425 / 425 |
| 1.000 | 10.000 | 50 | 6.133 | 15.034 | 950 / 944 |
| **Je Richtung** | | **8.884** | **572.167** | **1.517.929** | **956 / 944** |

Die Messung umfasst den jeweiligen Helfer vom Eintritt bis einschließlich RET. Aufrufer, Timerübergaben, konkurrierende Unterbrechungen und die tatsächlichen Flankenabstände bleiben separat zu prüfen. Aus den Profilen folgt keine Freigabe für eine andere Pulsgruppierung oder den gesamten H1-Zeitnachweis.

Der reproduzierbare Prüflauf benötigt Python ab 3.11, einen C11-Compiler, den Firmwarestand `92c853c816a87ebafe1fb12def40e025cdf3eb31` in `SRC` und die Beobachterwerkzeuge `0e71ea8a15103c89ce9c47b9260db9541e0947a2` in `OBS`. Als Eingabe dient das vollständige Standardarchiv mit veröffentlichter SHA-256. Der Treiber erwartet einen neuen Ausgabepfad.

```sh
python3 -B "$R/joint_arithmetic.py" "$SRC" "$OBS" "$ZIP" math27.json --sha256 "$DIGEST"
```

Der erste Lauf erfolgte getrennt mit `--scope profiles` und `--scope roots`. Für die Vorabprüfung wurde anstelle des Archivs das Verzeichnis mit `stats.json` und dem Unterordner `RF2000-X44` übergeben und `--sha256` weggelassen. Beide Varianten prüfen dieselben vier Eingaben. Die Archivprüfung kontrolliert zusätzlich den Firmwarestand, den dokumentierten Build und den Periodenbericht.
