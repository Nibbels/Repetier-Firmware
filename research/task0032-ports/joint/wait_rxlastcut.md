# X44 · Eintrittszustände für N235 bis N237

Der [Prüfer](wait_rxlastcut.py) setzt die Referenzfahrt von
#2995 ab dem [vorigen Paket](wait_rxflowcut.md) fort. Alle
Zeiten zählen CPU-Takte ab C = 120.474.342. Speicher, Register
und die beiden Nachfolger jedes aktiven Eintrags werden gemäß
[der gemeinsamen Prüfung](wait_rxfullcut.md) mit dem
[Bewegungsmodell](wait_rxlastx.md) verglichen.

Die Z-Korrektur zwischen N236 und N237 führt zu Z gleich 248.
Der letzte Haupteintritt liegt bei 23.054.408 nach X6765.
N238 ist wegen der unterschiedlichen Pausenverläufe gesondert
zu behandeln.

## Z-Flanken und Füllstand

Die vier Pausenspuren enthalten im geprüften Abschnitt ein
negatives Z-Schrittpaar bei 23.036.789 und 23.036.873.
Der zugehörige Timer1-Dienst beginnt bei 23.035.875 und
endet bei 23.038.094. Die Soll- und Istkorrektur stimmen
an allen 3 Paketeintritten überein. Ab N237 beträgt
die Korrektur −8 Schritte.

Seit dem letzten Eingang der Vorgängergruppe verzeichnet der
Prüfer 4 Entnahmen und 3 Veröffentlichungen. Der
kleinste Füllstand beträgt 39, am Ende sind 39 Einträge
belegt. Die [Tests](wait_rxlastcut_test.py) prüfen alle
Eingänge und die Ablehnung einer fehlenden Flanke.

## Wiederholung

`joint.wait_rxlastcut` erhält die Eingaben des [Vorgängers](wait_rxflowcut.md)
mit der zusätzlichen Ergebniszeile LASTGRID direkt vor den sechs
Simulationseingaben. Diese Prüfung bindet Zustände. Die gemeinsamen
Lesefristen und eine Freigabe am Gerät bleiben gesonderte Aufgaben.

SHA-256 von `WAIT_RXLASTCUT` samt LF
`25a1a4da963f3f58d28786cb1d1fa21d999346b2950adadbf30d294b95309b67`.
