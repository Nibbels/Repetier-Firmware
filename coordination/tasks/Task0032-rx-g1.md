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
- Advance 20 ms gegenüber 0, 75 fest B64, zusammen 3.072 Timer1-Aufrufe mit X-Schritt und alle Timer0-E-Dienste, verschachtelte Zeit einmal gezählt. Zusätzliche CPU-Zeit R2 300.551, R3 299.834, R4 301.723, TX 300.995 Takte. Bei TX entfallen 296.346 davon auf Timer1, rund 96,47 je X-Schritt, und 4.649 auf den E-Dienst. Das entspricht etwa 18,8 ms CPU-Arbeit je Versuch. Das Abschalten würde die Extrusion ändern. Der breite Ring vor R2 lief auch ohne Advance über.

## 96 echte V2-G1 auf gleicher Geraden

Mit g1_rx_credit und g1_rx_credit_check. RF2000, festes ADC-Profil, B64, G1-Versatz 0, 60 mm/s mit Advance, 96 × 32 X und 4 E, pro Segment rund 0,210 mm. 1.728 Wirebytes, höchstens sieben offene 18-Byte-Befehle, kein Kommentarverkehr. Alle drei Läufe bestätigen jedes G1, ohne internen Queueleerlauf oder Nullratenübergang. Höchster Rückstand 126. Der Prüfer gleicht die Drahtdaten unabhängig ab und weist 18 Veränderungen je Spur zurück.

| Bild | G1/s bis letzte Bestätigung | G1/s bis letzte Ausführung | Sollperioden der mittleren Hälfte in mm/s | Gemessene Mitte in mm/s | Vom ersten bis letzten X-Schritt in mm/s |
|---|---:|---:|---:|---:|---:|
| R2 | 163,35 | 162,50 | 43,00 | 32,92 | 29,10 |
| R4 | 163,13 | 162,23 | 47,20 | 35,25 | 30,04 |
| TX | 164,14 | 163,24 | 49,71 | 36,60 | 30,14 |

Auf allen vier lokalen TX-Bildern bestätigt der Hosttest dieselben 96 Befehle. Je 126 Byte Spitzenrückstand, kein interner Stopp. Der Vergleich benutzt identische Wirebytes und dasselbe Sollprofil. Die Bewegungszeit enthält Anfahren und Abbremsen.

| Board | G1/s bis letztes ACK | Maximale Queue | Gemessene Mitte in mm/s | Ganze Bewegung in mm/s |
|---|---:|---:|---:|---:|
| RF1000 | 166,68 | 19 | 35,69 | 30,11 |
| RF2000 | 164,14 | 20 | 36,60 | 30,14 |
| RF2000v2 | 166,38 | 20 | 39,49 | 30,86 |
| RF2000-X44 | 164,86 | 20 | 36,67 | 30,51 |

Für 60 mm/s wären 285,71 G1/s erforderlich. G1-Ausführung kostet auf R2 im Mittel 33.004 eigene Takte, davon 30.018 in prepareQueueMove. Teilaufrufe wie prepareCheckedMove (9.411) und updateLookahead (7.532) sind darin bereits enthalten. Der Puffer vergrößert die Zeitreserve für kurze Lastspitzen. Der Durchsatz der G1-Aufbereitung bleibt eine eigene Aufgabe.

Für die mittleren 1.536 X-Abstände von TX ergeben sich 4.406.065 Takte aus 3.244.273 geplanten Periodentakten, 1.097.469 bis zur Zählerprobe, 62.788 zusätzlichen Takten aus Mindestabständen, 1.536 CTC-Takten und −1 Takt Flankenversatz. Von der Zeit bis zur Probe entfallen 929.057 auf eigene Timer1-Instruktionen, 14.559 auf Eintrittsverzug und der Rest auf verschachtelte Interrupts. Der Großteil der Zusatzzeit aus Mindestabständen betrifft Segmentgrenzen.

Kontrolle mit derselben Strecke in 48 × 64 X und 8 E, TX. Bei 0,420 mm Segmentlänge reichen 142,86 G1/s für 60 mm/s. Im Versuch 219,36 G1/s bis zur letzten Bestätigung und 212,49 bis zur letzten Befehlsausführung, ohne internen Stopp. Mittlere Hälfte mit 59,97 mm/s geplant, 42,46 gemessen, ganze Bewegung 37,20. Die Verarbeitung kurzer G1 erklärt nur einen Teil der Differenz.

