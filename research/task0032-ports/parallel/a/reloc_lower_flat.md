# H1 · Flache Korrektur nach Freigabe am letzten Segment

RF2000-X44 Single, 64cd6eef, 02.01.2027. Der [Hosttest](reloc_lower_flat.py)
verwendet den flachen Ersatz bei gültiger Kalibrierung ohne verfügbares
Mesh. Jeder Zugriff auf die Form bricht den Test ab. Die Prüfung ergänzt
[den früheren Funktionstest](reloc_lower_resume.md) mit einem anderen
Eintritt in M400.

Zwei Basisbuchungen und ein Schritt Vorhalt ergeben drei positive
E-Pulse. Zwischen den beiden Buchungen verarbeitet der Vordergrund
das tiefere Minimum. Der SenseOffset ist jetzt null. Das veröffentlichte
Z-Ziel enthält noch den alten Offset und gilt weiterhin als erreicht.
Am Segmentende ruft Timer1 im regulären Endzweig ohne Nachfolger
`updateAdvanceSteps(move,0)` vor `finishMove(move,true)` auf. Dieser
Aufruf setzt den Vorhalt von 1 auf 0 und p von 0 auf −1.
Der Saldo p − h bleibt −1. Die Queue wird anschließend leer.

Der Test führt beide Vorhaltaufrufe und den Z- und E-Dienst aus
dem Quellstand aus. Er gibt die Geschwindigkeit, die Queue-Entnahme
und die Positionen der Dienste vor. Je 40 Kombinationen aus
I = 36 bis 40, 13/25/100/180 µm und einem Z-Angebot bei jedem
oder jedem dritten wartenden Besuch durchlaufen diese fünf Folgen.

| Zustand beim ersten neuen Z-Ziel | Ergebnis |
|---|---|
| Vor M400 war der Vergleich abgewiesen, nach Neustart DIR gesetzt | Ein Rückpuls trotz anschließendem Widerruf |
| Laufender Vergleich, DIR noch positiv | Vergleich nach Widerruf abgewiesen, nach Z-Ausgleich erneut aktiviert |
| Laufender Vergleich, DIR negativ | Ein Rückpuls trotz Widerruf |
| Rückpuls schon beendet | Kein weiterer Puls |
| Kein periodisches Ziel im ersten Besuch | `finishMotion` veröffentlicht das Ziel selbst und wartet erneut |

200/200 mit Z = 192, E netto = 2, zwei Richtungswahlen, vier
E-Pulsen und ohne Rest. Maximal 693 vorgegebene Besuche. UBSan
ohne Befund. Alle drei Mutationen scheitern an den erwarteten
Prüfstellen. Auch der gemeinsame Prüfer besteht erneut 1.920 Fälle
und erkennt seine drei Mutationen.

Das ist eine Aussage über die Reihenfolge und die Bilanz bei
angebotenen Diensten. Insbesondere beweist der Test weder die
Erreichbarkeit der eingesetzten Pulse innerhalb eines Timer1-Aufrufs
noch die Dauer bis zur nächsten Korrektur oder einen Druckbetrieb.

    python3 -B parallel/a/reloc_lower_flat.py "$FW" 3006.zip 1442.zip 3007.zip 1443.zip
    python3 -B parallel/a/reloc_lower_resume.py "$FW" 3006.zip 1442.zip 3007.zip 1443.zip
