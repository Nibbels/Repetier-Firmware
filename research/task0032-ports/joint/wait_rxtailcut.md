# X44 · Eintrittszustände für N139 bis N158

Der [Prüfer](wait_rxtailcut.py) setzt die Referenzfahrt von #2995
ab den [gesicherten Zuständen](wait_rxslowcut.md) fort. Er bindet
20 freie Vordergrundeintritte nach Timer1-RETI, zwei Schleifenköpfe
und drei weitere Paketgrenzen an PC, SP und die jeweilige Prüfsumme
über 8.704 Bytes Speicher und 32 Register. Alle Zeiten zählen
CPU-Takte ab C = 120.474.342.

## Drei kurze Abstände

| Paket | Gewählter Eintritt | Abstand zum ersten Byteende | Zweiter geprüfter Eintritt |
|---|---:|---:|---|
| N139 | X4094 bei 13.182.954 | 52 | X4093 bei 13.179.123 |
| N140 | X4122 bei 13.288.889 | 3.913 | X4123 bei 13.292.392 mit fälligem COMPB und aktivem COMPA |
| N153 | X4387 bei 14.346.146 | 26 | X4386 bei 14.342.177 |

Die drei zusätzlichen Grenzen stehen unter `extra`. Am gewählten
Eintritt jedes Pakets sind alle vorangegangenen Bytes gelesen.
N144 und N154 beginnen mit aktivem COMPA. Die Kalender- und
Bewegungsprüfungen müssen den Sperrdienst dort noch zulassen.

## Speicher und Korrektur

Die [Bewegungstabelle](wait_rxtailx.md) umfasst N102 bis N126.
Der Prüfer nimmt den Speicher bei 13.103.529 nach X4073 und
stellt vor dem Tabellenvergleich bei N102 die ursprünglichen
30 Schritte aus elf verbleibenden wieder her. In jedem neuen
Schnitt werden der aktive Eintrag mit seinem tatsächlichen Rest
und beide Nachfolger vollständig verglichen. In allen vier
Pausenspuren liegen zwischen X4073 und dem Ende des N158-Fensters
14 Entnahmen und 20 Veröffentlichungen. Der Füllstand sinkt
höchstens auf 29 und endet bei 36.

Alle vier Spuren zeigen von 14.566.003 bis 14.566.087 genau
einen negativen Z-Puls im Timer1-Dienst bei 14.565.089. Das
N155-Fenster endet bei 14.517.782. N156 beginnt nach dem
Puls bei 14.581.766. Der Eintrittswert von Z sinkt von 255 auf
254. Soll- und Istkorrektur stimmen jeweils überein. Die
[Tests](wait_rxtailcut_test.py) prüfen auch verlorene Dienste,
vertauschte Flanken und eine falsche Richtung.

Die Eintrittszustände gelten für die geprüften Eingaben. Sie
ersetzen keine gemeinsame Zeitrechnung und keine Abnahme am Gerät.

## Wiederholung

`joint.wait_rxtailcut` erhält die Ergebniszeilen POSTFG, MORECUT,
MORESPAN und TURNGRID, das Verzeichnis der vier Pausenspuren,
die Ergebniszeilen SHIFTGRID und TAILGRID und die sechs
Simulationseingaben in der Reihenfolge von
[TURNCUT](wait_rxturncut.md). Die Ergebniszeilen enthalten LF.

SHA-256 von `WAIT_RXTAILCUT` samt LF
`6a59cad5318afa90a4ef632d22b9f6392d8c4f9c7bf07bfb441d550b25bf3a9c`.