Keine pauschale Rückzahlung. Die Diagnose g1_rx_floor wertet acht konkrete R2/R4-Bilder sowie die eingefrorene R2-Spur 8e10fd3c2703ffca701d682bdeb920adf0851f13ecbd8f57459f5b616ee0db5d aus. Bereits ein hypothetischer Abzug von 51 Takten wechselt bei 32 von 2.976 internen Wiederaufrufen den Zweig an der 3.000er-Grenze. Das beeinflusst Guard und Z-Korrekturdienst. Eine belastbare Änderung muss auch die früheste E-Prüfung, Wiederanläufe, Phasensprünge und Überläufe einbeziehen.


## Längerer Vorlauf

Die beiden PWM-Teiler 39 und 391 werden zusammen bei 62.459.968 Takten fällig. Gesonderte Aufnahme mit drei längeren X-Vorläufen, G1 ab 3.400 ms, Kommentaren ab 3.520 ms und einer im Vordergrund wirklich erzeugten Busy-Zeile zwischen den ersten zwei ACKs. Die Busy-Zeile gibt keinen Hostkredit frei. Die ersten Abschnitte des Kommentarfensters enthalten noch Vorlauf. Die Zuordnung zum ersten echten X/E-Schritt muss je Bild gemessen werden.

**R2 mit Advance fällt vor dem gemeinsamen Termin aus.** Bei 60.081.950 Takten bzw. 3.755,122 ms geht das 4.703. Kommentarbyte verloren, 4.447 waren freigegeben. Hardwareabstand +420. Im letzten Stau kamen 383 Bytes und 127 wurden gelesen. Bis dahin 37 Heiz- und Watchdogdienste. Die erste X/E-Aktivierung lag bei 3.692,746 ms. Der Abbruch beweist einen vollen Softwarering, keine Ursache durch die spätere gemeinsame Fälligkeit. R2 ohne Advance läuft durch. Spitzenrückstand 238, UART-Abstand +563. 43 Heiz- und Watchdogdienste. In den je fünf Millisekunden vor und ab dem gemeinsamen Termin 37/34 X-, 4/4 E-Flanken und 100/100 RX-Bytes. Der erste G1 beginnt in der langen Variante mit Eintritt und Austritt null. In der kurzen Variante hat er einen geplanten Austritt von 11.428 Schritten/s. Dieser Unterschied gehört zum Vergleich. [Prüfer für beide Fälle](https://github.com/Nibbels/Repetier-Firmware/tree/da6bc97eb87b850a6d3f14b89daa58e4ea30e6bb/tools/task0032) g1_rx_full_period und rx_long_compare.

**TX mit Advance fällt ebenfalls vor dem gemeinsamen Termin aus.** Byte 4.753 bei 60.122.416 Takten (3.757,651 ms). Die ersten 4.497 wurden freigegeben, kein Hardwareverlust, Reserve +425. Vom leeren Ring bis zum Verlust vergehen 407.827 Takte, 510 UDR-Lesungen, 254 Freigaben, 158 X- und 28 E-Flanken. Die letzten 116.790 Takte gibt der Parser kein Byte frei. Das erste X/E-Segment startet bei 59.084.666 mit Ein- und Austritt null. 37 Heiz- und Watchdogdienste bis zum Abbruch. Der gemeinsame Termin erklärt auch diesen Verlust nicht. TX ist trotz der neun kurzen Erfolge kein Integrationskandidat.

TX ohne Advance erreicht den gemeinsamen Termin bei 62.459.968. Dienst ab +109 Takten, 36/35 X, 5/4 E und je 100 RX in den angrenzenden 5 ms. 43 Heiz- und Watchdogdienste, 16.953 PWM-Dienste, 34 DMS-Ergebnisse und 504 LCD-Bytes im gesamten Lauf. Spitze 189, Abstand +392, höchstens 127 Freigaben je Besuch. Im gleichen Zeitfenster wie beim Ausfall werden von 510 angekommenen Bytes 414 freigegeben. Auf das Ausfallfenster der unvollständigen Spur selbst werden keine Kosten des anderen Laufs übertragen. Beide Auswertungen benutzen den nach Vorlauf und Aktivierung getrennten Prüfer aus da6bc97e. SHA-256 der lokalen TX-Spuren mit Advance f6ba5500d0054b9f8cf7f0ad3e34fe39f881b743bbe5123c9b09aa655bb1d40e und ohne 24901273ecb98785e657a85c842ca0d593e97563fc224809575677e40bbb7317.

## M112 bei 75, B64, Versatz null

[Eintrittsprüfer und Regression](https://github.com/Nibbels/Repetier-Firmware/commit/f13166f831af0248e4d18754f9eacca2404a6a28). Nach sechs G1 und 7.640 Kommentarbytes beginnt M112 in TX bei 8.064.000. Das letzte Byte ist bei 8.071.656 vollständig. Der maskierte serielle CALL bei 0x1e77a trifft 0x224c6 bei 8.135.819. Bisher hatte der Beobachter die Flash-Adresse wie eine 16-Bit-RAM-Adresse behandelt und den Eintritt oberhalb 64 KiB verpasst. Gegenproben mit 0x7f1a, 0x224c6 und dem falschen Alias 0x24c6. Alle 7.758 Bytes verbraucht, 138 Spitze, +249 UART. Ab erstem Bit 71.819 Takte oder 4,489 ms gegenüber 98.846 in R2. Heizausgang beim Eintritt noch high. Messende ist der Funktionsaufruf. Weder die Zeit bis zur elektrischen Abschaltung noch eine Obergrenze ist damit bestimmt.

## Prüfer und Stack

R2 #285 prüfte den Merge f11231a8935731b5462f7e50fb5aaff72b090959. [Native #1339](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49560620085) und [Supplemental #1859](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49560620115) bestanden die aktivierten Jobs. [Canonical #2903](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49560620087) brach beim Vergleich der Timerlesungen ab. Artefakt 16893671972, SHA-256 f64879baa36da15457049fc50b6def9ff306007556b8e66919da2f54a070764a. Alle 16 HEX-, Bootloader-HEX-, EEP- und BIN-Dateien stimmen mit dem lokalen R2 überein. Das ist keine ELF-Identität.

Lokale Reproduktion auf RF1000, Phase 63. TCNT3 bei 1.180.096/97 mit 3.585/3.586 sowie TCNT5 bei 1.613.248/49 mit 6.301/6.302 sind getrennte Lesevorgänge. Der zweite prüft die vorhandene Freigabe. OCR5A wird bei 1.613.293 auf 18.802 geschrieben, WDR bei 1.613.392. Alle vier CPU- und RAM-Endzustände sind bytegleich. [Prüferkorrektur 75d0a075](https://github.com/Nibbels/Repetier-Firmware/commit/75d0a0758acbb544d563927646133e432c05d3fb) akzeptiert dieses geordnete Paar bei einzeln nachgerechneten Werten und unveränderter realer Frist. Die 32 lokalen R2-Fälle und der Peripherietest samt Gegenproben bestehen damit. Auf TX bestehen dieselben 32 Fälle bereits mit dem bisherigen Prüfer. Die Korrektur liegt getrennt vom laufenden PR. R2 bleibt wegen der wirklichen Empfangsverluste überholt.

Lokale TX-Stackdiagnose mit startup-stack, contextual-stack-diagnostic ohne Phasen- oder Lebensdauerannahmen und IRQ-Inventar. Vor Stack 2.601/2.469/2.449/2.601 Byte frei in obiger Boardreihenfolge. Abzüglich des diagnostischen Vordergrundpfads plus Timer1 und stärkstem einzelnen verschachtelten Dienst bleiben bedingt 790/643/623/777 Byte. Die Bilder sind außerhalb der zuvor geprüften Eigentümer-Fingerabdrücke. Kein allgemeiner Stacknachweis. Die sieben kurzen Standard- und ADC-Rampenläufe auf RF2000 beobachten höchstens 429 Byte Stack bei vollständig geschriebenen SP-Paaren. Der getrennte rohe SP-Tiefstand entspricht 498 Byte.
