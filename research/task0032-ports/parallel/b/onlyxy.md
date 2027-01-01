# Welche geplanten Bewegungen bestätigen die Lage?

Die [niedrige Schichtfolge von A](https://github.com/Nibbels/Repetier-Firmware/blob/267b96c458a129622e313ad508ce54b6d4a11708/research/task0032-ports/parallel/a/hop.cpp)
ergibt auch im verknüpften AVR-Programm eine falsche erste Lage.
Der Vergleich deckt den echten G1-Dispatcher und dessen Weitergabe
der Bewegungsmerkmale an PrintLayers ab. Er ergänzt die [frühere
Probe am Ausblendende](hop.md).

**Ablauf.** RF2000-X44. Start vor Planung, X65 Y40 Z0,125 E0,
keine bestätigte Lage. Höhen in Schritten zu 1/1.280 mm. Die ersten
beiden XY-Lagen sind 256 und 512. Alle E-Änderungen betragen 1/8 mm
mit 35 Grundschritten. Rückzug, Hub auf 768, zurück auf 512 und
wieder XY-Druck. Danach folgt auf 768 die nächste XY-Lage. Der
Wiedervorschub erfolgt je nach Zeile vor oder nach der Rückkehr.
Die beiden letzten Zeilen enthalten eine echte Ablage oben. Ein
neuer Beginn bei der nachfolgenden Abwärtsfolge ist hier die
**erwartete** Gegenprobe.

| Wiedervorschub | Ausblendbereich auf 1f6acee1 | Soll mit positiver XY-Bedingung |
|---|---:|---:|
| E nach der Rückkehr | 256…576 | 256…576 |
| E auf der Hubhöhe | 512…832 | 256…576 |
| ZE während des Hubs | 512…832 | 256…576 |
| XY mit E auf der Hubhöhe | 512…832 | 512…832 |
| XYZ mit E während des Hubs | 512…832 | 512…832 |

**Einfluss.** Die Zustände werden auf RAM-Kopien mit ausgeführtem
Nenn-Z ausgewertet. Das Mesh hat am Messort −16 und am höchsten
Punkt 0. Die Korrektur ist der neu berechnete Sollwert bei ZMotion
+12. Die angewandte Korrektur bei +16 bleibt dabei unverändert
null. Der Prüfer kontrolliert außerdem den ersten und letzten
inneren Wert des Ausblendbereichs.

| Ausblendbereich | Z-Sollkorrektur bei 512 | ECMP bei 512 | Z-Sollkorrektur bei 768 | ECMP bei 768 |
|---|---:|---:|---:|---:|
| 256…576 | −3 | 419.430 | 0 | 104.858 |
| 512…832 | −16 | 0 | −3 | 419.430 |

[onlyxy.py](onlyxy.py) als Modul `parallel.b.onlyxy` mit
[Archivpaar und Quellen von deposition](deposition.md), aktive
Assertions. Die beiden Bilder durchlaufen alle fünf Planungen.
Der abweichende Fall ist eine Verlagerung der Ausblendung um
256 Schritte oder 0,2 mm. Die Differenz des Z-Ziels an der
zweiten Lage ist hier 13 Schritte oder 0,01015625 mm.
Die Probe umfasst keine Zeitannahme, keine Motorausgabe und keine
Annahme zur Häufigkeit von Wiedervorschüben oben.
