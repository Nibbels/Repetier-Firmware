# X44 · Eintrittszustände für N219 bis N234

Der [Prüfer](wait_rxflowcut.py) setzt die Referenzfahrt von
#2995 ab dem [vorigen Paket](wait_rxruncut.md) fort. Alle
Zeiten zählen CPU-Takte ab C = 120.474.342. Speicher, Register
und die beiden Nachfolger jedes aktiven Eintrags werden gemäß
[der gemeinsamen Prüfung](wait_rxfullcut.md) mit dem
[Bewegungsmodell](wait_rxflowx.md) verglichen.

Vor N224 ist die nächste negative Z-Korrektur beendet. Am
Eintritt nach X6398 ist Z gleich 249. Von N223 und N233 ist beim
Eintritt noch ein COMPA-Sperrdienst zu berücksichtigen.

## Z-Flanken und Füllstand

Die vier Pausenspuren enthalten im geprüften Abschnitt ein
negatives Z-Schrittpaar bei 21.777.298 und 21.777.382.
Der zugehörige Timer1-Dienst beginnt bei 21.776.384 und
endet bei 21.778.046. Die Soll- und Istkorrektur stimmen
an allen 16 Paketeintritten überein. Ab N224 beträgt
die Korrektur −7 Schritte.

Seit dem letzten Eingang der Vorgängergruppe verzeichnet der
Prüfer 16 Entnahmen und 15 Veröffentlichungen. Der
kleinste Füllstand beträgt 38, am Ende sind 39 Einträge
belegt. Die [Tests](wait_rxflowcut_test.py) prüfen alle
Eingänge und die Ablehnung einer fehlenden Flanke.

## Wiederholung

`joint.wait_rxflowcut` erhält die Eingaben des [Vorgängers](wait_rxruncut.md)
mit der zusätzlichen Ergebniszeile FLOWGRID direkt vor den sechs
Simulationseingaben. Diese Prüfung bindet Zustände. Die gemeinsamen
Lesefristen und eine Freigabe am Gerät bleiben gesonderte Aufgaben.

SHA-256 von `WAIT_RXFLOWCUT` samt LF
`953616575d4371d7adf8ca998e7a0c289eca1c63a86f3d727fb0e02a1ce222b9`.
