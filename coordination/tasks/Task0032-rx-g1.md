# Task0032 · RX unter Last und G1-Durchsatz

**Entwicklungsstand vom 15.12.2026.** [PR #286](https://github.com/Nibbels/Repetier-Firmware/pull/286) enthält die Änderungen aus #285, die kürzeren SenseOffset-Sperren und den günstigeren TX-Leerlauf. Die Varianten sind aufeinander aufgebaut. Nur ein gemeinsamer Kandidat kommt für die Integration infrage. Hostkredit 127, pro Besuch höchstens 127 gelesene Bytes, nutzbarer RX-Ring 255. Unveränderte Funktionen und Frequenzen. [Rampenrechnung, Quellen und heißer Gegenfall](Task0032-rx-rampe.md).

## Zuordnung der Messungen

| Kürzel | Entwicklungsstand auf GitHub | Lokales AVR-Bild | Repetier-Teilbaum |
|---|---|---|---|
| R2 | [f78fedb5](https://github.com/Nibbels/Repetier-Firmware/commit/f78fedb53f0ec461e9f8a5672d4ea99bf9d16876) | 9e0b570b | a603b1e7 |
| R3 | [8f7c88e1](https://github.com/Nibbels/Repetier-Firmware/commit/8f7c88e120a2bb81b9a80711b5eea434f0c36da4) | 93764e0f | f06f9a0d |
| R4 | [3accd642](https://github.com/Nibbels/Repetier-Firmware/commit/3accd642463b37f2457a8fd9eec64c781593f4c6) | 55be6d85 | e24d44f9 |
| TX | [7d414902](https://github.com/Nibbels/Repetier-Firmware/commit/7d4149023744b077e980af1faa02ce6e98ce33e0) | 8e271144 | 0ae30b84 |

Alle Zahlen unten stammen aus lokalen, gelinkten AVR-Bildern. Die Messwerke sind an Build, ELF und Quellen gebunden. Die PR-Prüfungen laufen separat. Lokale Archiv-SHA-256 für R4 1f34d1807b2cdc3ee56ac4959d3d716d760384e04f089265b7a41447cfa6c9fa und TX 218e5d10d02d2ff7069dbc5c5637a94902494c4995a930bee5ef526c8bb147d5. Der TX-Versuch hat auf dem RF2000 noch 370 Byte Flashreserve, auf v2 bleiben 2.449 Byte SRAM vor Stack und Laufzeitbedarf. Bei vier lokalen Builds je Kandidat sind Recovery, Transportprüfung und IRQ-Inventar durchgelaufen. Diese Zahlen sind keine globale Frist- oder Stackfreigabe.

## RF2000 · 20.000 Kommentarbytes je Sekunde

Sechs V2-G1 mit je 512 X und 64 E, danach 10.000 Bytes über einen offenen halben Sekundenabschnitt. Die Zahl links ist die maximale Belegung des RX-Rings, rechts der kleinste Abstand in CPU-Takten vom beendeten UDR-Lesen bis zum dritten Zeichenabschluss. Jede positive Zeile erfordert eine vollständige Fahrt mit 3.072 X und 384 E netto ohne Stopp. Zeiten bei 16 MHz. Die Geschwindigkeit ist die Anforderung.

| Last, B und G1-Versatz in Takten | R2 | R3 | R4 | TX |
|---|---:|---:|---:|---:|
| 60 mit Advance, ADC-Rampe, B64, 320 | 116 / +280 | 116 / +275 | 115 / +231 | 115 / +247 |
| 75 ohne Advance, fest, B64, 0 | 118 / +114 | 116 / +245 | 115 / +170 | 116 / +251 |
| 75 mit Advance, fest, B64, 0 | 215 / +233 | 190 / +121 | 202 / +122 | 176 / +235 |
| 75 mit Advance, fest, B160, 0 | 213 / +304 | 143 / +325 | 202 / +221 | 188 / +302 |
| 60 mit Advance, heiß, B64, 320 | 14 bei DOR / −75 | 88 / +71 | 88 / +137 | 85 / +213 |
| 75 mit Advance, heiß, B64, 0 | offen | offen | 221 / +159 | 196 / +318 |

TX schließt die vier Standardversätze bei 75 mit Advance, fest, B64 ab. Für 0, 640, 4.096 und 16.000 Takte betragen die Paare 176 / +235, 176 / +235, 185 / +181 und 179 / +123. Neun kurze TX-Fälle insgesamt. Zwischen zwei gemessenen Startlagen sind schlechtere Ergebnisse möglich.

[Reproduktion und Gegenproben](https://github.com/Nibbels/Repetier-Firmware/tree/425e6a3c0adc63abf4505e48780f38cb2cd150e2/tools/task0032) mit g1_rx_ring, g1_rx_heat und g1_hot_dor. Für den zusätzlichen heißen 75er-Fall dient der Prüfschalter `--fast`. Falsche Zuordnung zum 60er-Fall wurde abgewiesen. Das heiße Modell nimmt einen bereits eingeschwungenen Zustand bei 200 °C an. Bei 60 verkürzt R4 die beobachtete Körperzeit der gültigen Kontextprüfung von 354 auf 220 Takte und die längste vollständige zugehörige Sperre von 504 auf 370. Die gesamte DMS-Rechenzeit im 500-ms-Fenster beträgt R3 771.588 und R4 772.520 Takte. Das Entfernen der doppelten Prüfung und das Verschieben der Vordergrundbedingungen haben unterschiedliche Wirkungen. Der knappste Punkt von R4 liegt nun im Timer1 mit verschachteltem PWM-, E- und Überlaufdienst.

## Was kostet eine Funktion?

[Prüfer im Kandidaten](https://github.com/Nibbels/Repetier-Firmware/tree/7d4149023744b077e980af1faa02ce6e98ce33e0/tools/task0032) g1_rx_idle, g1_rx_mix und g1_rx_advance_cost. Alle Zeitangaben beziehen sich auf die unten genannten Fälle. Der DMS-Dienst versorgt mehrere Funktionen. Sein Aufwand lässt sich nicht vollständig SenseOffset zuschreiben.

- Bei leerem TX sinkt die isolierte Transportprüfung auf jedem Board von 173 auf 128 Takte, Stack innerhalb dieses Aufrufs von 31 auf 10 Byte. Die vier aktiven Proben kosten je einen Takt mehr. Stack dort unverändert bis 38 Byte. Der Helfer kostet zwei zusätzliche Byte Flash und kein statisches SRAM. Alle neun betroffenen Hostprüfungen liefen durch.
- R3, 60 mit Advance, heiß, im selben 500-ms-Fenster kosten Timer1 exklusiv 4.026.737, UART-RX 820.000, DMS 771.588, Lesen 770.104, Transportkontrollen 451.185, Temperaturregelung 87.736 und langsame Anzeige 8.750 von acht Millionen Takten. Die Anteile sind nicht auf andere Lasten übertragbar.
- Advance 20 ms gegenüber 0, 75 fest B64, zusammen 3.072 Timer1-Aufrufe mit X-Schritt und alle Timer0-E-Dienste, verschachtelte Zeit einmal gezählt. Zusätzliche CPU-Zeit R2 300.551, R3 299.834, R4 301.723 Takte. Das entspricht etwa 18,8 ms CPU-Arbeit je Versuch. Das Abschalten würde die Extrusion ändern. Der breite Ring vor R2 lief auch ohne Advance über.

## 96 echte V2-G1 auf gleicher Geraden

Mit g1_rx_credit und g1_rx_credit_check. RF2000, festes ADC-Profil, B64, G1-Versatz 0, 60 mm/s mit Advance, 96 × 32 X und 4 E, pro Segment rund 0,210 mm. 1.728 Wirebytes, höchstens sieben offene 18-Byte-Befehle, kein Kommentarverkehr. Alle drei Läufe bestätigen jedes G1, ohne internen Queueleerlauf oder Nullratenübergang. Höchster Rückstand 126. Der Prüfer gleicht die Drahtdaten unabhängig ab und weist 18 Veränderungen je Spur zurück.

| Bild | G1/s bis letzte Bestätigung | G1/s bis letzte Ausführung | Sollperioden der mittleren Hälfte in mm/s | Gemessene Mitte in mm/s | Vom ersten bis letzten X-Schritt in mm/s |
|---|---:|---:|---:|---:|---:|
| R2 | 163,35 | 162,50 | 43,00 | 32,92 | 29,10 |
| R4 | 163,13 | 162,23 | 47,20 | 35,25 | 30,04 |
| TX | 164,14 | 163,24 | 49,71 | 36,60 | 30,14 |

Für 60 mm/s wären 285,71 G1/s erforderlich. G1-Ausführung kostet auf R2 im Mittel 33.004 eigene Takte, davon 30.018 in prepareQueueMove. Teilaufrufe wie prepareCheckedMove (9.411) und updateLookahead (7.532) sind darin bereits enthalten. Der Puffer vergrößert die Zeitreserve für kurze Lastspitzen. Der Durchsatz der G1-Aufbereitung bleibt eine eigene Aufgabe.

Für die mittleren 1.536 X-Abstände von TX ergeben sich 4.406.065 Takte aus 3.244.273 geplanten Periodentakten, 1.097.469 bis zur Zählerprobe, 62.788 zusätzlichen Takten aus Mindestabständen, 1.536 CTC-Takten und −1 Takt Flankenversatz. Von der Zeit bis zur Probe entfallen 929.057 auf eigene Timer1-Instruktionen, 14.559 auf Eintrittsverzug und der Rest auf verschachtelte Interrupts. Der Großteil der Zusatzzeit aus Mindestabständen betrifft Segmentgrenzen.

Kontrolle mit derselben Strecke in 48 × 64 X und 8 E, TX. Bei 0,420 mm Segmentlänge reichen 142,86 G1/s für 60 mm/s. Im Versuch 219,36 G1/s bis zur letzten Bestätigung und 212,49 bis zur letzten Befehlsausführung, ohne internen Stopp. Mittlere Hälfte mit 59,97 mm/s geplant, 42,46 gemessen, ganze Bewegung 37,20. Die Verarbeitung kurzer G1 erklärt nur einen Teil der Differenz.

Keine pauschale Rückzahlung. Die Diagnose g1_rx_floor wertet acht konkrete R2/R4-Bilder sowie die eingefrorene R2-Spur 8e10fd3c2703ffca701d682bdeb920adf0851f13ecbd8f57459f5b616ee0db5d aus. Bereits ein hypothetischer Abzug von 51 Takten wechselt bei 32 von 2.976 internen Wiederaufrufen den Zweig an der 3.000er-Grenze. Das beeinflusst Guard und Z-Korrekturdienst. Eine belastbare Änderung muss auch die früheste E-Prüfung, Wiederanläufe, Phasensprünge und Überläufe einbeziehen.


## Längerer Vorlauf

Die beiden PWM-Teiler 39 und 391 werden zusammen bei 62.459.968 Takten fällig. Gesonderte Aufnahme mit drei längeren X-Vorläufen, G1 ab 3.400 ms, Kommentaren ab 3.520 ms und einer im Vordergrund wirklich erzeugten Busy-Zeile zwischen den ersten zwei ACKs. Die Busy-Zeile gibt keinen Hostkredit frei. Die ersten Abschnitte des Kommentarfensters enthalten noch Vorlauf. Die Zuordnung zum ersten echten X/E-Schritt muss je Bild gemessen werden.

**R2 mit Advance fällt vor dem gemeinsamen Termin aus.** Bei 60.081.950 Takten bzw. 3.755,122 ms geht das 4.703. Kommentarbyte verloren, 4.447 waren freigegeben. Hardwareabstand +420. Im letzten Stau kamen 383 Bytes und 127 wurden gelesen. Bis dahin 37 Heiz- und Watchdogdienste. Die erste X/E-Aktivierung lag bei 3.692,746 ms. Der Abbruch beweist einen vollen Softwarering, keine Ursache durch die spätere gemeinsame Fälligkeit. Quellprüfung und TX-Vergleich bleiben offen.
