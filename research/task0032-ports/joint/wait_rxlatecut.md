# X44 · Timerzustände vor N71 bis N76

Der [Prüfer](wait_rxlatecut.py) verlängert die Fahrt von
[POSTCUT](wait_rxpostcut.md). Die Orte sind jeweils die
Instruktionsgrenzen nach dem angegebenen X-Schritt und der ersten
Vordergrundinstruktion nach RETI. Alle Zeiten sind Takte ab
C = 120.474.342. A, B und O bezeichnen die jeweiligen Fälligkeiten
vor der Interruptauswahl. Ein Strich kennzeichnet maskiertes A.

| RX | Aktiv | X | Schnitt | Byteende | Timer1 | A | B | O |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| N71 | N26 | 1707 | 5882588 | 5883644 | 5882604 | – | 5882586 | 5882522 |
| N72 | N27 | 1749 | 6011509 | 6013700 | 6012298 | 6012058 | 6013658 | 6013594 |
| N73 | N30 | 1829 | 6225691 | 6226451 | 6225759 | – | 6226650 | 6226586 |
| N74 | N32 | 1897 | 6392922 | 6393978 | 6393985 | – | 6394586 | 6406810 |
| N75 | N33 | 1944 | 6510447 | 6510866 | 6511390 | 6511706 | 6513370 | 6521498 |
| N76 | N35 | 1989 | 6623892 | 6625364 | 6624894 | – | 6623962 | 6636186 |

## Anstehende Ereignisse

Bei N71 sind O seit 66 und B seit zwei Takten fällig. B kann an
dieser Grenze starten. Bis zum Timer1-Termin bleiben 16 Takte.
Das alte A-Flag aus dem nächsten Umlauf nach der Abschaltung ist
gesetzt, aber maskiert. TIFR0 ist sieben, davon sind fünf durch
TIMSK0 freigegeben. Der Feature-Zähler berücksichtigt das
ausstehende B noch nicht.

Bei N72 und N75 ist der E-Puls zurückgekehrt und der Saldo
ausgeglichen. COMPA bleibt eingeschaltet. Die nächste Fälligkeit
liegt 549 beziehungsweise 1259 Takte nach dem Schnitt. Der
Prüfer liest auf einer Kopie des Timer0-Modells Zählerstand,
OCR0A und Flags und gleicht die Uhr mit dem Overflow ab.
Bei 64 Takten pro Zählschritt liegt das Ereignis eine Flanke
nach Gleichheit mit OCR0A. Im Schnitt ist das A-Flag in beiden
Fällen noch frei.

| RX | TCNT0 | OCR0A | TIFR0 | TIMSK0 |
|---|---:|---:|---:|---:|
| N71 | 1 | 186 | 7 | 5 |
| N72 | 223 | 231 | 0 | 7 |
| N73 | 242 | 32 | 0 | 5 |
| N74 | 39 | 102 | 0 | 5 |
| N75 | 83 | 102 | 0 | 7 |
| N76 | 63 | 116 | 0 | 5 |

## Gültigkeit

N71 und N73 liegen direkt am Übergang, mit 31 ausstehenden
Schritten im neuen Eintrag. Der Prüfer gleicht die beobachteten
Energiewerte für N71 und N72 mit der Beschleunigung ab Ende N24
ab, für N73 ab Ende N28. Die übrigen drei Schnitte zeigen 9390
Schritte pro Sekunde. Diese Vergleiche gelten an den einzelnen
Stellen. Für die Strecken dazwischen bleiben der Nachweis der
Bewegungspfade und die Zeitrechnung erforderlich.

B28348 liegt zwischen den ersten beiden Schnitten. Alle sechs
zeigen einen leeren Feature-Speicher und Druckzähler null.
Die enge Vordergrundschranke gilt mit den Voraussetzungen von
[POSTFG](wait_rxpostfg.md) bis einschließlich C + 6.779.609.
Eine Freigabe am Gerät folgt daraus nicht.

## Wiederholung

Die Eingaben sind wie bei POSTCUT die Ergebniszeile
`WAIT_RXPOSTFG` mit LF und die sechs Simulationseingaben.
POSTCUT wird rekonstruiert und anhand seiner Prüfsumme geprüft.
Der [Gegencheck](wait_rxlatecut_test.py) erwartet das Verzeichnis
mit allen vier Pausenläufen und die Ergebnisdatei. Er prüft
auch die bereits überfälligen Termine an der Grenze von N71
sowie die nächsten A-Termine von N72 und N75. Alle Teile
verlangen aktive Assertions.

SHA-256 von `WAIT_RXLATECUT` samt LF
`fd3bf9769d35975f4bd8a90d678ee57639019e92f2d26a8fd902106a13e647b7`.
