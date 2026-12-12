# Task0044 · Flache Hauptachswechsel und kurze Diagonalen

## Welche Information geht bei der Schrittrundung verloren?

In der [Gegenprobe mit 500 G1](task0044-reservations.md#versetzter-start-auf-der-diagonalen) wachsen X und Y um je 0,05/√2 mm. Bei 152,38 Schritten/mm sind das 5,387 Schritte. Bei X=Y=10 mm ergeben G1 4 und 5 zusammen (5,5)+(6,6), bei Start Y=10,001 mm (5,6)+(6,5). Beide Male beginnt die Bewegung am Motorpunkt (1524,1524) und beide Teilsummen sind (11,11). Das Verschieben der Sollbahn verändert 154 der 500 ganzzahligen Schrittepaare. Ein echter Tangentenwechsel und das Wandern der Rundungsgrenze sind aus zwei Schrittpaaren allein nicht eindeutig unterscheidbar.

Der [integrierte Planer](https://github.com/Nibbels/Repetier-Firmware/blob/64c42da17c0ee4893487846a4f9d5a4b33d03969/Repetier/MoveQueue.cpp#L111-L158) übergibt das Quadrat der Primärschrittrate verlustfrei. Wechselt die Hauptachse, endet die Freigabe über mehrere Segmente. Weitere Grenzen greifen bei variabler XY-Projektion mit Advance sowie bei wechselnder E-Schrittbelegung und unterschiedlichem Vorhaltfaktor. Die gesicherte Paargrenze bleibt bestehen. Schon bei ausgeschalteter Extrusion und ohne Z-Bewegung ist der [Hauptachseneffekt](task0044-reference.md) reproduzierbar.

## Vergleich der Planungsebenen

| Geprüfter Quellstand | Beobachtung im Code |
|---|---|
| [Marlin 2.1.3](https://github.com/MarlinFirmware/Marlin/blob/1f3bcf236341b088251353026ab3757dd101e4d4/Marlin/src/module/planner.cpp#L1021-L1207) | Vor- und Rücklauf über quadrierte Bahngeschwindigkeit. [Kartesische Distanzen](https://github.com/MarlinFirmware/Marlin/blob/1f3bcf236341b088251353026ab3757dd101e4d4/Marlin/src/module/planner.cpp#L1964-L2081) können auf gerundeten Schritten beruhen. [Junction Deviation](https://github.com/MarlinFirmware/Marlin/blob/1f3bcf236341b088251353026ab3757dd101e4d4/Marlin/src/module/planner.cpp#L2514-L2579) verwendet je nach Konfiguration kartesische Eingabedifferenzen oder diese Distanzen. Die lokale Winkelgrenze kann daher rasterabhängig sein. |
| [Repetier V1 AVR](https://github.com/repetier/RepetierFirmware/blob/7cb3741323ba45537eceb4d54e99b1cbdedf2739/src/ArduinoAVR/Repetier/motion.cpp#L420-L542) | Getrennte Schritt- und mm-Differenzen. Hauptachse für den Schritttakt. [Vor- und Rücklauf](https://github.com/repetier/RepetierFirmware/blob/7cb3741323ba45537eceb4d54e99b1cbdedf2739/src/ArduinoAVR/Repetier/motion.cpp#L1058-L1158) mit Weg und Bahngeschwindigkeit. |
| [Repetier V2](https://github.com/repetier/RepetierFirmware/blob/5f8bba857b0a17ed757063e2952897ef9dbed303/src/Repetier/src/motion/MotionLevel1.cpp#L1040-L1205) | Richtung, Weg, Achsanteile und Druckvorhalt im Bahnmodell. [Level 2](https://github.com/repetier/RepetierFirmware/blob/5f8bba857b0a17ed757063e2952897ef9dbed303/src/Repetier/src/motion/MotionLevel2.cpp#L213-L232) interpoliert die Position, berücksichtigt die Bettkorrektur und transformiert dann zu Motorschritten. |
| [RepRapFirmware 3.7-dev](https://github.com/Duet3D/RepRapFirmware/blob/6f8cc390f10ee54c2fab54c7d1342d6f273b9cb2/src/Movement/DDA.cpp#L306-L321) | Beim kartesischen Standardzug separate Endschritte und Richtungsdifferenzen. [MatchSpeeds](https://github.com/Duet3D/RepRapFirmware/blob/6f8cc390f10ee54c2fab54c7d1342d6f273b9cb2/src/Movement/DDA.cpp#L1064-L1082) begrenzt den Geschwindigkeitswechsel je Antrieb. |
| [Klipper](https://github.com/Klipper3d/klipper/blob/9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247/klippy/toolhead.py#L12-L193) | Richtungsvektoren vor der Motorschrittrundung, Winkel- und Kurzsegmentgrenzen, zusätzliche Begrenzung der Spitzen durch minimum_cruise_ratio. [Druckvorhalt](https://github.com/Klipper3d/klipper/blob/9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247/klippy/chelper/kin_extruder.c#L23-L50) separat im Extruder. |

Bei keinem dieser Standardpfade ist ein Abbruch der Vorschau allein wegen eines Wechsels der schrittreichsten Achse erkennbar. Daraus folgt keine Gleichheit ihrer Eckmodelle oder E-Ausgaben. Die Trennung bei Repetier V2 zeigt, dass Bettkorrektur eine achsunabhängige Planung zulässt. RFx000 muss den tatsächlichen Aktivierungszeitpunkt, Z/ECMP, DMS, E und Abbruch weiterhin selbst prüfen.

## Isolierte Gegenprobe mit Klippers Originalplaner

Der [Testtreiber](../research/task0044-lookahead/klipper_control.py) prüft die beiden Originaldateien per SHA-256 und verwendet die unveränderten Funktionen aus dem verlinkten Commit. Eingabe ist das Wurzelverzeichnis dieses Klipper-Stands. 500 kartesische Bewegungen mit 0,002 mm E je G1, 60 mm/s, Bahnbeschleunigung 1000 mm/s², square_corner_velocity 5 mm/s, minimum_cruise_ratio 0,5 und E-Eckgrenze 1 mm/s. Bei beiden Anfangsfüllungen ergaben sich dieselben Bewegungszeiten. Gezählt sind strikte lokale Minima der Übergangsgeschwindigkeit mit mehr als 0,00001 mm/s Differenz gegenüber beiden Nachbarn.

| Eingabe | Y+0 µm | Y+1 µm | Täler 0 / 1 µm |
|---|---:|---:|---:|
| Unveränderte Sollpunkte | 0,476667 s | 0,476667 s | 0 / 0 |
| Absolute Punkte auf 0,001 mm gerundet | 0,476674 s | 0,476674 s | 0 / 0 |
| Künstlich vorab auf 152,38 Schritte/mm gerundete Punkte | 0,476709 s | 1,263850 s | 0 / 76 |

Nur die letzte Zeile verfälscht bewusst die Eingabe. Das ist keine normale Klipper-Option. Sie isoliert den Effekt der scheinbaren Winkel. Der Versuch enthält keine Schritterzeugung, Druckvorhaltfilterung, UART- oder CPU-Messung. Er vergleicht auch keine gleich kalibrierten Firmwaregeschwindigkeiten. Klipper erhält eine Bahnbeschleunigung, RFx begrenzt die Motorachsen. Der Vergleich mit unveränderten Grenzwerten innerhalb eines jeweiligen Planers ist aussagekräftig.
