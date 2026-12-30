# X44 · Die erste negative Z-Korrektur zwischen N137 und N138

**Die Höhe wechselt rechnerisch bei X4038. Der Drucker setzt den
Schritt in den vier simulierten Fahrten bei X4068 um.** Zwischen
diesen beiden Punkten liegen 30 X-Schritte. Für den Zeitnachweis
kommt es darauf an, wann der Vordergrund die neue Höhe abruft und
wann er den Korrekturauftrag veröffentlicht.

Der [Prüfer](wait_rxslowz.py) wertet das [externe Profil](wait_job.py)
für jeden nominellen X-Wert von 30 bis 3.047 aus. Bei Y0, Z256 und
unveränderten Versätzen ist die Höhe bis einschließlich 2.665 null,
von 2.666 bis 3.046 gleich −1 und bei 3.047 gleich −2. Die Nummer
des X-Schritts liegt um 1.372 höher als die Koordinate. Die erste
negative Höhe ist somit erst nach dem letzten für N136 behandelten
Schritt erreichbar.

## Der offene Auftrag

Auf #2995 setzt COMPB in `HAL.cpp` das Bit `compensationTick`
abwechselnd nach 62 und 63 Diensten. Das geprüfte Textsegment
enthält den Zähler bei SRAM 0x0200, das Bit bei 0x04fc und die
Phase bei 0x04fd. Der Abruf ab 0xde1a löscht das Bit vor der
Berechnung. Der G1-Pfad in `Commands.cpp` ruft nach erfolgreichem
Abruf die Berechnung bei 0x9ec8 auf. Die Veröffentlichung des
Ziels in `BedMesh.cpp` ab 0x7900 folgt der Positionsaufnahme.
Es gelten der normale G1-Betrieb ohne M400, Diagnose oder
EEPROM-Arbeit und die unveränderten Freigaben des Profils.

| Takte ab C | Zustand |
|---|---|
| +12.995.869 | Äußerer Schleifenkopf, Bit aus, Zähler 2, kein älterer Auftrag in Bearbeitung |
| +13.001.434 | Flag B30062, dessen Dienst das Bit setzt |
| +13.010.208 | Eingang N137, Bit gesetzt, Ziel und Korrektur null |
| +13.026.066 | Ende des Nachlaufs von N137 |
| +13.028.077 | Bit weiter gesetzt, Ziel und Korrektur null |
| +13.077.046 | X4066, Bit weiter gesetzt |
| +13.080.983 | X4067, Bit abgeholt, Ziel noch null |
| +13.084.461 bis +13.084.545 | Negativer Z-Impuls in X4068 |
| +13.085.211 | Ziel und Korrektur −1, Z255 |
| +13.103.529 | Eingang N138, unverändert |
| +13.119.322 | Ende des Nachlaufs von N138 |

Vor B30125 bei +13.259.482 gibt es kein erneutes Setzen.
Der noch offene Auftrag 2.011 Takte nach Ende des N137-Fensters
schließt damit einen früheren Abruf nach B30062 aus. Zwischen
Abruf und Impuls liegen alle denkbaren Abtastpositionen auf
derselben Höhe. Die [Flanken](wait_rxslowcut.md) und der
[ausgeglichene Zustand](wait_rxslowx.md) am nächsten Eingang
werden separat geprüft.

Der zusätzliche Nachweis setzt die acht gebundenen Zwischenzustände
voraus. Die Zeit der Abholung ist eine Beobachtung. Für einen
anderen Ablauf, in dem das Bit früher abgeholt wird, folgt keine
Freigabe. Die Zuordnung von X4038 zur Queue beruht auf den
veröffentlichten Schritten einschließlich Wiederholungen und folgt
nicht allein aus der Paketnummer.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxslowz_test
python3 -B joint/wait_rxslowz.py "$W/2995.zip" "$W/fg25-slowcut.out" "$W/mot25-slowx.out" "$W/cal25-shiftgrid.out" "$W/snap25"
```

Statt des Verzeichnisses sind die sechs Boot-Eingaben von
[TURNCUT](wait_rxturncut.md) möglich. Die Dateinamen der privaten
Abbilder entsprechen den acht Zeitpunkten in `STATES`. SHA-256
von `WAIT_RXSLOWZ` einschließlich LF
`718cf9c717eb6ac34984c7007f642fd7d9cffab6b12b501d2697c545136a664c`.
