# X44 · Eintrittszustände für N188 bis N202

Der [Prüfer](wait_rxrisecut.py) setzt die Referenzfahrt von
#2995 ab dem [vorigen Paket](wait_rxfullcut.md) fort. Alle
Zeiten zählen CPU-Takte ab C = 120.474.342. Speicher, Register
und die beiden Nachfolger jedes aktiven Eintrags werden gemäß
[der gemeinsamen Prüfung](wait_rxfullcut.md) mit dem
[Bewegungsmodell](wait_rxrisex.md) verglichen.

Beim Eintritt N197 nach X5578 ist die Z-Korrektur bereits ausgeführt.
Der zusätzliche Schnitt X5579 bei 18.971.299 bindet PC 0x3438c,
SP 8612 und das dritte Byte im FIFO. Zwei Paketbytes sind gelesen.
Damit kann die gemeinsame Rechnung den Folgeteil separat prüfen.

## Z-Flanken und Füllstand

Die vier Pausenspuren enthalten im geprüften Abschnitt ein
negatives Z-Schrittpaar bei 18.941.762 und 18.941.846.
Der zugehörige Timer1-Dienst beginnt bei 18.940.137 und
endet bei 18.942.502. Die Soll- und Istkorrektur stimmen
an allen 15 Paketeintritten überein. Ab N197 beträgt
die Korrektur −5 Schritte.

Seit dem letzten Eingang der Vorgängergruppe verzeichnet der
Prüfer 16 Entnahmen und 15 Veröffentlichungen. Der
kleinste Füllstand beträgt 39, am Ende sind 39 Einträge
belegt. Die [Tests](wait_rxrisecut_test.py) prüfen alle
Eingänge und die Ablehnung einer fehlenden Flanke.

## Wiederholung

`joint.wait_rxrisecut` erhält die Eingaben des [Vorgängers](wait_rxfullcut.md)
mit der zusätzlichen Ergebniszeile RISEGRID direkt vor den sechs
Simulationseingaben. Diese Prüfung bindet Zustände. Die gemeinsamen
Lesefristen und eine Freigabe am Gerät bleiben gesonderte Aufgaben.

SHA-256 von `WAIT_RXRISECUT` samt LF
`e3f71d374514eca5c7018b9469b6fe75dd4e9714699f55f4cdad82e273a39617`.
