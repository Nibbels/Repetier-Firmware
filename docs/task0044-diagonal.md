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

## Ergebnis für 0032 und 0044

**Die Taktgröße entscheidet.** 5×5 und 6×5 sind verschiedene Wege pro Primärschritt. Eine ruhige Primärschrittrate kann dabei eine unruhige Bahn bedeuten. Im begrenzten Diagonalversuch beseitigt eine streckenbezogene Taktung fast den gesamten Unterschied. Sie setzt am Zeitmaß an. Jerk prüft weiter den Sprung der Motoranteile, Advance bestimmt den Druckvorhalt. Es werden weder G1 zusammengelegt noch XY-Endpunkte verschoben.

Der [Forschungsstand d0848ea8](https://github.com/Nibbels/Repetier-Firmware/tree/d0848ea8ab100b5a573c7e4af0529c5784e03c77/research/task0044-lookahead) enthält die Gegenproben. Produktions- und regulärer Testbaum stimmen mit [Main nach PR 265](https://github.com/Nibbels/Repetier-Firmware/commit/64c42da17c0ee4893487846a4f9d5a4b33d03969) überein. Die Untersuchung läuft getrennt von [UI-PR 266](https://github.com/Nibbels/Repetier-Firmware/pull/266) und der gemeinsamen Abnahme durch 0032/0039. Der frühere [Versuch mit bis zu 201 E-Rückpulsen](task0044-reservations.md#versetzter-start-auf-der-diagonalen) bleibt verworfen.

## Vom Motorwechsel zur Bahngeschwindigkeit

### Die erste Gegenprobe fällt beim XY-Vergleich durch

Der [isolierte Versuch 421da234](https://github.com/Nibbels/Repetier-Firmware/commit/421da234adf7309d1fa6f96f936e33a706dd740f) erweitert die Vorschau über kompatible XY-Hauptachswechsel. Für Primärlängen n und m, Motorschritte aᵢ und bᵢ, Teilung pᵢ in mm/Schritt sowie gemeinsame Rate U ist der Betrag des Geschwindigkeitswechsels bei übereinstimmenden Vorzeichen

$$
 |Δv_i| = U p_i |a_i m - b_i n|/(n m).
$$

Die Summe für XY muss einschließlich der Reserve von drei Schritten/s je Achse ins Jerk-Budget passen. E wird getrennt geprüft. Im Rückwärtslauf begrenzt das Quadrat der zulässigen Übergangsrate die Bremsenergie zusätzlich zur Länge der bereits bekannten Folge. Nur wenn diese Grenze beide angrenzenden Maxima unterschreitet, belegt sie `vEnd`, markiert über das freie oberste Bit des gesättigten Bremsbeitrags. Das erfordert vor einer Übernahme einen neuen Nachweis aller Schreibzugriffe und Verbraucher. Die Reserve der aktuellen Slots bleibt erhalten.

Für geeignete kurze XY-Druckbewegungen folgt der Vorhalt zunächst dem größeren **ungerundeten** angeforderten Motorweg. Die zusätzliche Begrenzung auf die Beschleunigung Uₘₐₓ/(2K) mit K = L/1000 s ist eine Heuristik zur Druckrampe. Der Versuch kann die konfigurierte Beschleunigung nur senken. Ein Unterschied der beiden Vorhaltfaktoren von weniger als einem idealen E-Schritt bei gemeinsamer Rate garantiert allein keine geringe Zahl realer Richtungswechsel.

| Vorbefüllte 37 Segmente, ohne E, 160 Schritte/mm und Jerk 10 | PR 265 | Versuch | unabhängige Hüllkurve |
|---|---:|---:|---:|
| Ein Wechsel 8×7 / 7×8 | 110,436 ms | 88,232 ms | 88,202 ms |
| Ständiger Wechsel 8×7 / 7×8 | 181,793 ms | 88,292 ms | 88,237 ms |
| Echte 90°-Ecke | 115,950 ms | 115,950 ms | 115,063 ms |

Der [erweiterte Rastertest](https://github.com/Nibbels/Repetier-Firmware/blob/421da234adf7309d1fa6f96f936e33a706dd740f/tests/task0044-grid.cpp) prüft 296 bereits vorbereitete Schrittpositionen × zwei Bahnen × drei Anlässe. Alle 1.776 Stop-, Pause- und Direktanforderungen auf der 40er-Queue erfüllen die unabhängige Bremsrechnung. Der [G1-Stromtest](https://github.com/Nibbels/Repetier-Firmware/blob/421da234adf7309d1fa6f96f936e33a706dd740f/tests/task0044-stream.inc) kontrolliert bei geänderter Hauptachse beide echten Projektionen und den E-Sprung. Die Hostprüfungen für 24/32/40/48 Slots, Advance, Sehnen, Nachschub, Pause, die Paarübergänge und den bisherigen Publikationsprüfer liefen lokal. Das erfasst keinen verriegelten Vollabbruch auf dem gelinkten neuen Bild.

Von 1.088 gepaarten Hostläufen waren 868 schneller, 141 gleich lang und 79 langsamer. 680 hatten weniger, 383 gleich viele und 25 bis zu drei zusätzliche Rückpulse. Bei den 220 gezielten Diagonalen verschwanden alle 65.632 gezählten Täler der Primärrate in der Bahnmitte. Trotzdem nahm die relative XY-Spanne über einen G1 in 132 und über acht G1 in **184** Fällen zu. Die neue XY-Prüfung schlägt auf diesem Versuch erwartungsgemäß an. Der [Folgecommit](https://github.com/Nibbels/Repetier-Firmware/commit/2fd7ac0e5dec0a51fdf228becd0e18666acd234c) stellt die Referenz wieder her.

**Lokale AVR-Größenprobe nur für diesen verworfenen Versuch.** Mit den UI-Dateien von e580a1f8 ergibt sich der Produktionsbaum `41cac116b449ab1ea262090357aa6a817329cd8a`. Der native Layout-Probelink mit AVR GCC 7.3.0, LTO16, ergibt vor Padding 253.904 B und 5.600 B statisches SRAM auf RF2000 sowie 253.864 B und 5.620 B auf v2. Beide Layoutprüfungen scheitern an der Grenze 253.440 B mit beiden Margen. Es fehlen 464 bzw. 424 B. Keine Queue-Verkleinerung, kein fertiges Recovery-Image. Für das folgende Zeitmodell gibt es noch keine AVR-Größe.

### Weshalb eine Streckenkorrektur hilft

Im zweiten Versuch haben beide Achsen jeweils fünf oder sechs Schritte. Bei gleicher Primärrate bewegt sich eine 5×5-Sehne je Primärschritt um √2 Motorteilungen, eine 6×5-Sehne um √61/6. Für 5×6 gegen 6×5 ändern sich beide Motoranteile um jeweils 1/6. Bei 152,38 Schritten/mm und 8 mm/s XY-Jerk ergibt sich mit Reserve die Obergrenze ⌊3 × (8 × 152,38 − 6)⌋ = 3.639 Primärschritte/s. Das entspricht auf den gemischten Sehnen rund 31,09 mm/s. Die ausgeglichenen Sehnen würden mit demselben Takt rund 33,77 mm/s erreichen.

Die [Projektion](../research/task0044-lookahead/diagonal_projection.py) setzt stattdessen die Dauer eines Primärschritts ins Verhältnis zur zurückgelegten Strecke. Bei 5×5 und 6×6 ist die ideale Verlängerung gegenüber 5×6 und 6×5 der Faktor 6√(2/61) ≈ 1,086429. Derselbe Wegmaßstab wird für den ungerundeten Extrusionsvorhalt berücksichtigt. Die E-Basisschritte und deren Übertrag bleiben unverändert.

- Die geometrische Referenz rundet den Zeitfaktor auf 20 Nachkommabits nach oben. Der einfachere Vergleich über die Achssumme ergibt den Faktor 12/11. Dabei verschlechtert sich die relative Acht-G1-Spanne noch in vier Fällen.
- Die Ganzzahlrechnung Q7 nutzt 139/128. Zum vorhandenen Timerintervall T kommen für die ausgeglichenen Sehnen ⌈11T/128⌉ Takte. Für alle 7.278 möglichen positiven Summen der beiden ganzzahligen Geschwindigkeitswurzeln im Test liegt der absolute relative Periodenfehler unter 0,05 % gegenüber dem idealen Streckenfaktor. Die Zusatzrechnung passt in 32 Bit. Vorhalt und Nachschub beziehen sich ebenfalls auf die skalierte Strecke. Diese Rechnung ist kein Laufzeitnachweis.
- Die Prüfung umfasst die 64 geordneten Paare der vier XY-Projektionen mit je null oder einem E-Basisschritt bei gleicher Bezugsrate. Für andere Winkel und Schrittmuster fehlen allgemeine Transformations- und Bremsnachweise. **139/128 ist kein universeller Korrekturfaktor.** Auch eine exakt ausgerichtete Gerade ohne wechselnde Projektion kann mit diesem vorsorglichen Deckel unnötig langsam bleiben.

### Direkter Vergleich mit 1 µm Startversatz

500 G1 mit 0,05 mm bei F3600 und L20. Angegeben ist die nominelle Zeit bis Ende XY. Die E-Zählung enthält den abschließenden Ausgleich. In allen vier Fällen bleiben netto 256 E-Schritte.

| Variante | Zeit | XY über einzelne G1 in der Mitte | Rückpulse |
|---|---:|---:|---:|
| Integrierte Referenz | 1,602750 s | 15,547–17,357 mm/s | 2 |
| Primärrate allein | 0,801544 s | 31,085–33,772 mm/s | 2 |
| Geometrische Referenz | 0,848222 s | 31,08488–31,08506 mm/s | 1 |
| Q7 | 0,847977 s | 31,085–31,098 mm/s | 1 |

Bei L32 gehen die Rückpulse von vier auf zwei zurück, bei L40 von zehn auf drei. Der eine L20-Rückpuls entsteht erst nach Ende XY. Beim Start ohne Versatz braucht Q7 mit L20 0,847473 s. Die drei Nachkommastellen der mm/s-Werte beschreiben ausschließlich das Timermodell.

### Nachschub getrennt prüfen

| Beobachtung gegenüber PR 265 | 220 Fälle ohne künstliche Wartezeit | 162 Fälle mit vorgegebenen Ankünften |
|---|---:|---:|
| Kürzere / gleiche / längere XY-Zeit | 220 / 0 / 0 | 119 / 0 / 43 |
| Zeitänderung | −47,353 bis −44,206 % | −47,353 bis +2,658 % |
| Kleinere / gleiche / größere relative Spanne je G1 | 220 / 0 / 0 | 154 / 0 / 8 |
| Kleinere / gleiche / größere relative Spanne über acht G1 | 220 / 0 / 0 | 138 / 0 / 24 |
| Weniger / gleich viele / mehr E-Rückpulse | 207 / 13 / 0 | 136 / 23 / 3 |
| Summe aller Rückpulse | 985 → 486 | 932 → 444 |

Die getakteten Folgen beginnen mit 20 angenommenen G1 und 0,375 E-Schritt Rest. Jeweils 27 Fälle nutzen 1,10 / 1,85 / 2,60 / 3,80 / 6,25 ms Abstand oder 1,10 ms mit zusätzlichen 20 ms alle 50 G1. Der Host liefert bereits dekodierte Züge. Keiner der beiden Stände leert in diesen 162 Fällen vorzeitig die Queue. Die angenommene Ankunftsrate ist keine Aussage über den UART-Durchsatz.

Bei Q7 mit umgerechneter Nachschubmessung allein stieg die relative Acht-G1-Spanne in 62 Fällen. Die hier ausgewertete mildere Regel lässt das anfängliche Paket mit identischem Zeitstempel aus dem ersten Messintervall heraus und korrigiert unter 10 beziehungsweise über 28 belegten Plätzen um 1/128. Die zusätzliche Verlangsamung bei sehr niedriger Füllung bleibt bestehen. Damit bleiben 24 Verschlechterungen, zwölf bei 1,85 und zwölf bei 2,60 ms. In der Spitze dauert die Bewegung mit dieser Einstellung etwas länger als mit der stärkeren Regel (+2,658 statt +2,031 % gegenüber PR 265). Die Zahlen sind Versuchsparameter, keine neuen Firmwarevorgaben.

Die drei zusätzlichen Rückpulse liegen bei 3,80 ms, +3 µm, L20 und den Formen exakt, absolut gerundet und leicht geneigt. Jeweils **ein zusätzlicher Rückpuls** entsteht beim Ausgleich nach der XY-Bewegung, insgesamt zwei statt einem. Die drei entsprechenden L32-Fälle verschieben bei gleicher Summe von drei Rückpulsen je zwei in den letzten G1. In der mittleren Bahnzone bleibt Q7 in allen 382 Läufen ohne Rückpuls. Anhand der Pulszählung lässt sich die reale Düsenkraft nicht bestimmen.

## Reproduktion und Nachweisgrenze

Der [Testtreiber](../research/task0044-lookahead/diagonal_control.py) erzeugt auf d0848ea8 die Referenz mit `--matrix-only` für die 220 Versatzfälle und `--paced-only` für die 162 Ankünfte. Die Projektion benötigt den lokal verfügbaren Git-Stand 421da234 und einen unveränderten Produktions- und Testbaum von 64c42da1. Sie erzeugt nur in einem temporären Verzeichnis den geänderten Hostlauf. Die Modelle heißen `sum`, `euclidean` und `fixed`, für die letzte Spalte gilt `fixed` mit `--gentle` und `--paced-only`. Die 220 Fälle von `fixed` mit und ohne `--gentle` liefern identische Dateien. `--compare` des Testtreibers prüft die beiden CSV-Ausgaben der jeweils gleichen Auswahl. `--check-xy` verlangt auf der 220er-Matrix zwei strikt kleinere relative Spannen. Die Umgebungsvariable `RFX_DIAG_REVERSE` protokolliert die Zahl abgeschlossener G1 beim Rückpuls oder den Ausgleich nach Queue-Ende. Bei den 162 Fällen sind die betroffenen nullbasierten Kennungen 33/87/141 und 34/88/142. Die vollständigen 1.088 Paare stammen aus dem davor geprüften Primärratenversuch, **keine Extrapolation des Q7-Versuchs**.

Die Auswertung ermittelt pro G1 aus gezählten X/Y-Flanken und den nominellen Timerintervallen die Länge der gerundeten Sehne pro Zeit, bei acht G1 die Summe der acht Sehnenlängen pro Gesamtzeit. Sie trennt auch wiederholte G1 im selben Slot. Gemessen werden die mittleren 300 von 500 Befehlen. Die relative Spanne ist (Maximum − Minimum)/(Maximum + Minimum). Täler zählen Anstiege der abgeschlossenen Primärrate nach einem Abfall unter Auslassung gleicher Werte. Die Endlagen, Flankenbilanzen, E-Rest, ausgegebenen Nettoschritte und Stillstand werden separat geprüft. Es sind Hostläufe ohne reale Interruptlast, Mechanik, Filament, DMS oder gekoppelten Z-Ausgleich. Der Q7-Timer hat die 1.776 Schnittprüfungen des früheren Versuchs noch nicht selbst durchlaufen.

## Weiterarbeit

Für beliebige XY-Züge ist der Weg je Primärschritt `d = hypot(ΔX_mm, ΔY_mm)/n`. Bei einem gemeinsamen Bezugsweg d₀ ist die virtuelle Rate U = v/d₀, die physische Primärrate U × d₀/d. Damit hängen Übergang, Beschleunigung, Bremsenergie, Extrusionsvorhalt und Nachschub am selben Wegmaßstab. Zwei benachbarte Züge müssen weiterhin mit ihren jeweiligen **signierten** Motorprojektionen geprüft werden. Einen Wechsel des Bezugswegs darf man nicht als unveränderte Energie übertragen. Erfordert die allgemeine Lösung einen Eingriff in Timer1, sind zuerst die Kosten einer im Vordergrund vorbereiteten Umrechnung gegen die tatsächlichen Fristen zu prüfen. Der Zeitfaktor gehört weder als 5/6-Sonderfall noch als zusätzlicher ungeprüfter Modus in die Firmware.

### Forschungsauftrag abgeschlossen

[Worker-Bericht](../coordination/tasks/Task0044-refill-research.md) und [Gegenprobe mit Timer0 und Advance](task0044-diagonal-clock.md). Der ursprüngliche Umfang folgt zur Einordnung.

Arbeite ausschließlich an der Host-Gegenprobe auf d0848ea8, lokal und ohne Änderungen an Main, PR 266, Produktionsquellen oder 0032-Prüfwerkzeugen. Prüfe für die 24 schlechteren Acht-G1-Fälle, ob die Füllstandskorrektur, die Millisekundenauflösung oder die physische Ankunft die Schwankung verursacht. Vergleiche je eine isolierte Änderung mit denselben Ankunftszeiten und liefere den kleinsten Gegenfall einschließlich Zeit, Füllstand, XY-Sehnen und Rückpulsposition. Kontrolliere anschließend zwischen den bisherigen Stützstellen und mit gestörter Ankunft. Ziel ist eine kleinere Spanne ohne neue Queue-Leerläufe oder zusätzliche Rückpulse in der Bahnmitte. Keinen Parameter nur anhand der 24 Beispiele festschreiben. Die allgemeine Geschwindigkeits- und Bremsrechnung bleibt bei 0044, die gemeinsame Qualifikation bei 0032/0039.
