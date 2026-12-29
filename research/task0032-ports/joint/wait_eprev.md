# X44 · E-Schritt vor der Heizfreigabe

Für beide `step`-Fälle aus [wait_erx.py](wait_erx.py) kann ein vorheriger
Timer0-COMPA die vorbereitete E-Bilanz und das nächste Vergleichsziel
erzeugen. Beim Eintritt in die Heizfunktion steht TCNT0 auf 213 mit
Vorteilerphase null. Es bleiben P = 1, W = 0, I = 36 und DIR = +1.
Alle Zeiten in der Tabelle beziehen sich auf diesen Eintritt.

| Altes OCR0A | Auswahl | TCNT0-Probe | Neues OCR0A | Ende RETI | Nächstes OCF0A |
|---:|---:|---:|---:|---:|---:|
| 185 | −1727 | 188 | 225 | −1496 | +832 |
| 201 | −703 | 204 | 241 | −472 | +1856 |

[wait_eprev.py](wait_eprev.py) startet mit P = 2, W = 0, I = 36,
DIR = +1, aktivem Advance, Relax-Zähler 70, bereitem E0 und freien
Schutzprüfungen.
TCNT0 ist zunächst gleich dem alten OCR0A. Im Modell setzt die nächste
/64-Flanke OCF0A. Einen CPU-Takt später wird Vektor 21 ausgewählt.
Ab Auswahl steigt STEP von E0 bei +115 und fällt bei +146.
Der Befehl bei `0xda80` liest den Zähler bei +184. Die Firmware
schreibt die Probe plus 37 bei +188 nach OCR0A und quittiert OCF0A bei
+190. RETI endet bei +231. Danach läuft allein das Timermodell weiter.

`check(root,archive)` nutzt [wait_tx.inputs](wait_tx.py) für #2995.
Mit den zusätzlichen Archiven #1431, #3000, #1436 prüft
[wait_grant_pair](wait_grant_pair.py) die vier Abbilder. Alle 128
ausgeführten Befehlsadressen und die zugehörigen Maschinenbytes
stimmen überein. [Die Gegenproben](wait_eprev_test.py)
ändern unter anderem Zugriffsort, Zeitpunkt, Wert und Reihenfolge.

Der Timer enthält hier nur Vergleichskanal A. Im regulären PWM-Raster
liegt bei Startwert 185 noch ein COMPB für OCR0B = 192 vor dem
Heizaufruf. Der Wechsel auf OCR0B = 0 und die Bedienung dieses Flags
bleiben getrennte Voraussetzungen für den Eintritt in die Heizfunktion.
Aus dem E-Vorlauf folgt keine COMPB-Frist.

Offen bleiben die Entstehung der ursprünglichen zwei Schritte und der
gemeinsame Vorlauf mit Queue, Z-Korrektur, UART und Heizregelung.
Der Prüfer führt keinen Vordergrund in der Zeit bis zum Heizaufruf aus.
Das Ergebnis gilt nur für den E-Ausschnitt im Modell.
