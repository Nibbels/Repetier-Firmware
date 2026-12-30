# X44 · Eintrittszustände für N203 bis N218

Der [Prüfer](wait_rxruncut.py) setzt die Referenzfahrt von
#2995 ab dem [vorigen Paket](wait_rxrisecut.md) fort. Alle
Zeiten zählen CPU-Takte ab C = 120.474.342. Speicher, Register
und die beiden Nachfolger jedes aktiven Eintrags werden gemäß
[der gemeinsamen Prüfung](wait_rxfullcut.md) mit dem
[Bewegungsmodell](wait_rxrunx.md) verglichen.

Der negative Z-Puls fällt in N211. Der Haupteintritt nach
X6000 liegt bei 20.429.838. Die drei zusätzlichen Grenzen nach
X6002, X6003 und X6004 binden den Verlauf vor und nach der
Korrektur. Die Alternativen bei geänderter Unterbrechungsfolge
sind in der Bewegungsrechnung gesondert zu behandeln.

## Z-Flanken und Füllstand

Die vier Pausenspuren enthalten im geprüften Abschnitt ein
negatives Z-Schrittpaar bei 20.443.130 und 20.443.214.
Der zugehörige Timer1-Dienst beginnt bei 20.442.134 und
endet bei 20.447.084. Die Soll- und Istkorrektur stimmen
an allen 16 Paketeintritten überein. Ab N212 beträgt
die Korrektur −6 Schritte.

Seit dem letzten Eingang der Vorgängergruppe verzeichnet der
Prüfer 16 Entnahmen und 16 Veröffentlichungen. Der
kleinste Füllstand beträgt 39, am Ende sind 40 Einträge
belegt. Die [Tests](wait_rxruncut_test.py) prüfen alle
Eingänge und die Ablehnung einer fehlenden Flanke.

## Wiederholung

`joint.wait_rxruncut` erhält die Eingaben des [Vorgängers](wait_rxrisecut.md)
mit der zusätzlichen Ergebniszeile RUNGRID direkt vor den sechs
Simulationseingaben. Diese Prüfung bindet Zustände. Die gemeinsamen
Lesefristen und eine Freigabe am Gerät bleiben gesonderte Aufgaben.

SHA-256 von `WAIT_RXRUNCUT` samt LF
`c015d220b495d614c8f551134d8929a100636da9ae1b0bda49e72db3c9d9e76e`.
