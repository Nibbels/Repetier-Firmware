# Task0032 · RX unter Last und G1-Durchsatz

**15.12.2026.** [Planerversuch und offene RX-Reserve](#heizfreigabe-im-knappsten-empfangsfenster). [Rechnung](#gleiche-grenzwerte-am-übergang). [#290 bleibt Entwurf](#empfang-und-abschaltung-auf-290). [#289 auf Main 68265bd8 geprüft und archiviert](#integration-von-289). Hostkredit 127, pro Parserbesuch höchstens 127 gelesene Bytes, nutzbarer RX-Ring 255. Unveränderte Funktionen und Frequenzen. Die unten untersuchten Varianten sind Vorstufen. [Rampenrechnung, Quellen und heißer Gegenfall](Task0032-rx-rampe.md). [Kosten im Schritt](#aufwand-innerhalb-eines-schritts-und-an-der-segmentgrenze), [Advance-Vergleich](#vergleich-mit-und-ohne-advance) und [sieben Segmentlängen](#gleiche-strecke-mit-sieben-segmentlängen).

## Zuordnung der Messungen

| Kürzel | Entwicklungsstand auf GitHub | Lokales AVR-Bild | Repetier-Teilbaum |
|---|---|---|---|
| R2 | [f78fedb5](https://github.com/Nibbels/Repetier-Firmware/commit/f78fedb53f0ec461e9f8a5672d4ea99bf9d16876) | 9e0b570b | a603b1e7 |
| R3 | [8f7c88e1](https://github.com/Nibbels/Repetier-Firmware/commit/8f7c88e120a2bb81b9a80711b5eea434f0c36da4) | 93764e0f | f06f9a0d |
| R4 | [3accd642](https://github.com/Nibbels/Repetier-Firmware/commit/3accd642463b37f2457a8fd9eec64c781593f4c6) | 55be6d85 | e24d44f9 |
| TX | [7d414902](https://github.com/Nibbels/Repetier-Firmware/commit/7d4149023744b077e980af1faa02ce6e98ce33e0) | 8e271144 | 0ae30b84 |

Alle Zahlen unten stammen aus lokalen, gelinkten AVR-Bildern. Die Messwerke sind an Build, ELF und Quellen gebunden. Die PR-Prüfungen laufen separat. Lokale Archiv-SHA-256 für R4 1f34d1807b2cdc3ee56ac4959d3d716d760384e04f089265b7a41447cfa6c9fa und TX 218e5d10d02d2ff7069dbc5c5637a94902494c4995a930bee5ef526c8bb147d5. Der TX-Versuch hat auf dem RF2000 noch 370 Byte bis zum Bootloader und davon 114 Byte frei verfügbar, auf v2 bleiben 2.449 Byte SRAM vor Stack und Laufzeitbedarf. Bei vier lokalen Builds je Kandidat sind Recovery, Transportprüfung und IRQ-Inventar durchgelaufen. Diese Zahlen sind keine globale Frist- oder Stackfreigabe.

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

## Ergänzung zu M112 und den Lastvergleichen

[Prüfer b177f7f3](https://github.com/Nibbels/Repetier-Firmware/commit/b177f7f3c2a7bc5af1079a819c5b364cf037056a). Beim Wiederholen mit `g1_rx_m112.py txtrial-fixed-64 build-txtrial.zip build-txtrial 7640 0 --feed 75 --pb4` folgen auf den bestätigten Eintritt zwölf gelinkte Instruktionen. Das CBI bei 0x2a740 löscht PB4 bei 8.135.840. DDRB bleibt 0x10. Das sind 21 Takte nach Eintritt, 71.840 Takte ab erstem Bit (4,490 ms) und 64.184 nach Frameende. Die 14 Gegenproben von g1_rx_m112_pb4 prüfen u.a. Takt, Stack, Watchdog, Ausgang und Betriebsart. Rohspur SHA-256 f527dfd96ad30e3f8b4884085d4430aed6a9c667073fc050457ccb8be9dc5073. Am Endpunkt sind TIMSK3 und die Leistungsanforderung noch nicht gelöscht. Gemessen ist die fallende Flanke am modellierten Port, kein Heizstrom, Resetabschluss oder allgemeiner Maximalwert.

Auf dem heißen TX-Bild bei 60 mm/s mit Advance und 320 Takten Versatz zählt g1_rx_mix im 500-ms-Kommentarfenster exklusiv 4.026.362 Takte für Timer1, 820.000 für den RX-Interrupt, 848.949 für 314 DMS-Dienste, 760.492 für Empfang im Vordergrund, 366.336 für 2.862 Transportprüfungen, 87.742 für fünf Temperaturregelungen und 9.000 für 36 Anzeigenaufrufe. Das entspricht für diese Anzeigenaufrufe 0,113 Prozent der CPU-Zeit. Die Kosten des DMS enthalten die gemeinsam genutzte Messkette. Die 18,81 ms CPU-Mehrarbeit für Advance stammen dagegen aus dem vollständigen kurzen 75er-Vergleich, nicht aus diesem Zeitfenster. Eine Abschaltung lässt sich daraus nicht begründen.

## Vier getrennte Alternativen auf TX

Die folgenden Git-Stände auf dem Versuchsbranch **ersetzen** jeweils die vorherige Variante. Jeder Repetier-Teilbaum enthält genau eine Änderung gegenüber TX. Für die Versuche zählt der genannte Quellbaum, nicht die Summe der Commit-Diffs. Alle lokalen AVR-Bauten einschließlich Recovery, Transport und aktualisierter bedingter IRQ-Auswertung bestanden. Statisches SRAM unverändert. Timer1-Stack einschließlich Rücksprungadresse je 103 Byte. Änderungen der bedingten Obergrenzen gelten für maximal einen Schritt pro Gruppe ohne verschachtelte Zeit. Die gesamte Sperrenabschätzung bleibt auf dem RF2000 bei 2.166 Takten. Eine UART-Frist folgt daraus nicht.

| Einzelversuch und Build | Repetier | Flash je Board gegenüber TX | Bedingte Timer1-Obergrenze RF2000 |
|---|---|---:|---:|
| [Kommentarstart](https://github.com/Nibbels/Repetier-Firmware/commit/f16e12bba13f1d2bf5082a54c21ebbf9fc32b1a0) b7b98671 | e1ac0dca | +22 B | 13.270 |
| [Lesen nach Scan-Tick](https://github.com/Nibbels/Repetier-Firmware/commit/80192e8ff0c8c366b3b95196d5eeb3ab9bfc2b63) 81bd40f3 | 87d54303 | +30 B | 13.270 |
| [Primäre X/Y-Phase](https://github.com/Nibbels/Repetier-Firmware/commit/417a74b9bb7d458bdbc0fa354bf2c8b1930ca1e1) 8d84f6c9 | 0dbc638e | +20 B | 13.288 |
| [Unveränderte Periode](https://github.com/Nibbels/Repetier-Firmware/commit/12246987c1aae9f7e94ac05a33519e1e6bfad284) 6844689c | 6783383d | +18 B | 13.266 |

Kommentarstart und Scan bestehen 14 Hosttestaufrufe zusammen. Auf leerem Frame durchläuft das Semikolon weiter die beiden Synchronisationsprüfungen. Rücksetzen der Binärfelder und Kommentarende sind gesondert geprüft. Der Scanversuch teilt genau einen Besuch mit der Temperaturregelung und lässt ihn bei nachträglich fälligem Heiztermin aus. 80 Kombinationen von Zustand und Flags, zusätzlicher Test zur Veröffentlichung nach negativer Tickabfrage. Ein Byte mehr lokaler Stack im Prolog der periodischen Steuerung. Auswirkungen auf DMS und folgende Dienste bleiben zu prüfen.

Für beide Timer1-Versuche bestanden die Quellbindungen, Schrittphasen, lange Wartezeit, Timer-Commit, Mehrschritt-, Grid- und Nachschubtests. Die gemeinsame Vorbedingung für die X/Y-Variante ist ein positives p mit identischer primärer Schrittzahl. Ausgehend von p/2 bleibt die Phase bei subtrahiertem und wieder addiertem p invariant. Der Hosttest prüft die tatsächlichen Ausdrücke für beide Besitzer und alle vier Hauptachsen. Bei unveränderter Periode wandert die bereits bestehende Prüfung hinter die Advance-Aktualisierung. Der Prüfer zählt alle vier Bytes des Periodenlesens im neuen Pfad. Aus dem gelinkten Programm statisch hergeleitet, vom Ende des Advance-Aufrufs bis vor den ersten Store der abgeschlossenen Rate, spart der Plateaupfad 85 Takte (245 auf 160 bzw. 266 auf 181). Bei einem Wechsel des Digit-Flow-Maßstabs kann der Weg bis zur Aktualisierung des Maßstabs um 56 bzw. 77 Takte länger werden. Siehe g1_rx_reuse_cost.

| RF2000 mit 96 G1 | Bis letzte Ausführung G1/s | Mitte nur Sollperioden mm/s | Gemessene Mitte mm/s | Gesamte Fahrt mm/s | Timer1-eigene Takte bis zur Zählerprobe in der Mitte |
|---|---:|---:|---:|---:|---:|
| TX | 163,24 | 49,71 | 36,60 | 30,14 | 929.057 |
| Primäre X/Y-Phase | 166,71 | 47,17 | 36,01 | 30,46 | 872.207 |
| Unveränderte Periode | 165,24 | 52,40 | 37,97 | 30,59 | 929.089 |

Keine internen Stopps. Primäres X spart rund 37 Takte bis zur Probe, die Sollperioden ändern sich durch die andere Nachschublage. Der Vorteil der wiederverwendeten Periode entsteht nach der Probe. Einzelne positive Durchsatzwerte ersetzen keine Prüfung des langen Verlustfalls. Bei Kommentarbyte 4.703 im langen Fall verarbeitet TX bereits 50 Bytes mehr als R2 bei identischer Schrittzahl (266 X, 60 E). 50 weitere angebotene Bytes später läuft TX trotzdem über. Der gemeinsame Vergleich g1_rx_long_trials zählt die letzte abgewiesene Anforderung als Rückstand 256.

## Langer Vergleich mit Advance

Alle fünf Spuren enthalten dieselben Eingangsdaten bis zum jeweiligen ersten Verlust. Das Fenster beginnt bei der letzten leeren Empfangsschlange vor der Abweisung. Das abgewiesene Byte zählt bei den Ankünften mit. Takte und X/E-Flanken sind an den lokalen AVR-Programmen gemessen. Keine Hardwareüberläufe.

| Variante | Erstes verlorenes Kommentarbyte | Abbruch bei Takt | UART-Reserve | Ankünfte / Freigaben | X / E im Fenster |
|---|---:|---:|---:|---:|---:|
| TX | 4.753 | 60.122.416 | +425 | 510 / 254 | 158 / 28 |
| Kommentarstart | 4.805 | 60.163.870 | +511 | 383 / 127 | 124 / 18 |
| Lesen nach Scan-Tick | 4.899 | 60.238.830 | +582 | 510 / 254 | 163 / 23 |
| Primäre X/Y-Phase | 4.291 | 59.752.350 | +681 | 614 / 358 | 177 / 34 |
| Unveränderte Periode | 4.805 | 60.164.084 | +512 | 510 / 254 | 161 / 26 |

Bei Byte 4.291 hat TX erst 40 Bytes Rückstand und 139 X / 37 E ab Eintritt in die X/E-Fahrt. Primäres X/Y aktiviert das Segment bereits bei 58.808.767 und erreicht bis zum selben Byte 248 X / 57 E. Diese Variante scheidet aus. Bei Byte 4.753 haben Kommentarstart und unveränderte Periode jeweils 204, Scan 208 Bytes Rückstand. Die Mehrzeit bis zum Überlauf ist kein Durchsatzbeweis.

Bei 48 längeren Segmenten verbessert die unveränderte Periode gegenüber TX die Rate bis zum letzten ACK von 219,36 auf 227,54 G1/s, bis zur letzten Ausführung von 212,49 auf 223,38. Bei 59,97 mm/s aus Sollperioden bleibt die gemessene Mitte bei 42,46 bzw. 42,53 mm/s, die gesamte Fahrt bei 37,20 bzw. 37,22. Beide ohne Zwischenstopp. Heiß mit Advance bei 60/320 erreicht diese Variante 79 / +207, bei 75/0 195 / +205.

[Kosten am Übergang](https://github.com/Nibbels/Repetier-Firmware/blob/81b34e82013f6b9ebffc985f6cdbb007e4ece086/tools/task0032/g1_rx_junction_cost.py). Auf dem bytegleich nachgespielten TX-Lauf mit 96 G1 (Spur ab5cab138c27537bf470af71cb05682fbdf666cb4d8bbcdd1551b44ec6fd499b) stimmen bei 72 von 95 Übergängen die geprüften Eingänge für die zweite Begrenzung der Geschwindigkeit überein. Die jeweiligen Aufrufe von limitRestProfileSpeed kosten zusammen 70.610 Takte, 919 bis 990 je Aufruf. Rund 736 Takte je G1 oder 2,4 % der Vorbereitung vor Aufwand für die Erkennung. Kein Eingriff in die Bahnplanung.

## Prüfläufe und Kombination

[PR #286](https://github.com/Nibbels/Repetier-Firmware/pull/286) auf fabcb9d0, Kopf 7d4149023744b077e980af1faa02ce6e98ce33e0, Testmerge 015821870a462030482646db7e62e4098d2e1494. Native #1340 (49567152217) und Supplemental #1860 (49567152204) grün. [Canonical #2904](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49567152212) rot im gelinkten Replay. Beim RF1000 mit Heizleistung hat der externe Speicher am Terminal bereits quittiert, der Test fordert noch laufende Programmierung. Bei RF2000-X44 mit 63 Byte Kredit und dem ab 100 ms freigegebenen Rest fehlt der Nachweis einer UDR-Lesung innerhalb eines TX-Frames. Beide Zeitlagen und die positiven Anforderungen erhalten. Die späteren gemeinsamen Replays sind offen.

Artefakt 16898497557, 40.355.071 Bytes, SHA-256 826cc95e9bc3fee1180bd1103baf2466ce2dc177452193207916f60dd68231ed geprüft. Je vier Programmbilder pro Board stimmen mit TX überein, ELF-Dateien nicht bytegleich. Referenz für den offenen RX-Verlust und beide Zeitlagen. Nach ausdrücklicher Freigabe gesichert unter `Repetier-Firmware-Archive/new-evidence/Task0032/pr286-2904-01582187-artifact-16898497557.zip`. [Bridge 49578470588](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49578470588), Job 152662978062. Upload und Rücklesen jeweils 40.355.071 Bytes mit obiger SHA-256, PASS.

[PR #287](https://github.com/Nibbels/Repetier-Firmware/pull/287) kombiniert Kommentarstart, Scan und unveränderte Periode auf TX. Kopf eaee80e26e05d829935efb1453d5070f76be74d7, Testmerge 08853de2dca71741933357c9af0516c06db6d9be auf cf8314e0. Lokal f79b3a1a, Repetier 4369f68de52f0e45069baa2a13e1083f57e62968. Neun lokale Hostaufrufe und vier AVR-Builds mit IRQ- und Transportprüfung bestanden. Flash 246.762 / 253.652 / 253.612 / 248.570 Bytes bei gleichem statischem SRAM. Auf RF2000 bleiben 300 Bytes bis zum Bootloader, davon 44 Bytes frei verfügbar. Kein Integrationsstand.

## Erster vollständiger langer Lauf mit Advance

[CPU-Zuordnung beim TX-Verlust](https://github.com/Nibbels/Repetier-Firmware/blob/81b34e82013f6b9ebffc985f6cdbb007e4ece086/tools/task0032/g1_rx_loss_clock.py). Spur nach erneuter Ausführung mit Beobachter bytegleich. Von der ersten UDR-Fertigstellung bei leerem Ring bis zur UDR-Fertigstellung des abgewiesenen Bytes vergehen 407.826 Takte, ohne den letzten Takt des oben geschlossenen Fensters. Davon gehören 292.880 exklusiv Timer1 (71,8 %), 41.738 UART-RX, 10.490 dem E-Dienst, 31.420 PWM und 2.005 dem Überlauf. 29.293 bleiben dem Vordergrund (7,2 %). Darin 15.610 Lesen, 5.319 Notfallvorschau, 3.276 DMS und 5.088 sonstige Arbeit. Bei demselben mittleren Aufwand je Freigabe bräuchten 510 Bytes bereits rund 31.340 Lesetakte zuzüglich der anderen Dienste. Das ist eine Abschätzung für dieses Zeitfenster. Sie begründet die Suche im Schritttimer.

**Kombination aus #287, lokales RF2000-Bild f79b3a1a.** g1_rx_full_period, B64, 75 mm/s angefordert, Advance aktiv, Startversatz 0. Programm SHA-256 des ELF 8b2c429282b8b36452227defb301ddc8e65e8df6c865c2c3d00858ed08bb8693, Archiv bfff8c566c32400dfcf06a1b208b119b4d339819c728035c8ada2fd8e0f9bdf1, Spur 4831bb53445ca854b7855c9090c66f11a4a0d3e31d79db79c1f8883b5e427eab. Bei Byte 4.753 noch 200 Bytes Rückstand, 284 X und 62 E. Im Spitzenfenster ab 59.829.769 bis einschließlich 60.232.969 kommen 505 Bytes an, 255 werden freigegeben, 162 X und 23 E. Höchststand 250 von 255, höchstens 127 Freigaben pro Besuch, UART +462. Alle 10.112 Bytes verarbeitet. 3.072 X, netto 384 E (398 vor, 14 zurück), Rest und Vorhalt am Ende null. [Eine Nullgrenze nach dem ersten G1 bei gefüllter Queue](#übergänge-und-kosten-auf-289). Der gemeinsame Termin beginnt bei 62.459.968, je 100 RX in 5 ms davor und danach, 36/34 X, 4/4 E. 34 DMS-Ergebnisse, 16.953 PWM-Dienste, 504 LCD-Bytes. Fünf zusätzliche Gegenproben und sieben Basisgegenproben abgewiesen. Die fünf freien Plätze an der Spitze erfordern andere Startphasen.

Neun kurze Fälle bestanden. Die folgenden Paare geben die Ringbelegung und UART-Reserve an. Bei 75 mit Advance, B64, fest, Versätze 0 / 640 / 4.096 / 16.000 ergeben sich 134 / +260, 139 / +237, 136 / +253 und 135 / +101. B160 bei 0 ergibt 128 / +376. B64 ohne Advance 102 / +119. Die 60er-ADC-Rampe erreicht 100 / +234. Beide heißen Fälle mit Advance erreichen 77 / +188 bei 60/320 und 146 / +98 bei 75/0. Mit 96 echten G1 und 127 Byte Kredit bestätigt der kombinierte Stand 165,18 G1/s und führt 164,31 G1/s bis zum letzten Befehl aus, benötigt wären 285,71. Sollperioden in der Mitte 52,29, reale Mitte 37,90 und ganze Fahrt 30,66 mm/s. Die beiden Lastarten bleiben getrennt.

## Reproduktion der beiden Zeitlagen aus der CI

[Prüferstand 4fc353f4](https://github.com/Nibbels/Repetier-Firmware/commit/4fc353f43e970b984bebb4dffaeaaacfdfc88f9f), in #287 als 6f224a486552afe281d5dba4c9c1f530b7266168, unveränderte Firmware. Die ursprünglichen Stimuli bleiben erhalten. Lokale Reproduktion auf TX und Kombination, jeweils ohne gleichzeitige TWI-Kontrolllesung.

- RF1000 mit Heizleistung und sticky-FE, `mesh_live_diagnostic.py --powered-fault sticky-FE`. Beim früheren Stimulus 106 ms muss nach mindestens einem NACK noch programmiert werden. Beide zeigen 13 NACKs. Beim bisherigen 107-ms-Stimulus ist der Speicher an der Terminalmeldung bereits fertig. TX hat 15 NACKs und einen ACK, die Kombination 16 NACKs ohne ACK. Beide mit exakt einem geschriebenen Header, tWR 80.000 Takte und bytegenauem Speicherabbild vor Rücklesen. Keine RAM-Veröffentlichung. Das abgeschlossene Programm ersetzt den geforderten laufenden Schreibvorgang in der 106-ms-Probe nicht.
- X44, `--credit 63-tail`. Bei beiden Bildern fehlen am bisherigen 85-ms-Start UDR-Lesungen in aktiven TX-Frames, obwohl der echte Speichervorgang bei laufendem Empfang geprüft ist. Der zusätzliche feste Start 85,5 ms hat 18 bzw. 20 Lesungen in aktiven Sendefenstern. Er bleibt zwingend positiv. In allen vier Läufen bleiben 1 ms Befehlsabstand, 100 ms Freigabe der restlichen Daten, 200 Bytes, 63 Byte Kredit, echte ACKs, 60 Bytes Ringspitze und DOR 0 erhalten.

## Bremsweg und Speicherkosten

[Getrennter Versuch 454fccc6](https://github.com/Nibbels/Repetier-Firmware/commit/454fccc643d898262b406321a2d575e50c9de950) auf 6f224a48. Lokales AVR-Bild 78ed867e, Repetier d4ff82ae41d7d90628a58efbbec5c3f56dc69912. Das Programm wurde vor Ergänzung der beiden Quellbindungen und des erweiterten Rampentests gebaut. Die Tests liefen auf dem ergänzten Stand mit identischem Repetier-Teilbaum. Der Versuch ist vom laufenden #287 getrennt. Dort wurden #2905 und #1341 nach dem Prüferupdate abgebrochen, #1861 bestanden. Der neue Prüferstand läuft unter [#2906](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49580362255), [#1342](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49580362126) und [#1862](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49580362426).

Bei positivem Horizont H und noch mehr als H Schritten vor dem nächsten Schritt bleiben danach mindestens H. Die Bremsgrenze des nächsten Schrittes ist dann UINT32_MAX. Falls die aktuelle Energie das Ziel nicht übersteigt, ist das Minimum aus Ziel und aktueller Energie plus Zuwachs exakt die bisherige Rechnung. Die Bremsrampe kann an einer unbeschränkten Grenze nicht beginnen. Die beiden Sonderwerte 0 und UINT32_MAX gelangen über den neuen Vergleich nie in diesen Pfad. Der bestehende Pfad für Zielenergie bis zur Austrittsenergie bleibt erhalten.

Beim 512er-Segment aus dem Stand bis zum Stillstand sinkt der Mittelwert der 256 steigenden Aufrufe von armQueuedEnergy auf dem gelinkten RF2000 von 809,9 auf 659,4 Takte. Abwärts bleiben es 577,2. Bei 0 auf 11.428 bleiben es 594,3 aufwärts. Die 226 Plateauaufrufe vor der letzten Bremsung von 11.428 auf 0 fallen von 565,1 auf 397,1. Die bedingte statische Obergrenze des ganzen Timer1-Körpers erhöht sich gleichzeitig auf jedem Board um 28 Takte. 19 unabhängige 64-Bit-Vergleichspfade mit 18.852 Schritten, 50 Übergängen und sechs Wiederanläufen bestanden. Bei Rest gleich Horizont falsch abgekürzt oder Nullmarke übersprungen führt jeweils zu einer abgewiesenen Gegenprobe. Zehn lokale Hostprüfungen einschließlich der Quellbindungen, Transport und Mesh sowie vier AVR-, Recovery-, Transport- und IRQ-Prüfungen bestanden.

Flash ist die belegte Größe einschließlich Padding. Extra bezeichnet den Abstand nach Abzug der vorgeschriebenen 256 Bytes vor 0x3e000. Auch die separate Auffüllung vor 0x20000 ist mindestens 256 Bytes lang. Bei beiden Varianten je fünf Byte Stack vor main ohne Interruptfreigabe. Die Spalte SRAM-Rest bezieht sich auf den bedingten Pfad aus contextual-stack-diagnostic ohne zusätzliche Lebensdauerannahmen plus Timer1 und stärkstem einzelnen weiteren Interrupt. Keine Freigabe des globalen Stackbedarfs.

| Board | #287 Flash / Extra | Horizont Flash / Extra | SRAM vor Stack | Vordergrund + IRQ | SRAM-Rest | Timer1 bedingt #287 / Horizont |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 246.762 / 6.934 | 246.804 / 6.892 | 2.601 | 1.672 + 103 + 40 | 786 | 12.944 / 12.972 |
| RF2000 | 253.652 / 44 | 253.696 / 0 | 2.469 | 1.686 + 103 + 41 | 639 | 13.266 / 13.294 |
| RF2000v2 | 253.612 / 84 | 253.658 / 38 | 2.449 | 1.686 + 103 + 41 | 619 | 13.266 / 13.294 |
| RF2000-X44 | 248.570 / 5.126 | 248.614 / 5.082 | 2.601 | 1.684 + 103 + 41 | 773 | 12.896 / 12.924 |

[M112-Prüfer 1d734167](https://github.com/Nibbels/Repetier-Firmware/commit/1d7341671eeddd925d8f47b42a0a4f7645c0ca6a). Geprüft auf TX, Kombination und Horizont mit je 14 negativen Kontrollen, Decoder der CALL-Ziele und direktem Vergleich der Instruktionsbytes im ELF. Nach 7.640 Kommentarbytes bei 75, B64, Versatz null liegen zwischen erstem Bit und PB4 Low 71.840 / 70.332 / 82.575 Takte. Jeweils 21 davon nach Eintritt. Spitzen 138 / 113 / 115 und UART +249 / +460 / +167. Die kürzere Rampenrechnung garantiert keinen früheren Eintritt. Beim RF1000 besteht der Horizontversuch beide Speicherzeitlagen, bei 106 ms noch 14 NACKs während des Schreibens, bei 107 ms 15 NACKs und abschließender ACK nach vollständiger Programmierung. X44 zeigt 18 bzw. 15 UDR-Lesungen in TX-Frames.

Der 96er-Fall ergibt mit Horizont 166,04 bzw. 165,07 G1/s bis zum letzten ACK bzw. zur letzten Ausführung. 37,90 mm/s in der Mitte, 30,63 insgesamt. Im langen TX-Staufenster 59.714.569 bis ausschließlich 60.122.395 verarbeitet die Kombination 331 von 510 neuen Bytes, startet mit 21 und endet mit 200 Bytes Rückstand. Die Kosten umfassen 291.638 Timer1-Takte und insgesamt 377.340 IRQ-Takte. Die hohe Spitzenbelegung wird damit nachvollziehbar.

## Weitere lange Phasen

Gleicher gelinkter RF2000-Versuch wie oben mit B64, Advance, 75 mm/s angefordert und 20.000 Kommentarbytes je Sekunde. Alle vier Starts auf f79b3a1a verarbeiten 10.112 Bytes bei höchstens 127 pro Besuch, 3.072 X und netto 384 E. Die letzten zwei freien Plätze sind kein Nachweis für andere Startzeiten.

| Versatz in Takten | Spitze von 255 | UART-Reserve in Takten |
|---:|---:|---:|
| 0 | 250 | 462 |
| 640 | 228 | 424 |
| 4.096 | 221 | 246 |
| 16.000 | 253 | 462 |

Der einzelne Horizontversuch 78ed867e erreicht bei Versatz 0 eine Spitze von 173 und UART +416. Alle neun kurzen Kontrollen bestehen. Spitze und Reserve für B64 bei den vier Startzeiten in Tabellenreihenfolge 121/+167, 123/+243, 131/+124 und 132/+245. Bei B160 125/+261, ohne Advance 107/+118, Rampe bei 60 mit Versatz 320 104/+251, heiß bei 60 und 75 jeweils 78/+194 und 160/+184.

## Zuordnung der G1-Kosten

[Unabhängige Auswertung](https://github.com/Nibbels/Repetier-Firmware/tree/501117e5338e12e79236d6e09ccd80c440513284/tools/task0032) am gelinkten RF2000 f79b3a1a mit Hostkredit 127 und 60 mm/s angefordert. Mittleres Fenster mit 1.536 X-Schritten. Timer1, übrige Interrupts und Vordergrund sind disjunkt. Die drei letzten Spalten sind Teilmengen des Vordergrundes. Alle Kosten in AVR-Takten.

| G1 | Gesamt | Timer1 | andere IRQ | Vordergrund | G1-Ausführung | DMS | LCD |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 48 | 3.796.203 | 1.958.478 | 384.261 | 1.453.464 | 0 | 459.152 | 30.415 |
| 96 | 4.254.943 | 2.240.738 | 487.352 | 1.526.853 | 1.146.021 | 41.282 | 13.865 |

Bei 48 ist vor dem Fenster alles veröffentlicht. Aus den Perioden folgen 59,97 mm/s, beobachtet werden 42,49 in der Mitte und 37,22 über den ganzen Weg. 1.068.702 Takte vergehen bis zur jeweiligen Zählerprobe. Sie lassen sich wegen des 3.000-Takte-Zweigs nicht pauschal abziehen. Bei 96 kommen 34 Veröffentlichungen im Fenster hinzu. Die Perioden entsprechen 52,29 mm/s, beobachtet 37,90 und 30,66. Die 2.728.090 IRQ-Takte übersteigen bereits die rund 2.688.017 Takte für 60 mm/s. Die G1-Ausführung belegt 26,93 %, DMS und LCD zusammen 1,30 %. Eine Abschaltung beider Dienste würde diese Lücke allein nicht schließen. Diese Anteile gelten für die gemessene Dienstfolge. Bei 48 nutzt DMS mehr freie Zeit. Die notwendige Rate für 0,21 mm beträgt rund 286 G1/s. Bis zum letzten ACK bzw. zur letzten Ausführung erreicht der 96er-Fall 165,18 bzw. 164,31 G1/s.

## Reserve ohne Funktionsverlust

[Entwurf #288](https://github.com/Nibbels/Repetier-Firmware/pull/288) 794091f12a0e9ea61f1bbd496d2ed204b0006ef5 enthält #287, den Horizontversuch, [gemeinsame Scantexte](https://github.com/Nibbels/Repetier-Firmware/commit/14b8fd12c8608ab19d49863b0804fbe4f0f93d98) und [Motorabschaltung ohne erzwungenes Inlining](https://github.com/Nibbels/Repetier-Firmware/commit/794091f12a0e9ea61f1bbd496d2ed204b0006ef5). Lokales Bild 3b00ddfde62dabbedc378aaec908ef78d64f8835, Repetier ead27a8f9e987f7db23bef6cb49dcd14177988f2, Archiv e4b3056464a56b0ebdde4292ab8ee0b6d0d487c276bd3ba3df6cd86f2bc6ec25. Getrennte Versuche ab Horizont jeweils mit nur einer der beiden Änderungen, Repetier 9257b54571154440be77a70c913782666214dd64 und 3441f3209575388e3f21aca42db54a01f72cdfbf. Extra nach beiden Reserven wie oben, statisches SRAM unverändert. Alle Werte in Bytes.

| Board | Horizont | nur Texte | nur Motoren | zusammen #288 | Extra | statisches SRAM |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 246.804 | 246.000 | 246.116 | 245.312 | 8.384 | 5.591 |
| RF2000 | 253.696 | 252.892 | 253.000 | 252.196 | 1.500 | 5.723 |
| RF2000v2 | 253.658 | 252.852 | 252.960 | 252.158 | 1.538 | 5.743 |
| RF2000-X44 | 248.614 | 247.810 | 247.918 | 247.114 | 6.582 | 5.591 |

ScanProbe und EventLogText verwenden dieselben 20 Meldungen und zehn Hinweise. Hostkontrolle der 256 Drahtwerte einschließlich unbekannter Werte. [ELF-Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/501117e5338e12e79236d6e09ccd80c440513284/tools/task0032/scan_labels_linked.py) prüft in beiden Varianten mit gemeinsamer Tabelle alle Texte und 80 Zeigerbytes. Pro Bild und Board werden alle 484 Einzelmutationen erkannt. Die Abschaltfunktionen für X/Y/Z bleiben statische Funktionen mit denselben Sperren und Aufrufstellen. Der Linker kann sie für main und disableAllSteppersNow teilen. 23 verschiedene lokale Hostprüfungen der Kombination bestanden, darunter Ereignisprotokoll, LCD, Maschinenfehler, CMP, Rückabwicklung, Transport und G1. Beide Einzelversuche und Kombination bestehen jeweils vier AVR-, Recovery-, Transport- und IRQ-Prüfungen. Vor main, im bedingten Vordergrundpfad, bei den IRQ-Stackwerten und bei der bedingten Timer1-Obergrenze ergeben sich exakt die Horizontwerte aus der Tabelle oben. Die konkreten Zeitlagen werden separat geprüft.

CI [#2907](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49584400134), [#1343](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49584400083) und [#1863](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49584400244). Kein Integrationsnachweis.

## Grenzfall am Ende des Lesebesuchs

[Zwei gemeinsame Hosttests d1724d82](https://github.com/Nibbels/Repetier-Firmware/commit/d1724d82fd4abec17ca56f8c5cb17f45142ef5fb) als gesonderter Testcommit direkt auf 794091f1. Nicht Bestandteil von #2907. Nur die beiden serial-protocol-Dateien. Der Scheduler läuft im Test bis zur Transportprüfung vor DMS, zusammen mit echtem Empfänger, Ringen und ACK-Publikation. Der Scan-Tick ist gesetzt, der Temperaturtick bei der Abfrage frei. Ein Semikolon und 126 Nutzzeichen verbrauchen das erste Budget vollständig. LF liegt an Ringindex 255, N1 beginnt bei 0. Ein weiterer Rahmen trifft beim Scan-Tick ein. Die Vorschau sieht vor und nach dem Verbrauch dieselbe Byteanzahl, jedoch verschiedene Inhalte.

- TX mit allen 63 Bytes belegt. N1 bleibt vor dem Dispatch, bis die Bestätigung veröffentlicht ist. N2 bleibt ungelesen. Nach Freigabe folgen genau beide Bestätigungen und die beiden Ausführungen in Reihenfolge.
- M112 statt N2 wird schon in der Vorschau erkannt, noch während N1 auf die Bestätigung wartet. Varianten mit veralteter Vorschau oder fehlender Präfixverkürzung werden abgewiesen. Beide Serial-Szenarien, die 144 Rückstaufälle, die zehn negativen Präfixkontrollen und CU011 bestanden. Eigene Gegenversuche ohne Zusatzbesuch, ohne zweite Vorschau, mit verfrühtem Dispatch und mit Budget 128 wurden ebenfalls erkannt.

[Unabhängiger Prüfer fd1e8267](https://github.com/Nibbels/Repetier-Firmware/commit/fd1e8267cca815af813d2cb32c2241dd40adfc11). Im gelinkten RF2000-Bild 3b00ddfd nach 7.640 Kommentarbytes erreicht M112 nach 82.554 Takten ab dem ersten Bit die Funktion und nach 82.575 Takten den ersten PB4-Low-Zustand (5,161 ms, davon 21 Takte nach Eintritt). Nach dem letzten Zeichen 74.919 Takte. Spitze 115 und UART +167. Der Aufruf von 0x15b14 nach 0x344bc und der weitere Pfad über 0x7268 nach 0x134c4 werden direkt im ELF, an den Rücksprungadressen und anhand der Übergänge geprüft. Zeugen-SHA-256 cd84740108720059aef9915d5a6212fa722a8c91c2bb33b983e2ca3997dae5bd. Alle vier Bilder TX, Kombination, Horizont und #288 mit je 14 negativen Kontrollen erneut geprüft. Die 5,161 ms sind eine konkrete Messung und liegen über dem Wert von #287. Keine obere Schranke.

Beide EEPROM-Phasen auf RF1000 bestehen auf 3b00ddfd, 13 NACKs und laufender Schreibvorgang bei 106 ms, 15 NACKs mit abschließendem ACK bei 107 ms. Auf X44 haben beide Zeitlagen mit Kredit 63 positive Überlappung mit 18 und 15 UDR-Zugriffen in aktiven TX-Rahmen. #287 ohne Advance im langen Lauf bei Versatz 0 verarbeitet alle 10.112 Bytes, Spitze 130 und UART +296. Spur 9bce2ead148d3a70dc660048dd88e13817861bf8ba4c5cd602275e951b48a595.

## Geschwindigkeit bei gleicher Strecke

RF2000 mit Hostkredit 127 bei 60 mm/s, unveränderte Strecke mit 3.072 X und 384 E. Gleiche Fenster, Timer- und Unterbrechungskosten auf Horizont und #288 beim Vergleich der beiden jeweiligen Läufe. Für die 48er-Spur 4d295ce10745cc0d67e843b53950cb6f3786c11224ad14223930028f519e8da8 hat die Quellenprüfung den laufenden Wechsel des Auswerters erkannt. Derselbe vollständige Rohdatensatz wurde anschließend mit beiden festgehaltenen Versionen geprüft. Alle bisherigen Ergebnisse stimmen überein. Kein Leerlauf zwischen den Segmenten.

| G1 | Bis ACK / Ausführung in G1/s | Mitte / gesamt in mm/s | Mittlere 1.536 X-Abstände | Perioden | Bis Zählerprobe | Mindestabstände | CTC und Flankenversatz |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 48 | 227,39 / 223,25 | 42,47 / 37,20 | 3.797.754 | 2.689.536 | 1.071.903 | 35.020 | 1.536 − 241 |
| 96 | 166,04 / 165,07 | 37,90 / 30,63 | 4.255.099 | 3.084.516 | 1.101.043 | 67.600 | 1.536 + 404 |

Die Perioden erklären 394.980 der 457.345 zusätzlichen Takte (86,4 %). Die 48er-Reihe hat in der Mitte durchgehend 9.142 Schritte/s als Deckel. In der 96er-Reihe kosten allein die ganzzahlig aufgerundeten Mindestperioden aus den jeweiligen Segmentdeckeln gegenüber 1.751 Takten weitere 305.466 Takte. Davon 240.986 bei 97 Schritten mit Deckel 4.484 und 32 mit 4.244. Der Rest des Periodenunterschieds beträgt 89.514. Das ist eine Zerlegung der gemessenen Strecke, keine erreichbare Beschleunigung.

Schon acht Takte pauschaler Abzug würden bei 48 in 6 von 3.024 inneren Fällen und bei 96 in einem von 2.976 Fällen die 3.000er-Grenze wechseln. Bei 51 Takten sind es 24 bzw. 19. Diese Zählung belegt einen anderen Zweig und für sich allein keine Fristverletzung. Unveränderte Vergleichsrechnung von fd1e8267 an jeweils 48 und 96 G1 auf #287, Horizont und #288 geprüft.

## Vier lange Phasen auf 288

Der [kombinierte Stand 794091f1](https://github.com/Nibbels/Repetier-Firmware/commit/794091f12a0e9ea61f1bbd496d2ed204b0006ef5) verarbeitet lokal alle 10.112 Bytes, 3.072 X und 384 E netto in allen vier langen RF2000-Läufen. B64, 75 mm/s angefordert, Advance aktiv, 20.000 Kommentarbytes je Sekunde, höchstens 127 Bytes pro Besuch. Der gemeinsame PWM-Termin nach 39 × 391 Perioden liegt bei Takt 62.459.968. Keine generelle Aussage über andere Startphasen oder Dauerbetrieb.

| Versatz in Takten | Spitze von 255 | UART-Reserve in Takten |
|---:|---:|---:|
| 0 | 173 | 416 |
| 640 | 161 | 425 |
| 4.096 | 173 | 299 |
| 16.000 | 158 | 417 |

Ohne Advance bei Versatz 0 liegt die Spitze bei 90 mit UART +517. Alle neun kurzen Kontrollen liefern dieselben Spitzen und Reserven wie beim einzelnen Horizontversuch oben. Im erweiterten 75er-Phasenlauf schlägt bei 8.000 Takten der strenge UART-Nachweis nach erfolgreichem Vergleich aller Nutzbytes fehl. Bis zur Auswertung offen lassen.

## Prüfungen von #287 und #288

- #287 auf 6f224a48, Testmerge 770c49382b5efa460c17f19d763a0ba5f4410d72. [Canonical #2906](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49580362255) scheitert an der DMS-Auswertung und bei X44 an der EEPROM-Zeitlage. [Native #1342](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49580362126) und [Simulation #1862](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49580362426) erfolgreich. Artefakt 16903407469, 40.388.653 Bytes, SHA-256 fd366b91c3a6d0deccbe7659e9db7264f8db533b6fe0690ce4ac9b6062a96bdf.
- #288 auf 794091f1, Testmerge 9f5bef45df7487a95e24ef5a80f26d0755fc0e0b. [Canonical #2907](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49584400134) scheitert im RF1000-DMS-Fall und an zwei EEPROM-Zeitlagen. Native und Simulation oben erfolgreich. [Verifiziertes Archiv](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49592228163) in Nextcloud unter `Repetier-Firmware-Archive/new-evidence/Task0032/pr288-2907-9f5bef45-artifact-16903013574.zip`, 40.401.192 Bytes, SHA-256 64f246c19510ec2853a0b78912b58dcc7c23ff06b706916b37e750151abd3a3c. Rücklesen erfolgreich. Bei beiden PRs sind jeweils alle 16 Programmbilder bytegleich zu den jeweiligen lokalen Builds. Die ELF-Dateien unterscheiden sich. Alle 484 Text-/Zeigeränderungen pro Board im #2907-Archiv erkannt.
- Seit 794091f1 ausschließlich Tests. [d1724d82](https://github.com/Nibbels/Repetier-Firmware/commit/d1724d82fd4abec17ca56f8c5cb17f45142ef5fb) prüft den Scan bei blockierter Bestätigung. [7e892c86](https://github.com/Nibbels/Repetier-Firmware/commit/7e892c862d65b427763c44e6ec09ba1f508472df) verfolgt alle vier Ereignisbits bis zum selben Byte, auch bei zwei Tests des Fehlerbits und Registerwechsel. 15 statische und eine dynamische Gegenprobe je Board auf #287 und #288 erkannt. Die vier alten Tests des #283-Bilds bleiben lesbar.
- [0aa0a9cd](https://github.com/Nibbels/Repetier-Firmware/commit/0aa0a9cd6789526e2168051256c07c8b48a726a1) erhält den FE bei 107 ms und verlangt zusätzlich einen Abbruch während der Schreibzeit bei 106 ms. Lokal auf #288 liegt das Programmierende gegenüber Terminal in Reihenfolge RF1000, RF2000, RF2000v2 und X44 bei 106 ms um +6.343/+13.489/+17.115/+9.136 Takte versetzt. Bei 107 ms sind es −9.771/−2.837/+184/−7.256. Nur RF1000 hat bei 107 ms schon ein bestätigendes ACK. RF2000 und X44 haben fertig programmiert, der ACK fehlt noch. V2 programmiert weiter. Kein Gleichstand am TWI-Control-Lesen, kein DOR und kein zusätzlicher RAM-Store.
- [c2187d96](https://github.com/Nibbels/Repetier-Firmware/commit/c2187d96ad840137d3e73ee9259720ee8541eb67) behält beim RF1000 ohne Messprofil alle 20 G21 ab 85 ms mit 1 ms Abstand und Kredit 127. Letzte Freigabe bei 1.937.345, letzte ACK-Übertragung bei 1.945.664, erste DMS-Übertragung von 1.946.497 bis 1.983.512. Die Pflichtprobe mit vier weiteren Befehlen prüft den identischen Drahtpräfix einschließlich Zeitstempeln. Alle 40 zusätzlichen Bytes werden während der ersten DMS-Übertragung von 1.947.614 bis 2.015.892 freigegeben. Spitzen 90 und 120. TX/TWI-Überschneidung bleibt in der längeren Probe Pflicht. Die sechs weiteren RF1000-Profile bestehen unverändert. Alle 28 weiteren lokalen Folgetests der vier Bilder bestanden. [Separate Gegenproben 16aae67f](https://github.com/Nibbels/Repetier-Firmware/commit/16aae67f721083a59f982a67cf53e61bc10db8ff) für verspätete ACKs und frühere Ringgröße sind nicht in diesem CI-Stand.
- Wiederholung auf c2187d96, [Canonical #2908](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49594847148), [Native #1344](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49594849618) und [Simulation #1864](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49594849399). Kein Integrationsnachweis.

## Zwei UART-Plätze

Kurzlauf auf #288, RF2000 bei 75 mit Advance, fester ADC, B64 und Versatz 8.000. Die [negative Kontrolle](https://github.com/Nibbels/Repetier-Firmware/blob/4d40a7db6e8f2162a548d7be2449f9b84ce958ed/tools/task0032/g1_rx_fifo_window.py) bindet das Programmbild und vergleicht alle Empfangs-, Freigabe- und IRQ-Verläufe. 10.108 von 10.108 Nutzbytes korrekt, kein DOR, kein Verlust im Ring. Eine von 10.106 Paarbedingungen scheitert. Zeichen 9.136 (nullbasiert) endet bei 9.175.016. Das dritte Zeichen ist bei 9.176.296 vollständig, der UDR-Zugriff endet erst bei 9.176.308. Das Modell nutzt 12 Takte lang die zusätzliche Haltemöglichkeit. Keine Aussage über einen tatsächlichen Verlust auf Hardware. Der [Zwei-Platz-Nachweis](Task0032-uart-fifo2.md) bleibt Pflicht.

| Abschnitt im gelinkten Programm | Takte |
|---|---:|
| Rest des gesperrten SenseOffset-Zugriffs | 31 |
| Timer0-Überlauf | 80 |
| Fortsetzung und PWM | 1 + 561 |
| Fortsetzung und Timer1 | 1 + 583 |
| Fortsetzung und RX bis zum Ende des UDR-Lesens | 2 + 33 |
| Gesamt gegenüber 1.280 verfügbaren Takten | 1.292 |

Die übrigen 19 festen Startlagen bestehen mit maximal 153 von 255 und mindestens +89 Takten, alle 20 Rampenlagen bei 60 mit maximal 105 und mindestens +185. [Beide TX-Reihenfolgen](https://github.com/Nibbels/Repetier-Firmware/commit/2eb5050aaa4e6fa9367d9dd3265eb5f415b7c9a5) beim Versatz 15.360 erfasst und geprüft. In beiden ADC-Reihen kollidieren TX-Abschluss und Schreiben bei 98.880. Kontrollierte Alternative mit B159 und unverändertem 4.096-Takte-Raster im warmen Modell erreicht bei 8.000 eine Spitze von 119 und +175. Diese Variante verändert nur die initiale Zeitlage im Modell. Boot und übrige Zeitlagen separat bewerten.

## Nachschub auf vier Boards

[Passiver Beobachter](https://github.com/Nibbels/Repetier-Firmware/blob/2eb5050aaa4e6fa9367d9dd3265eb5f415b7c9a5/tools/task0032/g1_rx_supply.py) mit bytegleicher Wiederholung der vier lokalen #288-Spuren. 96 echte V2-G1 zu 18 Bytes bei Kredit 127. Jeweils maximal 126 Bytes bis zur Freigabe, ohne inneren Stopp. 18 negative Kontrollen je Board. Die Einträge in der letzten Spalte zählen die Schritte im mittleren Fenster mit einer Obergrenze unter 4.500 Schritten/s.

| Board | G1/s bis ACK / Ausführung | Mitte / gesamt in mm/s | Abstände über 8 ms | Schritte unter 4.500 |
|---|---:|---:|---:|---:|
| RF1000 | 165,22 / 164,35 | 40,27 / 31,21 | 15 | 1 |
| RF2000 | 166,04 / 165,07 | 37,90 / 30,63 | 14 | 129 |
| RF2000v2 | 164,36 / 161,73 | 38,23 / 31,71 | 14 | 64 |
| RF2000-X44 | 166,85 / 165,67 | 39,56 / 31,27 | 14 | 33 |

RF2000 benötigt bei 0,21 mm für 60 mm/s rund 286 G1/s. Die beobachteten Abstände von 9 bis 16 ms zwischen Aufnahmen sind keine Messung der reinen Hostlatenz. Vom 48. bis 90. Eintrag ist die Schätzung null. Bei zehn belegten Plätzen bleibt der Deckel in Zeile 68 bei 9.142. Bei neun sinkt er in Zeile 69 auf 4.484 und bei acht in Zeile 71 auf 4.244. Im mittleren Fenster belegen DMS und LCD zusammen 55.147 von 4.255.099 Takten (1,30 %). Der Wegfall dieser Funktionen würde die benötigte Rate allein nicht ermöglichen.

[Hostvergleich mit jeweils 468 identischen Eingaben](https://github.com/Nibbels/Repetier-Firmware/tree/a0a5bac820d83547dab504f5ac40fa75763d73c6/tools/task0032/refill_compare). Das ist ein Hostmodell mit vorgegebener Zeit, kein verlinkter AVR-Zeitnachweis. Beide Änderungen bleiben außerhalb der Firmware.

- Durchgehend 16 statt 8 ms. Bei gleichmäßigen 9 ms und L20 sinkt die Zahl der Täler von 265 auf 8. 167 Läufe dauern länger. Beim Mischfall mit 1.850 µs und jedem 13. Segment von 0,15 mm steigt die Dauer um 15,94 %. Bei Zeile 170 werden 111.805 Takte Wartezeit auf einen freien Platz dem Nachschub zugerechnet. Bei abwechselnd 7 und 9 ms mit jedem 13. Segment von 0,20 mm steigen die E-Rückpulse von eins auf drei.
- 16 ms nur unter Kapazität minus acht, sonst 8 ms. Alle 168 bestehenden Kontrollen bleiben gleich. 137 der 468 Läufe dauern länger. Bei 9 ms und zufällig eingestreuten 0,40-mm-Segmenten (Seed 301) entsteht eine zusätzliche Nullgrenze trotz gefüllter Queue. Beide längeren Fenster versagen auch im Vergleich mit 19 belegten Plätzen. Die direkte Erfassung eigener Wartezeit erfordert eine andere Nachbildung, denn der Hostversuch wartet bereits vor dem Aufruf der produktiven Wartefunktion.

## Früher Empfang und Advance

**B159 zurückgestellt.** Auf #288 mit 75 und Advance wird Byte 9.701 bei Versatz 640 mit nur zwei Takten Rest gelesen. Bei Versatz 15.920 endet der UDR-Zugriff bei 9.628.137 statt vor 9.628.136. Alle 10.108 Zeichen verarbeitet, ein Takt im dritten Halteplatz. Vor dem Lesen treffen die Sperre von setHeaterDuty, Timer1 und PWM zusammen. Die geänderte Phasenlage übernimmt zudem nicht die Voraussetzung des bisherigen engeren Timer0-Überlaufnachweises. Keine Änderung der Heizungsfreigabe oder des Timer0-Starts.

**Ein einziges allgemeines Fenster genügt nicht.** [Versuch ece2813c](https://github.com/Nibbels/Repetier-Firmware/commit/ece2813c9e8e4dc8080df271182c8e337ec9b53a) lässt am bestehenden Timer1-Zeitpunkt nach Selbstsperre und temporärem TOP einen wartenden Vektor zu. Lokal feste 75er bei 0, 640, 4.096, 8.000, 15.920 und 32.000 sowie 60er mit Rampe bei 320 und 4.800 bestanden. Spitze 139 von 255 und mindestens +131. Der ursprüngliche Gegenfall erreicht +269. Die vier statischen SRAM-Werte und Stackdiagnosen bleiben gleich, Flash sinkt um 12/12/14/12 Bytes.

Wenn E erst in einer verschachtelten PWM fällig wird, läuft nach der Rückkehr zunächst CLI. Für die hergeleitete E-Wartezeit bis zur Auswahl müssen dann der Überhang des laufenden Vektors und der lange geschlossene Rest von Timer1 gemeinsam berücksichtigt werden. RF2000 und v2 steigen von 4.206 auf 5.170 Takte, RF1000 von 3.647 auf 4.605, X44 von 3.807 auf 4.755. Auf RF2000 wächst die bedingte Einpulsgrenze von 11.794 auf 13.722 Takte. Mehrere zuvor gedeckte synthetische Fälle verlieren ihre Deckung. Diese Grenzen sind keine gemessenen Wartezeiten.

**[Entwurf #289](https://github.com/Nibbels/Repetier-Firmware/pull/289)**, [93d920ff](https://github.com/Nibbels/Repetier-Firmware/commit/93d920ff93e0a0d4a113c2216db045e436cdb646), Repetier 1de495b61a629bef56d3779cf75572a3a48600de. Direkt nach dem ersten CLI prüft die ursprüngliche Sequenz den freigegebenen E-Vergleich erneut. Kein neuer Timer, keine zusätzliche Zustandsvariable. Flash lokal +6/+6/+4/+6 Bytes gegen #288. SRAM unverändert. Im Hosttest acht neue Jog-Stopp- und Kontrollfälle innerhalb der geteilten Wartezeit, 61.181 Bestandsvektoren, 14 Prüfertests einschließlich 16 gezielter negativer Änderungen bestanden. Die physischen Pulse und der Tasteneingang im Jog-Hosttest sind modelliert. [Diagnosequellen](https://github.com/Nibbels/Repetier-Firmware/tree/618f989815e645d9118726ea796fd6d617009a29/tools/task0032), [Canonical #2909](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49600907219), [Native #1345](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49600907278) und [Simulation #1865](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49600907167). Prüfung siehe unten.

## Abgrenzung der beiden Entwürfe

**#288** hat alle drei oben verlinkten CI-Prüfungen bestanden. Getesteter Merge 9d115c798e27840fdcb196113a0276ea7880328c, Artefakt 16909752343, SHA-256 343f1a902b54adee53ed0d54a8d072b468189bd505456e90f173be07622324bd. Die 16 Programmdateien entsprechen den lokalen Builds 3b00ddfd, die ELF-Dateien sind verschieden. CRC auch für das 670.544.920 Byte große Advance-Protokoll vollständig geprüft. Der zusätzliche 8.000er-Fall verletzt trotzdem die FIFO2-Bedingung. Keine erneute Ablage derselben Programme wie #2907.

**#289 lokal.** Vier gelinkte Programme aus 248fdb4d20639d72e07b82ef6e265c29e270464a mit demselben Repetier-Baum wie 93d920ff. Timer1 maskiert sich vor dem ersten Öffnen selbst. Ist der E-Vergleich schon freigegeben und sichtbar, hat er Vorrang. Wird er erst im laufenden niederprioren Vektor sichtbar, zählen dessen Restlaufzeit und nach Rückkehr bis zu elf eigene Takte bis zur erneuten Auswahl. Die Schranke gilt unter den Voraussetzungen des IRQ-Prüfers. Keine gemessene Maximallatenz.

| Board | E bis Auswahl #288 → #289 | E bis Rearm/Disarm #289 | T1 eigene Takte bei einer Gruppe | Rest laut Stackdiagnose in Bytes |
|---|---:|---:|---:|---:|
| RF1000 | 3.647 → 3.639 | 3.913 | 12.975 | 786 |
| RF2000 | 4.206 → 4.198 | 4.490 | 13.297 | 639 |
| RF2000v2 | 4.206 → 4.198 | 4.490 | 13.297 | 619 |
| RF2000-X44 | 3.807 → 3.799 | 4.070 | 12.927 | 773 |

Eigene T1-Obergrenze jeweils drei Takte höher, Stackdiagnose unverändert. Kein bisher abgedeckter synthetischer E-Fall verloren. Im kurzen RF2000-Lauf bei 75, B64 und Advance bleiben bei 8.000 und 15.920 Takten Versatz 223 bzw. 256 Takte UART-Reserve, Spitzenfüllung 138 bzw. 130.

[Zusätzlicher M112-Beleg](https://github.com/Nibbels/Repetier-Firmware/commit/c6b689cb36b3727ef10b4edaf0a34c647da77b60). RF2000 nach sechs G1 und 7.640 Kommentarbytes bei 75, B64, Versatz null. Ab Takt 8.064.000 bis zum simulierten PB4-Low bei 8.129.556 vergehen 65.556 Takte (4,09725 ms), davon 57.900 nach vollständigem Empfang und 21 ab Eintritt in emergencyStop. 7.758 Bytes verbraucht, 115 im Maximum, 329 Takte UART-Reserve. Vierzehn verfälschte Varianten verworfen. Ein Messpunkt ohne Aussage über die reale Ausgangsstufe.

## Übergänge und Kosten auf #289

**Korrektur für die Langläufe.** Die bisherige Stoppzählung erfasst vorgeschriebene Wechsel der E-Richtung und E-only-Grenzen. Sie erkennt keinen internen Nullübergang bei gleichgerichteten X/E-Segmenten. Der [zusätzliche Prüfer](https://github.com/Nibbels/Repetier-Firmware/commit/5cf6db2a2abcc914e54a02e0c1795a2f0f246c77) liest für alle fünf Übergänge die Rate beider Seiten, die Veröffentlichung des Nachfolgers und den Belegungsstand. Je fünf Langläufe von #287 und #288 zeigen nach dem Vorlauf mit 2.312 Schritten genau eine Nullgrenze hinter dem ersten der sechs G1. Die Queue bleibt gefüllt. Kein weiterer Übergang fällt auf null. Bei 48 Schritten Vorlauf im Kurztest muss jeder innere Übergang positiv sein. Je Spur und Reihenfolge 20 Gegenproben, einschließlich beidseitiger Null bei unverändertem Zählerstand. Die UART-Aussage der Langläufe bleibt erhalten.

**Lastvergleich auf dem lokalen #289-Programm.** In beiden heißen Kontrollen mit E0 bei simulierten 200 °C, PID I=64, B64 und Advance werden alle Bytes angenommen. Bei 60 und Versatz 320 sind es 78 belegte Plätze im Maximum und +427 Takte UART-Abstand, bei 75 und Versatz null 158 und +190. Bei fester Vorgabe und 75 ohne Advance auf B64 sind es 105 und +392. Die diagnostische B160-Phase mit Advance ergibt 128 und +508. Alle vier haben durchgehend positive innere Übergänge.

**Was ein Funktionsverzicht ändern könnte.** RF2000 bei 60 mm/s mit Advance und 127 Byte Hostkredit. Der Weg ist gleich lang. Die Zeitanteile gelten für die mittleren 1.536 X-Abstände und enthalten keine Doppelzählung der Interrupts. DMS und LCD enthalten ihre eigenen Vordergrundtakte. Es sind Lastanteile, keine garantierten Zeitgewinne.

| G1 | ACK / Ausführung pro Sekunde | Mitte geplant / beobachtet in mm/s | Gesamt in mm/s | Takte in der Mitte | IRQ | G1-Ausführung | DMS | LCD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 96 × 0,21 mm | 164,94 / 164,07 | 52,29 / 37,79 | 30,71 | 4.268.239 | 64,21 % | 26,78 % | 0,97 % | 0,32 % |
| 48 × 0,42 mm | 227,29 / 223,05 | 59,97 / 42,38 | 37,15 | 3.805.664 | 61,70 % | 0 % | 12,12 % | 0,80 % |

Kein interner Stopp in beiden Kreditläufen, je 18 Abweisungen. Bei 48 Zeilen ist vor dem Fenster alles veröffentlicht. Der größere DMS-Anteil fällt dann in frei gewordene Vordergrundzeit. Selbst rechnerisch sind beim knappen 96er nur 55.155 von 4.268.239 Takten direkt DMS und LCD zugeordnet. Bei 48 reichen die Bestätigungen für die Anforderung von 142,86 G1/s aus, die Schrittfolge erreicht trotzdem nur 42,38 mm/s in der Mitte. Bei 96 fehlen zudem Bestätigungen gegenüber den erforderlichen 285,71 G1/s.

[Advance-Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/5cf6db2a2abcc914e54a02e0c1795a2f0f246c77/tools/task0032/g1_rx_advance_cost.py) im getrennten Sechser-Kurzlauf bei 75, B64, Versatz null. Eingaben, Programme und X/E-Summen identisch. Für 3.072 Timer1-Schrittaufrufe und alle E-Dienste kostet Advance 4.227.109 statt 3.926.800 Takte. Mehrbedarf 295.660 in Timer1 plus 4.649 in Timer0-E, insgesamt 300.309 Takte bzw. 18,77 ms CPU-Zeit. Bei 3.017 von 3.072 Aktualisierungen bleibt der ganzzahlige Vorhalt gleich. 391 Schritte vor und sieben zurück statt 384 vor. Abschalten ändert die Extrusionsbewegung. Die Kosten sind kein Nachweis eines gleich großen Zeitgewinns auf der Bahn.

[Gemeinsame Nachmessung](https://github.com/Nibbels/Repetier-Firmware/commit/a1752ae240d538d8dbf478bbec37c4bc1c077670) fordert 108 vollständige Fahrten statt der zwei erwarteten Verluste von #283. Beim erzwungenen Stillstand werden die Zeitstempel der offenen Interrupts vor dem Abbruch erfasst. Der alte RF1000-Fall mit der fehlenden Zeitbilanz und zwei neue lokale RF1000-Fälle geprüft. Bei 75 und 150 liegt die simulierte Abschaltflanke 7.883 und 10.241 Takte hinter der Frist. Die laufende Timer1-Zeit zählt einmal, der darin laufende PWM-Vektor bleibt separat sichtbar. Je sieben Bestands- und fünf neue Gegenproben pro neuer Spur. Die gemeinsame Prüfung folgt im Zusatzlauf #8.

## Empfangsprüfung auf #289

**Lokale Replays auf 248fdb4d, Programmgleichheit mit #2909 nachgeprüft.** RF2000 bei B64. Je 20 untersuchte G1-Startversätze mit Advance und 20.000 Kommentarbytes/s im Lastfenster. Jeweils alle 10.108 Bytes verarbeitet und 3.072 X mit netto 384 E. Alle 40 kurzen Spuren mit positiven inneren Übergängen und ohne Leerlauf. 800 gezielt veränderte Übergänge verworfen. Jeweils genau eine TX-Reihenfolge. Die 75er-Fahrt mit festem ADC erreicht höchstens 149 belegte Plätze bei Versatz 16.000 und mindestens +199 Takte vor dem dritten Zeichen bei 16.640. Die 60er-Rampe erreicht höchstens 104 bei 320 und mindestens +156 Takte bei 12.000. Kein Beleg für beliebige Eingangsphasen.

Lange Probe einschließlich des gemeinsamen 39/391-PWM-Termins bei 62.459.968. Alle 10.112 Bytes verarbeitet, höchstens 127 pro Besuch. Je 100 RX in 5 ms vor und nach dem Termin, 504 LCD-Bytes, 34 DMS-Ergebnisse. Jeweils genau die Nullgrenze nach G1 1 bei gefüllter Queue. Je sieben reguläre, fünf zusätzliche und 20 Übergangs-Gegenproben verworfen. In jedem Lauf gelten 3.072 X und 384 E netto.

| Advance | Versatz | Belegt von 255 | UART-Reserve in Takten | Verzug am gemeinsamen Termin | E rückwärts |
|---|---:|---:|---:|---:|---:|
| an | 0 | 169 | 472 | 67 | 14 |
| an | 640 | 162 | 356 | 68 | 14 |
| an | 4.096 | 120 | 352 | 1 | 14 |
| an | 16.000 | 164 | 251 | 66 | 14 |
| aus | 0 | 90 | 238 | 0 | 0 |

96-G1-Kontrollen ohne internen Stopp auf jedem Board. RF1000 / RF2000 / RF2000v2 / X44 erreichen 165,59 / 164,94 / 163,69 / 164,65 G1/s bis zur letzten Bestätigung. Mitte 40,23 / 37,79 / 38,74 / 39,16 mm/s. Die Last aus echten kurzen G1 bleibt eine eigene offene Aufgabe.

[Kosten der beiden Restbegrenzungen](https://github.com/Nibbels/Repetier-Firmware/tree/d71580fda72a92707b67e26142ca40a2a275b3b7/tools/task0032/junction_equal). Originalspur 6956eaaf967e0b641a00ed8e02c149a0427c339041214a3912cb19c3c07ab35c auf RF2000 bytegenau reproduziert. 71 von 95 Übergängen haben identische Projektion, Beschleunigung und Länge, jeweils 3.824 für beide Ausgänge. Von 535.715 eigenen Takten in diesen 71 Lookahead-Aufrufen kosten die zwei Begrenzungen 269.257 und 69.858. Der untersuchte Teil nach der ersten Wurzel samt zweitem Aufruf umfasst 250.005 Takte, davon 246.752 im ACK-Intervall von 9.312.512. Bei kostenloser Ersetzung ohne Phasenänderung entspräche das 169,43 statt 164,94 G1/s. Hostversuch mit unverändertem Referenzplaner, 20.000 Paaren, weiteren 20.000 gleichen Projektionen, 345.318 Restfällen, 1.440 Grenznachbarn und 31 Abweisungen erfolgreich. Keine AVR-Ersparnis gemessen. Keine Änderung des Planers.

## DMS-Abdeckung und exakter Prüfstand

**#2909 rot, #1345 und #1865 grün.** Kopf 93d920ff93e0a0d4a113c2216db045e436cdb646, Testmerge b9137506e93b537b9f9953c8eebf504b9a688bee. Alle 16 Programmdateien entsprechen den lokalen Builds. ELF-Dateien abweichend. Je Board 484 negative Textprüfungen verworfen. Flash 245.318 / 252.202 / 252.162 / 247.120 B, globales SRAM 5.591 / 5.723 / 5.743 / 5.591 B. RF2000 hat zusätzlich zur reservierten Marge von 256 B noch 1.494 B Platz. Der absichtliche Überkredit erreicht auf allen Boards den Terminalzustand. Auf #2909 fehlen wegen des Abbruchs der vollständige Advance-Bericht und die nachfolgende gemeinsame Auswertung.

RF2000-X44 im Grundfall und RF1000 mit gemessenem Profil abwärts waren mit 200 Bytes bereits 8.965 und 8.767 Takte vor dem ersten DMS-START fertig. Am exakten Artefakt auch mit beiden Profilrichtungen beider Boards reproduziert. [Korrektur 6afc6b55](https://github.com/Nibbels/Repetier-Firmware/commit/6afc6b55785267365ed2c151bb81f54768c4a126) behält die 20 Originalbefehle und verlangt je eine zweite Fahrt mit vier zusätzlichen Befehlen. Je Paar stimmen das erste 200-Byte-Drahtpräfix samt Zeitangaben und die Profildaten einschließlich EEPROM-Startbild, Offset und Richtung überein. Alle sechs Paare mit 50 gelesenen Bytes während der ersten DMS-Transaktion, darin alle 40 zusätzlichen Bytes. Im kurzen Kontrollfall jeweils null. Keine Vertauschung von Profil und ausgeschalteter Kompensation zulässig. Keine Änderung der Firmware. Acht weitere CMP-/Heizkontrollen sowie beide beheizten FE-Phasen je Board auf dem CI-Programm bestanden. Alle neuen Profil-Gegenproben bestanden.

Entscheidender Fehlernachweis und gemeinsame Eingabe für den [Zusatzlauf #8](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49610614038) auf 92a91d0614b8e9b488ce578bc1abda286ad5744e. Artefakt 16912227920 aus [#2909](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49600907219), 40.404.204 Byte, SHA-256 518d6339a31ee7afe4c2a32ad414c6914d258ff326250b6d60b0d64d35208e2c. Nextcloud `Repetier-Firmware-Archive/new-evidence/Task0032/pr289-2909-b9137506-artifact-16912227920.zip`. [Rücklesen und SHA-Vergleich bestanden](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49610833658).

[Canonical #2910](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49611252524), [Native #1346](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49611252821) und [Simulation #1866](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49611252710) auf 6afc6b55785267365ed2c151bb81f54768c4a126 gestartet. Ergebnis und vollständige Auswertung von #8 stehen aus.

## Zusammengeführte Lastfälle auf #289

**[Zusatzlauf #8](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49610614038) blieb rot.** 13 von 14 Jobs bestanden. Alle 14 ZIP-Prüfsummen und die vollständige Zuordnung zu den Aufgaben geprüft. Der rote Job 152778566560 lieferte seine zwölf Spuren einschließlich der frühen X44-Abschaltung. Eingabe ist das oben archivierte #2909. [Bindung und Auswertung](https://github.com/Nibbels/Repetier-Firmware/tree/3c71e95882772d5e88321bbd57c8766886c42fd8/tools/task0032) benutzen den festen Messstand 4e6ec3cbe4e8984a1a548e180b2e22f64b6849b4, den echten Testmerge und identische Firmware. Die Aufteilung und Erzeugung stehen in [g1_rx_capture.py](https://github.com/Nibbels/Repetier-Firmware/blob/92a91d0614b8e9b488ce578bc1abda286ad5744e/tools/task0032/g1_rx_capture.py).

**108/108 reguläre Fahrten.** Alle beendet, keine beobachteten RX-Verluste oder Fortschrittsfehler. 274.984 interne Timer-Arme bilanziert, 748 reguläre und 648 weitere Zeit-Gegenproben verworfen. Die Reserve ist der Abstand vom Ende des UDR-Lesens bis zum Ende des zweiten tatsächlich nachfolgenden Zeichens. Die letzten beiden Zeichen haben keinen vollständigen Vergleich.

| Board | Fahrten | Kleinste Reserve in CPU-Takten | Größter Rückstand ab UDR in Bytes | Beobachteter Stack in Bytes |
|---|---:|---:|---:|---:|
| RF1000 | 14 | 432 | 126 | 426 |
| RF2000 | 66 | 183 | 149 | 435 |
| RF2000v2 | 14 | 462 | 126 | 435 |
| RF2000-X44 | 14 | 259 | 126 | 433 |

RF2000 bei 38 ohne Advance liefert das Minimum. Bei den bisherigen Verlustfällen 60 und 75 mit Advance bleiben 392 bzw. 329 Takte, Rückstand 83 bzw. 149 Byte. Andere Startphasen und der längere PWM-Vergleich bleiben eigenständige Messungen. Kein allgemeiner Nachweis für Dauerlast, Stack oder reale Hardware.

**Stillstand.** Sieben reguläre Vergleichsabschaltungen mit je sieben und fünf Gegenproben sowie der alte RF1000-Präfix bestanden. Beim RF2000-X44 mit 150 sind beim Lesezugriff in Takt 4.829.358 noch drei Timer5-Schritte bis OCR5A übrig (18.864 gegen 18.867). Die vorhandene Schutzschwelle beträgt vier. PB4 fällt bei 4.829.389, also 563 CPU-Takte vor dem Vergleich. Das alte Kriterium eines bereits gesetzten Vergleichsflags trifft hier nicht zu. Die Bilanz endet bei 4.829.399 einschließlich des noch laufenden Timer1-Interrupts und der darin laufenden PWM. Der [separate Test #9](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49613841058) auf a0c6c42f73d2af2b6ae79705028e98cfde470028 reproduziert die Originalspur nach dem Entpacken bytegleich und weist 13 Manipulationen ab. Bei 640 Takten späterem Start fällt PB4 4.812 Takte nach dem Vergleich. Der unveränderte Flagtest und alle sieben Gegenproben bestehen. Artefakt 16914883091 mit SHA-256 d56921160e27e9834405cc2669a4c89adfddca20a05296cddb98d79753722ed9 mit beiden lokalen Spuren und Bericht verglichen.

**16 gemischte E-Folgen.** Der alte Leser erwartete eine andere HAL, den alten Ausführer und eine Ringadressierung modulo 128. Der neue Leser koppelt die gemeinsam geprüften Dateien an genau einen Quellbaum und prüft die Adressierung modulo 256. Hostkredit 127, 128 ACK zu 2.304 Bytes, 40/40 Queue, 1.456 X-Schritte einschließlich Vorlauf, netto 288 E-Schritte und 1.024 logische Timer-Arme je Lauf. Alle 384 Gegenproben abgewiesen. RF1000 ohne und RF2000v2 mit Advance haben bei gruppiertem Nachschub am G1 79 genau einen Übergang von sieben auf sechs Slots zwischen E-Vorbereitung und Geometrie. Zusätzliche LDS-Beobachtung am PC 0xea3a bzw. 0x29d22 liest sechs bei 14.578.572 bzw. 14.586.698, jeweils 50 Takte vor der Geometrie. Das ergibt 825 statt 875 Schritte/s. Die beiden lokal wiederholten Rohberichte stimmen bytegenau mit #8 überein. Es gab einschließlich des ersten G1 nach dem bereits gefüllten Präfix 128 Zugriffe. Die zusätzliche Erwartung von nur 127 war falsch. [Erneute Prüfung #10](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49615863696) auf fd44ddef57741f097c06e01a4e99292a272eb755 prüft alle 128 sowie die 16 Originalspuren.

## Wiederholungen und Timer1

[Wiederholungsanalyse](https://github.com/Nibbels/Repetier-Firmware/blob/5ca6da089fe7ddd5f7fb293dc47c071910d8de6e/tools/task0032/g1_rx_repeat_cost.py) auf den beiden Kreditläufen. 96 G1 benötigen bereits nur 56 Slots. Von 95 Übergängen sind 40 Wiederholungen, 31 treffen einen bereits doppelt belegten identischen Slot, 24 wechseln die Obergrenze. Bei 48 sind es 28 Slots und 20/20/7 Übergänge. In den 40 Wiederholungen kosten die vollständige Vorbereitung 371.249 und die Paarplanung 301.211 eigene Takte. Das ist der gemessene Aufwand, keine realisierbare Gesamtersparnis. In 20 der 40 Fenster zwischen Fixieren und Wiederöffnen des Endes läuft Timer1 insgesamt 23-mal. Der kleinste beobachtete Füllstand beträgt acht. Bei einem vorgerückten geschützten Ende muss die reguläre Freigabe weiterhin funktionieren. Ein Direktfall braucht die erneute Prüfung im gesperrten Abschnitt und den regulären Rückfall. Nachschubzählung, Endpunkte, E, Schichtzustand und Bremsreserve bleiben erhalten.

Timer1 braucht beim 96er im Mittel 1.429 eigene Takte innen, 3.535 beim Wiederholen und 3.813 beim Slotwechsel. Eine reine Erweiterung der Wiederholungszahl spart die meisten dieser Aufrufe nicht. [Getrennte Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/2b3897c4e8b8866690c91a64557e06ed2757835e/tools/task0032/g1_rx_timing289.py) mit eingefrorenen Phasen, nur bei wiederverwendeter X-Periode unter 3.000. Ein rechnerischer Vorlauf um 96 Takte ergäbe beim 48er in 1.485 von 1.536 Abständen 44,03 statt 42,38 mm/s, beim 96er in 1.039 Abständen 38,69 statt 37,79. Keine neue Terminierung gemessen. Allein die bisherige Interruptzeit des 96ers von 2.740.435 Takten überschreitet das gesamte 60-mm/s-Budget der Mitte von 2.688.017 Takten. Daher vor weiteren Eingriffen zuerst die Arbeit pro physischem Schritt untersuchen. Keine Funktion gestrichen.

## Timer1 je Schritt und Gegenprobe für Advance

**#10 grün.** Beide Reihen von 128 direkten Lesezugriffen und alle 16 Auswertungen bestätigt. Der Vergleich des vollständigen Berichts mit der lokalen Auswertung ist identisch. Artefakt 16915893678, 8.344 Bytes, SHA-256 7d52e848770d2c2a688798781ea7a9505252020f197ed4f8b87065b87974c0c9. Die Rohspuren können mit dem archivierten #2909 und dem Messstand von #8 nacherzeugt werden.

**[PC-Messung](https://github.com/Nibbels/Repetier-Firmware/blob/4b75690148bbe8feac1bdd19f7694c38e0c56f43/tools/task0032/g1_rx_t1_pc.py) auf RF2000.** Dieselben 48/96 Kreditläufe auf 248fdb4d wie oben. Alle Ergebnisfelder nach Wiederholung gleich. Alle 3.072 Timer1-Aufrufe mit Schritt je Lauf stimmen einzeln nach Abzug geschachtelter IRQs mit den gemessenen Intervallen überein. Die Tabelle betrachtet nur innere Schritte im mittleren Fenster. Übergänge belegen zusätzliche Zeit. Eigene Takte je Aufruf, auf zwei Stellen gerundet. Aufgerufene Hilfsfunktionen sind getrennt gezählt.

| G1 | Innere Schritte | Timer1 gesamt | performMove | Vektor 17 | Z-Korrekturdienst | updateAdvanceSteps | stopBraking über alle Aufrufe je Schritt |
|---|---:|---:|---:|---:|---:|---:|---:|
| 48 | 1.512 | 1.242,73 | 556,11 | 303,04 | 79 | 74,00 | 51 |
| 96 | 1.488 | 1.396,81 | 538,47 | 309,02 | 79 | 77,46 | 51 |

Die Z-Korrektur setzt bei ausgeglichenem Ziel in stepCorrection auch die Rampe zurück. Ein früher Rücksprung müsste dieses Verhalten erhalten. Der Z-Dienst kostet hier 79 eigene Takte auch ohne Korrekturschritt. Das ist kein Preis für das gesamte BedMesh. Die drei Aufrufe der Bremsabfrage kosten zusammen 51 eigene Takte. Für eine Zusammenlegung muss geklärt sein, wo zwischen den Abfragen ein Fehler oder neuer Zustand sichtbar werden kann.

**[Gegenbeispiel für das Auslassen der Vorhaltberechnung](https://github.com/Nibbels/Repetier-Firmware/blob/4b75690148bbe8feac1bdd19f7694c38e0c56f43/tools/task0032/g1_rx_lead_guard.py).** In 65 regulären Fahrten mit Advance bleibt der Vorhalt bei 118.385 inneren Schritten mit gleicher Rate gleich. In den acht gemischten E-Läufen gibt es 6.568 solche Gleichheiten und sechs Gegenfälle. Alle vier gleichmäßigen Eingaben sowie RF2000 und RF2000v2 bei gruppiertem Nachschub treffen G1 114 beim ersten von acht Schritten. Beim RF2000 mit gruppiertem Nachschub bleibt die Rate bei 1.523 und der Gewinn bei 163. Das Produkt 248.249 entspricht drei ganzen Schritten mit Rest 51.641. Vorher sind bei null ausstehenden Schritten vier zulässig. Nach dem Hinzufügen eines E-Schritts sind drei gefordert, wodurch sich das ausstehende Plus eins ausgleicht. Der Verzicht allein wegen gleicher Rate ließe einen Schritt übrig. Der aktuelle Code rechnet richtig. Der Test verlangt genau diese sechs Fälle. Kein pauschales Auslassen und kein Ausbau von Advance.

## Gleichzeitiger ASCII-Empfang und ACK auf X44

**#2910 rot, #1346 und #1866 grün.** Testmerge 18769a5c411c1706e26e2f226358657542716f16, Läufe und Kopf [oben](#dms-abdeckung-und-exakter-prüfstand). Artefakt 16918300367, 40.398.833 Bytes, SHA-256 ca3f1d087bb24fc4563bd36f76c0cdcf007bd994374c351364bdee1aaeed5f0b geprüft. Alle 16 Programmdateien und vier ELF stimmen mit dem archivierten #2909 überein. DMS-Abdeckung bestanden. In beiden OCR-Reihenfolgen des geprüften ASCII-G1 mit Extrusion auf RF2000-X44 kommt der letzte UDR-Abschluss bei 2.029.472. Das erste gesendete ACK beginnt erst bei 2.038.528. Die Lücke von 9.056 Takten erfüllt keine Gleichzeitigkeit. Auf den CI-Bildern sind beide Fehlschläge und die anderen 22 erfolgreichen Fälle reproduziert.

[58d4fa58](https://github.com/Nibbels/Repetier-Firmware/commit/58d4fa58657f3157d82e08c4ada539e4ed4bfba0) behält die Originalspur und verlangt einen weiteren Lauf mit identischen Nutzdaten, unverändertem Kommentarvorlauf und dem Befehlsblock genau eine Zeichenzeit später. Sechs UDR-Abschlüsse im offenen Intervall echter TX-Zeichen in beiden Durchläufen. Eine Lücke zwischen Zeichen zählt nicht. Je sieben Gegenproben mit geändertem Modus, OCR-Reihenfolge, ursprünglicher Abschlussgrenze, Nutzbyte, Startzeit, leerer Deckung und ACK verworfen. Auch die drei nachfolgenden RX-Kontrollen, die ECMP-Prüfungen sowie die Hostprüfungen für G1-Abdeckung und USART TX bestehen lokal. Die Firmware ist unverändert. Neuer Testmerge e0930a49908dab5405fd978d659e6bea62fd2c31 auf 636c0069, [Canonical #2911](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49619269182), [Native #1347](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49619269153) und [Simulation #1867](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49619269228) gestartet.

**Vergleich mit Main 14842044.** Originalarchiv [#2897](Task0032-rx-gap-proof.md#integration-auf-ai-firmware-review) erneut über SHA-256 und die vier ELF geprüft. Gegen #2910 ergibt sich inklusive Auffüllung folgende Bilanz. Die Flash-Reserve zieht die vorgeschriebenen 256 Bytes bereits ab. Der verbleibende Speicher nach Stack ist eine bedingte Diagnose des lokalen gleichen Programms, keine globale Garantie.

| Board | Flash-Änderung in Bytes | Flash-Reserve | Änderung globales SRAM | Bedingter Rest nach Stack |
|---|---:|---:|---:|---:|
| RF1000 | −1.088 | 8.378 | +131 | 786 |
| RF2000 | −1.150 | 1.494 | +129 | 639 |
| RF2000v2 | −1.150 | 1.534 | +129 | 619 |
| RF2000-X44 | −1.156 | 6.576 | +131 | 773 |

## Integration von #289

**PR bestanden.** Jobs 152809758808 und 152809757217 für Canonical und Native. Kopf [58d4fa58](https://github.com/Nibbels/Repetier-Firmware/commit/58d4fa58657f3157d82e08c4ada539e4ed4bfba0), getesteter Merge e0930a49908dab5405fd978d659e6bea62fd2c31. [Canonical #2911](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49619269182), [Native #1347](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49619269153) und [Simulation #1867](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49619269228) grün. Beide ZIPs heruntergeladen und geprüft.

| Lauf | Artefakt | Bytes | SHA-256 |
|---|---:|---:|---|
| #2911 | 16920992561 | 85.695.218 | a1849d75676df8bf29e9988e5419501e9bc45badc86487c6aca4b44dbd10bbcc |
| #1347 | 16922045804 | 31.282.141 | 34305a933bb8df578448ffbf0ee78963b3e2778ef6a6ab951d1123d2228076c6 |

Alle vier ELF und alle 16 Programmdateien aus #2911 sind bytegleich zu #2909. Der vollständige Advance-Bericht mit 680.295.131 Bytes ist lesbar, SHA-256 89e4625e79537bca6c595efa57b135d85d27469012726bfdf0ac994f279c9b0e. Die 16 Planner/E- und acht RX-Fälle enthalten die erwartete Überlappung einschließlich des zusätzlichen X44-Nachweises mit je sechs Abschlüssen in beiden OCR-Reihenfolgen. Die ursprüngliche Lücke von 9.056 Takten bleibt nachgewiesen. Der absichtliche Überkredit endet auf allen vier Boards im Terminalzustand 3 ohne Hardware-DOR. 484 geänderte Text-/Zeigerfälle pro Board verworfen. Der native Bericht ist an den Canonical-Hash und denselben Testmerge gebunden. Die 630 / 622 / 596 / 558 abweichenden Anwendungsbytes sind vollständig zugeordnet, sechs Gegenproben bestanden. Der native Vergleich ist getrennt vom Vergleich der Canonical-Programme zwischen Läufen.

**Main.** [PR #289](https://github.com/Nibbels/Repetier-Firmware/pull/289) auf [68265bd8](https://github.com/Nibbels/Repetier-Firmware/commit/68265bd8a3c4cec178757469e59e6638e82453e5) integriert. Gegen e0930a49 ändern sich ausschließlich die beiden Akten Task0032 und Task0032-rx-g1. [Canonical #2912](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49627980254), [Native #1348](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49627980248) und [Simulation #1868](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49627980217) am exakten Push 68265bd8a3c4cec178757469e59e6638e82453e5 bestanden. Firmwarebaum 9b95f81a5f13cb1f52df96fce6a96d927f4849ff einschließlich der damaligen Dokumentation. Der Nachfolger a4d373fa und der Abschlussvermerk ändern nur die beiden vom CI ausgeschlossenen Markdown-Akten. Keine neue Binärqualifikation dieser Dokumentationsstände.

| Lauf | Job | Artefakt | Bytes | SHA-256 |
|---|---:|---:|---:|---|
| #2912 | 152840965189 | 16923513633 | 85.694.676 | cdd1bfa9f65074da269452d1207c664225ff162d1ce3cbed2830262c92848d97 |
| #1348 | 152840964849 | 16922874648 | 31.281.950 | bf8e3400a323649b7dad3ecf864c917e4da78c2cb834b63d50d3db7756b0d375 |

**Einzelprüfungen nach dem Download.** Archivgröße, SHA-256, Testcommit, Programm- und ELF-Hashes geprüft. Zwischen PR und Main 20/20 Canonical-Dateien und 12/12 native Dateien bytegleich, jeweils innerhalb derselben Buildart. Native #1348 bindet den exakten SHA-256 von #2912. Die vier Vergleichsberichte für die Boards stimmen mit #1347 überein, sechs Gegenproben. Pro Board 18 gemeinsame Fälle, acht verschachtelte und acht mit stabiler Kompensation im gemeinsamen Bericht. Gegen #2911 unterscheiden sich dort nur Testcommit und Eingabearchivhash. Der vollständige Advance-Bericht von #2912 hat 680.295.131 Bytes und SHA-256 50f7bb0940231cb60ccaa535733f561327ddea8cb41eb44f4e2eaaccab491515. Nach Abgleich des Testcommits und der vier Disassembly-Hashes identischer Inhalt. Die vier Disassemblies unterscheiden sich nur im temporären Buildpfad. Die beiden X44-Zeitlagen, Überkredit, die 484 Textgegenproben je Board und die vier oben angegebenen Ressourcenpaare erneut geprüft.

**Aufbewahrung.** Vollständiges Main-Referenzarchiv für die nächsten Timer1- und RX-Vergleiche in Nextcloud unter `Repetier-Firmware-Archive/new-evidence/Task0032/main-2912-68265bd8-artifact-16923513633.zip`. [Transfer 49635787134](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49635787134), Job 152868935983. Rücklesen mit identischer Größe und SHA-256 bestanden. #2909 bleibt die nachweislich verwendete Eingabe für die Zusatzreihen und der ursprüngliche DMS-Gegenfall. Keine weitere Kopie der PR-ZIPs oder des abgeschlossenen nativen Vergleichs erforderlich. Entwicklungsstand ohne Hardware- oder Releasefreigabe.

## Aufwand innerhalb eines Schritts und an der Segmentgrenze

[PC-Auswertung und 192 Z-Prüfungen](https://github.com/Nibbels/Repetier-Firmware/commit/3c36b446ecc196fa3278c7b3480862a104f4c443) auf dem Messzweig. Für `g1_rx_inner_work.py` jeweils die Originalspur des Kreditlaufs und die Ausgabe von `g1_rx_t1_pc.py` verwenden. Der Prüfer bindet beide Eingaben an ihre SHA-256. Die Zahlen gelten für den RF2000 im mittleren Wegfenster mit 1.536 X-Abständen, davon 1.512 bzw. 1.488 innere Schritte. Die Kosten der Aufrufe sind einschließlich der jeweils zugehörigen Unterprogramme gezählt. IRQ-Verschachtelung und Segmentgrenzen sind aus der Tabelle herausgerechnet.

| Gemessene Arbeit in CPU-Takten | 48 G1 | 96 G1 |
|---|---:|---:|
| Sichern und Wiederherstellen von neun Registern im Z-Dienst bei ausgeglichenem Ziel | 54.432 | 53.568 |
| Zweite Abfrage von Stopp und Pause im aktiven Pfad, einschließlich Sprung | 45.360 | 44.640 |
| Aufruf und Rückkehr von setLeadSteps bei nach der Rundung gleichem Vorhalt | 28.728 | 28.025 |
| Wiederholte Prüfungen bei gleichbleibender Energie innerhalb der Ausstiegsreserve | 153.264 | 116.287 |
| Summe dieser vier Teile | 281.784 | 242.520 |

Damit sind 7,40 bzw. 5,68 % der gemessenen Gesamtzeit erfasst. Das ist kein vorhergesagter Gewinn. Im 96er fehlen für die Sollzeit in diesem Fenster 1.580.222 Takte. Auch ein vollständiges Entfallen dieser vier Teile bei sonst gleicher Spur würde dafür nicht reichen. Die 48er-Messung umfasst 24 und die 96er 48 Segmentgrenzen. Die 32-Bit-Division für den Bremshorizont kostet dort zusammen 14.040 bzw. 27.963 Takte. Identische Höchstrate, identische Beschleunigung und ein unveränderter Rohquotient liegen an 24 bzw. 38 Grenzen vor. In drei weiteren Übergängen des 96ers stimmen beide Eingaben, aber die vorherige Abflachung hat den Quotienten durch 0 oder UINT32_MAX ersetzt. Der Rohwert ist dann neu zu berechnen. Die Ausstiegsreserve ist immer neu zu bestimmen.

**Priorität der nächsten Versuche.** Zuerst die erneute Periodenprüfung nach bereits bestätigter Wiederverwendung innerhalb der Ausstiegsreserve untersuchen. In der Mitte sind 1.488 bzw. 1.129 Wiederholungen mit je 103 Takten betroffen. Nur die Quadratprüfung allein beträfe 1.512 bzw. 1.167 Schritte mit 44 Takten. Die Alternativen überlappen. Bei neuer Armierung, Aktivierung, Wiederholung oder Wiederaufnahme die alte Zusage verwerfen. Aktuelle Skala und Bremsanforderung immer prüfen. Im 48er wechselt am Schrittereignis 2.712 in G1 43 die Rate von 9.142 auf 9.116 trotz vorher konstanter Periode, Höchstrate und exakt passender Ausstiegsenergie. Die Advance-Projektion bleibt pro Schritt erforderlich. Einen Vergleich vor der Veröffentlichung erst nach der Rundung vornehmen. Bei Stopp/Pause nur den Teil zwischen zwei Abfragen ohne Öffnung für Interrupts und ohne Zustandswechsel untersuchen. Nach einem Korrekturaufruf muss neu geprüft werden.

**Z-Rampe.** `python3 -B tools/task0032/g1_rx_z_idle.py /pfad/ci2909.zip` am archivierten #2909 prüft alle vier Boards, beide Vorzeichen, sechs Zustände und die vier Alterswerte 48.015, 48.016, 51.016 und 51.017. Nach genau einem Puls setzt ein zugelassener Dienst bei ausgeglichenem Ziel die Rampe auf 15. Erst bei 51.017 ist ein weiterer Puls in derselben Richtung möglich. Ohne den Dienst oder bei Maschinenfehler, Scan oder schlafendem Z-Treiber mit oder ohne Referenz bleibt der vorherige Zustand bestehen. Dann genügt 48.016. Alle 192 isolierten Zustandsproben bestanden. Kein neuer Zeitnachweis des vollständigen Interrupts. Ein Auslagern des aktiven Zweigs muss diesen Unterschied bewahren und auch bei laufender Korrektur gemessen werden.

## Vergleich mit und ohne Advance

[Erweiterter Kostenprüfer 725bc573](https://github.com/Nibbels/Repetier-Firmware/commit/725bc57370406795ca724e57d12c4c60a1a3595c) mit den 48er- und 96er-Kreditläufen. Dieselben binären G1, derselbe simulierte Heizbetrieb, identische Eingangsparameter bis auf Advance 20 bzw. 0 ms. Die Einstellung ist nur im Vergleichslauf geändert. Alle zehn vollständigen Messspuren aus den lokalen Programmen stimmen nach erneuter Ausführung auf den vier archivierten ELF aus #2909 mit den jeweiligen CI-Bildern überein. Die ursprüngliche Sechserprobe liefert weiter denselben Bericht.

| Board | G1 | ACK/s an → aus | Mitte in mm/s an → aus | Gesamte Fahrt in mm/s an → aus | Zusätzliche CPU-Takte mit Advance |
|---|---:|---:|---:|---:|---:|
| RF1000 | 96 | 165,59 → 178,65 | 40,23 → 38,76 | 31,33 → 32,19 | 234.581 |
| RF2000 | 96 | 164,94 → 171,55 | 37,79 → 38,68 | 30,71 → 33,50 | 169.907 |
| RF2000v2 | 96 | 163,69 → 167,64 | 38,74 → 39,36 | 32,06 → 33,42 | 70.357 |
| RF2000-X44 | 96 | 164,65 → 174,90 | 39,16 → 40,59 | 30,85 → 33,34 | 211.005 |
| RF2000 | 48 | 227,29 → 238,17 | 42,38 → 42,70 | 37,15 → 37,35 | 300.661 |

Differenz aus den Eigenzeiten der 3.072 schrittausgebenden Timer1-Aufrufe und allen Timer0-E-Diensten. Verschachtelungen sind nur einmal enthalten. Die Differenz schließt die geänderte Nachschub- und Rampenlage ein. Beim RF1000 sinkt zum Beispiel die aus den Sollperioden errechnete Mitte von 57,16 auf 53,85 mm/s. Das erklärt, warum geringerer Rechenaufwand nicht in jedem Abschnitt zu höherem Tempo führt. Ohne Advance liegen alle 96er deutlich unter den benötigten 285,71 G1/s. Kein innerer Stopp in den zehn Läufen. Jeweils 3.072 X und netto 384 E. Mit Advance gibt es 391 Vor- und sieben Rückpulse, ohne genau 384 Vorpulse. Die Regelung bleibt erhalten.

**Reproduktion.** Wie in Zusatzlauf #8 den [festen Messstand](https://github.com/Nibbels/Repetier-Firmware/tree/4e6ec3cbe4e8984a1a548e180b2e22f64b6849b4) und Testmerge b9137506 mit `g1_rx_joint.py` an das archivierte #2909 binden und die ZIP als evidence entpacken. Bei 725bc573 unter tools/task0032 mit `g1_rx_credit_check.py --meter meter --archive ci2909.zip --evidence evidence --out DATEI --board BOARD --count N --feed 60 --advance MODUS --offset 0 --finish 940 --guard 160` je Eintrag on und off getrennt erfassen. `g1_rx_advance_cost.py --count N --on DATEI_AN --off DATEI_AUS` verlangt identische Eingabe- und Programmzuordnung. Die Messungen sind lokale Auswertungen der verlinkten Programme. Keine Aussage zur Druckqualität oder zur Worst-Case-Laufzeit.

## Gleiche Strecke mit sieben Segmentlängen

[Messreihe f6c13ddd](https://github.com/Nibbels/Repetier-Firmware/commit/f6c13ddd84c559006de71428195b226c445c3d12) und [Prüfung der Rechenzeit c293ddc8](https://github.com/Nibbels/Repetier-Firmware/commit/c293ddc868015ef35c518cfd599efbee24bdf018). RF2000 aus #2909, fester ADC, Heizbetrieb, Hostkredit 127, Advance 20 ms. Gleiche Gerade mit 3.072 X und netto 384 E, gleichmäßig aufgeteilt. Alle 14 Fälle ohne internen Stopp oder Queue-Leerlauf. Je Lauf sieben Gegenproben für den gemeinsamen Ablauf, sechs für die Terminierung und fünf für die Eingabe und Messung verworfen. Die 48er- und 96er-Spuren bei 60 stimmen bis auf die Kennung der erweiterten Messsoftware vollständig mit der vorherigen Aufnahme überein.

Je Spalte links der Versuch mit 60, rechts mit 75 mm/s Vorgabe. Die Mitte erfasst 1.536 X-Abstände. Die letzte Spalte vergleicht einen Teil des gemessenen CPU-Aufwands für die gesamte Strecke mit der rechnerischen Zeit für dieselbe Strecke bei konstanter Vorgabe.

| G1 | Länge in mm | Aus Sollperioden in der Mitte in mm/s | Gemessene Mitte in mm/s | Gesamte Fahrt in mm/s | Teilaufwand / Konstantfahrt |
|---:|---:|---:|---:|---:|---:|
| 12 | 1,6800 | 59,94 / 74,95 | 42,59 / 51,07 | 39,17 / 44,97 | 84,20 / 110,96 % |
| 24 | 0,8400 | 59,41 / 72,66 | 42,23 / 49,57 | 38,66 / 43,44 | 94,11 / 120,54 % |
| 32 | 0,6300 | 59,26 / 73,21 | 42,12 / 49,78 | 37,90 / 42,65 | 98,66 / 126,41 % |
| 48 | 0,4200 | 59,97 / 74,95 | 42,38 / 50,49 | 37,15 / 41,81 | 109,41 / 139,55 % |
| 64 | 0,3150 | 59,97 / 74,95 | 42,17 / 50,15 | 36,58 / 41,19 | 119,82 / 152,83 % |
| 96 | 0,2100 | 52,29 / 51,76 | 37,79 / 37,60 | 30,71 / 30,67 | 147,92 / 186,94 % |
| 128 | 0,1575 | 36,57 / 36,29 | 28,90 / 28,56 | 25,94 / 26,93 | 179,74 / 225,79 % |

Gezählt werden alle G1-Ausführungen ohne Unterbrechungen, die 3.072 Timer1-Aufrufe mit Schritt ohne Verschachtelungen sowie die tatsächlichen Timer0-E-Dienste. Beispiel 96 bei 60. G1 benötigt 3.194.497 Takte und beide Schrittdienste zusammen 4.757.866. Zusammen 7.952.363 gegenüber rund 5.376.033 bei rechnerischer Konstantfahrt. Kommunikation, übrige IRQs, Aktivierung und weitere Dienste fehlen in der Summe. Die gemessene Arbeit umfasst Anfahren und Abbremsen. Die Referenz lässt beides aus. Ein Verhältnis über 100 % ist daher weder eine CPU-Auslastung über 100 % noch ein Beweis für die erreichbare Dauergeschwindigkeit.

**Zwei getrennte Engpässe.** Bei zwölf Segmenten ist vor dem mittleren Fenster bereits alles vorbereitet. Bei 60 entfallen dort 1.084.692 Takte auf die Zeit bis zur Zählerprobe und nur 10.108 auf die nachträgliche Begrenzung der Termine. Bei 64 G1 und 60 genügen die 196,72 ACK/s für den nominellen Bedarf von 190,48. Der Schrittzeitpunkt bleibt trotzdem deutlich hinter der Sollperiode. Bei 96 und 128 sinkt zusätzlich die geplante Geschwindigkeit. Eine höhere Vorgabe beseitigt diese Begrenzung nicht. Die gleichen Punkte länger zusammenzufassen würde allein nicht ausreichen. Die Messung rechtfertigt keine Änderung realer G-Code-Geometrie.

**Abnahme für den nächsten Versuch.** Den Zeitverlust bis zur Zählerprobe und die Arbeit für G1 getrennt reduzieren. Den 12er als Kontrolle für die Schrittfolge und den 96er für Schrittfolge plus Nachschub verwenden. Den 128er und beide Vorgaben gegenprüfen. Kein pauschaler Abzug vom Termin wegen des 3.000-Takte-Gegenfalls. Bei jedem geänderten Programm auch die ursprünglichen RX-Phasen, E- und Z-Zustände, Ausgänge und Stack prüfen. Kein Merkmal abgeschaltet.

**Wiederholung.** Messaufbau wie beim Advance-Vergleich. Bei c293ddc8 mit dem erweiterten `g1_rx_credit_check.py` die sieben Werte für N, beide Vorgaben und Advance on verwenden. Der Eingabe-Selbsttest prüft 28 Varianten. In der ersten Auswertung war eine zweite Prüfung auf 48 und 96 beschränkt. Nach Angleichung der erlaubten Anzahlen wurden die unveränderten Rohspuren aller sieben 60er-Fälle erneut gelesen und die Berichte verglichen. Anschließend alle sieben 75er-Fälle frisch erfasst. `g1_rx_advance_cost.py --count N --on DATEI --charge` prüft die exklusive G1-Arbeit unabhängig über sämtliche äußeren IRQ-Intervalle. Fünf lokale Veränderungen von IRQ-Ende, Verschachtelung, Eigenzeit, Zeilennummer und Befehlsbeginn am 96er bei 60 verworfen. Die bisherigen Kostenberichte des RF2000 für sechs, 48 und 96 G1 sind bytegleich.

## Erneute Nutzung der Schrittperiode auf #290

**Frage.** Spart das Merken der bereits bestätigten Schrittperiode im Timer1 genug Arbeit, um den realen Nachschub oder die Schrittfolge zu verbessern? Die 12er-Fahrt trennt den Zeitverlust bis zur Zählerprobe von der G1-Vorbereitung. Der 96er prüft beide Effekte, der 128er den knappen Nachschub. Gleiche Programmeingaben, feste ADC-Werte, Advance 20 ms, 60 und 75 mm/s. Bei der RX-Last besonders die früheren Fehlerfälle und knappsten Zeitlagen prüfen. Für die Übernahme müssen die E-, Z-, Brems-, Timer-, Überlauf- und Stackbedingungen erhalten bleiben.

[Entwurf #290](https://github.com/Nibbels/Repetier-Firmware/pull/290) auf 451e224c. [d12cc0c0](https://github.com/Nibbels/Repetier-Firmware/commit/d12cc0c08d5724b3677adc780e53f07a34494b72) verwendet das bisherige Zustandsbyte der Bremsrampe für drei disjunkte Fälle. Die Abkürzung setzt eine erfolgreiche vollständige Wiederverwendung bei Energie höchstens gleich der reservierten Ausstiegsenergie voraus. Eine sinkende Reststrecke kann diese Bedingung nicht verletzen. Im Inneren der regulären Bremsrampe liegt der Deckel bei positiver Reststrecke über der Ausstiegsenergie. Jede Neuberechnung verwirft die alte Bestätigung. Neue Aktivierung, Repeat und Wiederanlauf setzen den Zustand zurück. Die aktuelle Skala und die Bremsanforderung werden auch bei bestätigter Periode abgefragt. Advance wird vor der Entscheidung aktualisiert.

[693fbd4a](https://github.com/Nibbels/Repetier-Firmware/commit/693fbd4a1eb3b3f17ac3d5474ecabe8930342262) ergänzt den unabhängigen Rampenvergleich. Main und Versuch bestehen 23 Pfade, 26.052 Schritte, 61 Übergänge und neun Wiederanläufe. Bei 9.142 ist nach der stabilen Phase der Wechsel auf Skala 1.034 zu beachten. Ein weiterer Fall hält die Wurzel auf 1.000, während die Energie von 1.001.280 über 1.000.440 auf 1.000.000 fällt. Lokale Gegenproben für Skala, Bremsung, exakte Energie, unzureichende Ausstiegsreserve, Neuberechnung und Initialisierung verworfen. Die vorherige Prüfung übersah die ausgelassene Bremsprüfung und die ungenaue Energieprüfung.

Lokaler AVR-Bau bb214c91b62492a408557eb0c66f26629c4a7cd5, Repetier-Teilbaum 22fdf1cb5c082b9042cf2db0d98429421b867354, ZIP-SHA-256 9317ecfa09921e6d02e0697e00c687c35365fd8a194ba08853259e4dc4468e85. Auf allen vier Boards +66 Bytes Flash und unverändertes globales SRAM. Die ersten zehn Quell- und Hostprüfungen einschließlich der neuen Rampenprüfung bestehen. [Messzweig a9954720](https://github.com/Nibbels/Repetier-Firmware/commit/a9954720c0ff58d9f2983e298e7e0f17f07ff28f). PR-Testmerge d0c32793471d2a6393b3570d657b9ae65271dae9. [Canonical #2913](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49639309848) und [Native #1349](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49639309648) gestartet, [Simulation #1869](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49639309667) grün. Keine Übernahme auf Main.

### Preis pro Wiederverwendung und Häufigkeit

[Prüfer cab2da7c](https://github.com/Nibbels/Repetier-Firmware/tree/cab2da7c4c8b40bc6fef1759efc3ff09ce12b98f/tools/task0032). `g1_rx_plateau_cost.py` mit #2912 und dem oben genannten lokalen ZIP vergleicht pro Board zehn Pfade beider Fassungen. Die Instruktionen sind an die gelinkten Bytes und die jeweilige Prüfsumme gebunden. Gezählt wird ab Rückkehr von updateAdvanceSteps bis vor das Schreiben von queuedRate. Gesunder XY-Schritt ohne Unterbrechung, positive Rate. Die beiden Werte stehen für innerhalb und außerhalb des Bremshorizonts.

| Fall | #2912 in Takten | #290 lokal in Takten |
|---|---:|---:|
| Erstes erfolgreiches Wiederverwenden bis zur Ausstiegsenergie | 181 / 160 | 206 / 184 |
| Weitere Wiederverwendung nach Bestätigung | 181 / 160 | 84 / 84 |
| Oberhalb der Ausstiegsenergie, nur außerhalb | 160 | 182 |
| Ungleiche Rate, nur bis zum Bremsaufruf in der Neuberechnung | 81 | 88 |

Eine weitere erfolgreiche Wiederverwendung amortisiert den ersten Treffer in diesem Ausschnitt. Bei einem Wechsel der Skala nach Bestätigung sinkt der Aufwand bis vor das Schreiben der Skala von 148 / 127 auf 93 / 93. Keine Schätzung der Gesamtersparnis aus diesen Differenzen. Die bedingte Obergrenze des vollständigen Timer1-Eigenaufwands bei Gruppengröße eins steigt auf allen vier Boards um sieben Takte auf 12.982 / 13.304 / 13.304 / 12.934. Die getrennte obere Schranke für den gesperrten Aufnahmepfad bleibt 1.765 / 1.767 / 1.767 / 1.751. Stackdiagnose Vordergrund 1.672 / 1.686 / 1.686 / 1.684 Bytes, Timer1 103 und größte geschachtelte PWM 40 / 41 / 41 / 41. Bedingter Rest 786 / 639 / 619 / 773 unverändert. Reihenfolge RF1000, RF2000, RF2000v2, RF2000-X44.

**Messung mit Advance und Kredit 127.** `g1_rx_plateau_steps.py` klassifiziert die vollständige Fahrt aus der bereits geprüften .z-Spur und dem gleichnamigen .charge-Bericht. Beide Auswertungen müssen die gleiche Timer1-Eigenzeit ergeben. Als Folge zählen veröffentlichungsfreie innere Schritte nach der ersten Bestätigung innerhalb derselben Generation und Reserve. Die Zuordnung ist aus der Spur hergeleitet. Die Referenz besitzt kein solches Zustandsbit. Alle übrigen inneren Schritte dieser vier Paare sind Ersttreffer oder Neuberechnungen. Segmentgrenzen zählen in der Eigenzeit mit.

| Board und Soll in mm/s | G1 | Folge vorher → nachher | Neuberechnungen vorher → nachher | Änderung Timer1 in Takten | Mitte vorher → nachher in mm/s | Gesamt vorher → nachher in mm/s |
|---|---:|---:|---:|---:|---:|---:|
| RF2000 60 | 48 | 2.598 → 2.598 | 381 → 381 | −245.557 | 42,38 → 42,43 | 37,15 → 37,13 |
| RF2000 60 | 96 | 2.175 → 2.216 | 725 → 684 | −245.561 | 37,79 → 41,02 | 30,71 → 32,44 |
| RF2000v2 60 | 96 | 1.975 → 1.643 | 932 → 1.275 | +109.086 | 38,74 → 37,20 | 32,06 → 32,16 |
| RF2000 75 | 128 | 1.637 → 1.859 | 1.230 → 996 | −326.464 | 28,56 → 27,38 | 26,93 → 26,56 |

**Gegenfälle.** Beim 48er erfolgt der Wechsel 9.142 auf 9.116 in G1 43 am Ereignis 2.711 statt 2.712. Beim 96er des RF2000 verkürzen sich die Sollperioden in der Mitte in Summe um 344.732 Takte. Bis zur Zählerprobe fallen 3.120 Takte mehr an. Beim v2 kosten allein die Aufrufe mit Neuberechnung 690.871 Takte mehr. In vier der 1.488 inneren Abstände seines Mittelfensters würde selbst ein pauschaler Vorlauf um acht Takte den 3.000er-Zweig wechseln. Kein Abzug am Termin.

Im 128er bei 75 wechselt die Obergrenze von G1 57 auf 58 von 11.428 auf 4.000 statt von 5.525 auf 5.124. Der Vorhalt sinkt bei Schritt 1.368 von elf auf zehn, der offene Saldo dabei von −1 auf −2. Ein Rückpuls folgt in Takt 6.480.717 im ersten Schritt des nächsten Segments. Die sieben weiteren Rückpulse liegen wie in der Referenz im letzten Segment. 392 vor und acht zurück statt 391 und sieben, netto jeweils 384, am Schluss Saldo und Vorhalt null. Diese Phasenänderung muss im Vergleich erhalten bleiben. Die genaue Ursache des Deckels, weitere Startzeiten und die Übernahme sind offen.

### 11 ms nach G1 49 und die neue Obergrenze

[Beobachter und Hostversuche c0836991](https://github.com/Nibbels/Repetier-Firmware/tree/c08369913738522048c5789feea7728f57a76b1e/tools/task0032). Sechs Wiederholungen mit passivem Auslesen der Nachschubschätzung stimmen bytegleich mit den geprüften Kreditfahrten überein. Alle Abstände beziehen sich auf die Aufnahme in der Firmware, einschließlich anderer Arbeit. Aus ihnen lässt sich keine reine Hostlatenz bestimmen. In der Mitte ist der Verlust gegenüber 1.536-mal der kürzesten Periode aufgeteilt. Die erste Komponente folgt allein aus der jeweiligen Höchstrate des Segments. Der Rest enthält zum Beispiel die Rampe. Die spätere Zeit bis zur tatsächlichen Schrittflanke ist in beiden Komponenten ausgeklammert.

| Board und Soll in mm/s | G1 | Abstände über 8 ms vorher → nachher | Takte durch Obergrenzen | Weitere Takte der Sollperioden |
|---|---:|---:|---:|---:|
| RF2000 60 | 96 | 15 → 15 | 305.466 → 46.272 | 89.514 → 3.976 |
| RF2000v2 60 | 96 | 14 → 12 | 115.776 → 247.161 | 181.114 → 213.320 |
| RF2000 75 | 128 | 10 → 6 | 1.674.992 → 2.156.657 | 616.976 → 458.390 |

**Ursache auf der gemessenen Spur.** In der Vorbereitung von G1 49 liegt der letzte Zeitstempel bei 203 ms. Sieben Abstände mit zusammen 168 X-Schritten und 42 ms sind bereits erfasst, die Schätzung steht bei 6.262. Bei G1 50 liegt der Stempel bei 214 ms. Die Differenz von 11 ms hat den Zähler auf eins gesetzt und den Schätzwert verworfen. Bei 15 bis 17 belegten Plätzen greift für G1 50 bis 57 die volle Vorgabe von 11.428 Schritten/s. G1 58 verwendet die neue Schätzung aus 192 Schritten und 48 ms, also genau 4.000. Die alte Firmware hat dort bereits eine gültige Schätzung und gleicht 5.525 um ein Viertel in Richtung 3.918 an. So ergibt sich die Begrenzung auf 5.124. Der Reset ist in beiden Fassungen gleich implementiert. Die veränderte Rechenzeit verschiebt die Eingangsbedingungen. Bei der neuen Fahrt gibt es insgesamt weniger Resets und dennoch größere Verluste.

**Zwei Hostversuche, beide verworfen.** Nur beim letzten von acht Messabständen, bestehender Schätzung, gleicher Achse, kurzer Bewegung, weniger als 32 belegten Plätzen bei Kapazität 40 und höchstens 16 ms. A rechnet den verspäteten Abstand in den gerade vollständigen Messwert ein. B verwirft den Abstand und behält nur die bisherige Rate für den Neustart des Fensters. In beiden Fällen bleibt die Prüfung vor der Bewegungsplanung bei 8 ms. Auf die eine Beobachtung bei G1 49 angewendet ergäbe A rechnerisch 5.602 und B 6.262. Dies sind keine gemessenen neuen AVR-Verläufe.

Alle 468 bisherigen Hostvergleiche ergeben unter A und B unveränderte Kennzahlen. Deshalb zusätzlich je 192 Geraden mit 1.000 Befehlen, 24 X und 3 E bei 75 oder 16 X und 2 E bei 60, Advance 20 ms, Kapazität 40. 3.500, 4.750 oder 6.000 µs Abstand, alle 25 bis 32 Befehle insgesamt 9, 11, 16 oder 17 ms. Die 32-X-Variante hätte mit 1.000 Befehlen die 170-mm-X-Grenze der Testmaschine überschritten. Der Positionsvergleich blieb unverändert. Von den 192 Paaren treffen jeweils 18 die geänderte Bedingung, die übrigen 174 stimmen vollständig überein. Angegeben sind die Folgen in diesen 18 Fällen.

| Variante | Kürzer / länger bis zum letzten Segmentende | Zeitänderung | Mehr Geschwindigkeitstäler | Mehr Rückpulse |
|---|---:|---:|---:|---:|
| A | 0 / 18 | +0,268 bis +1,042 % | 13 | 4 |
| B | 10 / 8 | −0,672 bis +0,697 % | 15 | 6 |

Bei 16 X, 3.500 µs und jedem 32. Befehl nach 16 ms steigen fünf Rückpulse auf zehn bzw. elf. Keine zusätzlichen Stopps oder Leerlaufereignisse. Endpunkte und Nettoschritte bleiben gleich. Die 8-ms-Regel bleibt bestehen. Für weitere Versuche dieses Gegenbeispiel und die 128er-Fahrt beibehalten.

**Reproduktion.** `g1_rx_supply.py` mit gebundenem Messwerk, ZIP, entpackter Evidenz, .z und deren SHA-256. Für die ältere 96er-v2-Referenz ist der ursprüngliche Produzent `g1_rx_credit.py` aus [725bc573](https://github.com/Nibbels/Repetier-Firmware/commit/725bc57370406795ca724e57d12c4c60a1a3595c) mit SHA-256 d8f1dac1adfe3ba304f5374866ced5d78addc935061adb7143409b538fc29111 neben dem Beobachter erforderlich. Der neue Produzent wurde bei dieser Altspur vom Identitätsvergleich abgewiesen. Die fünf übrigen Fahrten verwenden 0c2a7a314a4fe7f75dd23fd8856748cd866f525d529837221abe1039f4366aac. Für die Hostfälle den bestehenden Ablauf `refill_compare/run.py` auf der eingefrorenen #288-Quelle und dann `late_window.py` im Ergebnisverzeichnis ausführen. Die Datei MotionPlanner.cpp stimmt mit #290 überein. Die Hostprüfung verwendet den dort eingefrorenen Schrittausführer. SHA-256 der 192 Eingaben 37d5d802f6d2e11c269b76fd6b510b119f250809bb34e0d7cd1429bc8f1e6866. Beide Einzelversuche und die zusammengeführte Wiederholung liefern bytegleiche Ergebniszeilen.

### Gleiche Eingabe bei sechs Startzeiten

Alle Werte zunächst aus den gelinkten AVR-Aufnahmen oben. Unveränderter Funktionsumfang. 127 Bytes Hostkredit, höchstens 127 pro Besuch, 255 nutzbare Ringplätze, Heizung, Advance 20 ms, Ziel netto 384 E auf 3.072 X.

**17 Paare ohne zusätzlichen Startversatz.** Alle 14 Längen- und Tempokombinationen auf dem RF2000 sowie 96 bei 60 auf den drei übrigen Boards. Gleiche Eingaben und 18 verworfene Gegenproben pro Aufnahme. Bei 12, 24, 32, 48 und 64 Befehlen sinkt die Timer1-Eigenzeit je Fahrt um 207.623 bis 248.647 Takte. Das Tempo über die ganze Strecke ändert sich um −0,049 bis +0,063 mm/s, in der Mitte um −0,061 bis +0,088. Beim 12er mit 60 sinkt die Eigenzeit um 230.102, die Zeit bis zur Zählerprobe in der Mitte aber nur um 1.805 Takte. Die Abkürzung liegt nach dieser Probe. Beim RF1000 steigt die 96er-Gesamtgeschwindigkeit bei 60 von 31,33 auf 32,75, beim X44 von 30,85 auf 33,08. Beim RF2000 mit 96 und 75 von 30,67 auf 31,21 und mit 128 und 60 von 25,94 auf 27,01.

**18 Paare einschließlich dreier aus der ersten Reihe.** Versätze 0, 320, 2.048, 8.000, 12.000 und 16.000 CPU-Takte gegenüber 65.536 beim Start. Gleiche aufgeteilte X/E-Gerade pro Paar, kein innerer Stopp oder Leerlauf, kein Restvorhalt oder offener E-Saldo. Alle 36 Aufnahmen einschließlich der 648 Gegenproben geprüft. Die Angaben sind Differenzen in mm/s, arithmetisch über dieselben sechs Versätze gemittelt. Keine Häufigkeitsverteilung realer Drucke.

| Board, Soll, G1 | Gesamt schneller | Ø Änderung gesamt | Kleinste bis größte Änderung gesamt | Mitte schneller | Ø Änderung Mitte | Zusätzlicher Rückpuls |
|---|---:|---:|---:|---:|---:|---:|
| RF2000 60 / 96 | 6/6 | +1,512 | +0,500 bis +1,945 | 5/6 | +1,682 | 0/6 |
| RF2000v2 60 / 96 | 6/6 | +1,578 | +0,095 bis +2,454 | 4/6 | −0,122 | 0/6 |
| RF2000 75 / 128 | 5/6 | +0,716 | −0,373 bis +1,272 | 1/6 | −1,098 | 3/6 |

Bei den Versätzen 0, 320 und 2.048 ist der zusätzliche Rückpuls jeweils der 184. physische E-Puls. Er liegt im ersten Schritt von G1 58, bei X-Schritt 1.369 und 4.000 Schritten/s. Bei 320 liegt die Mitte bei 27,37 statt 30,42 mm/s, bei 2.048 bei 27,37 statt 30,46. Mit 8.000 steigt sie auf 28,66 statt 26,99. Die 96er nehmen 0,478 bzw. 9,212 zusätzliche G1/s bis zur letzten Bestätigung an, das 128er-Mittel steigt um 11,551. Das reicht weiterhin nicht für die nominellen Vorgaben.

**Empfang.** Alle 40 [früheren Startphasen](#empfangsprüfung-auf-289) mit B64, Advance und 20.000 Kommentarbytes/s im Lastfenster geprüft. Alle 10.108 Bytes je Fahrt, positive innere Übergänge, kein Leerlauf, 3.072 X, netto 384 E. Eine TX-Reihenfolge je Aufnahme. 800 gezielt fehlerhafte Übergänge verworfen. Die Zeile nennt jeweils zuerst die Referenz und dann den Entwurf.

| RF2000 | Kleinster Abstand zum dritten Zeichen in Takten | Versatz des Minimums im Entwurf | Maximale Belegung | Versatz des Maximums im Entwurf |
|---|---:|---:|---:|---:|
| 60 mit ADC-Rampe | 156 → 179 | 800 | 104 → 95 | 15.920 |
| 75 mit festem ADC | 199 → 235 | 12.000 | 149 → 160 | 16.640 |

**Wiederholung.** Für den Kreditvergleich `g1_rx_credit_check.py` mit den oben festgelegten Bindungen, `--offset` je Versatz, `--finish 940 --guard 160 --advance on`. Für die 40 Empfangsprüfungen [a9954720](https://github.com/Nibbels/Repetier-Firmware/commit/a9954720c0ff58d9f2983e298e7e0f17f07ff28f) mit `g1_rx_ring.py bind plateau fixed 64 --extended-offsets` und `g1_rx_ring.py bind plateau ramp 64`. Jeweils `run plateau PROFIL 64 on TEMPO VERSATZ` und `g1_rx_continuity.py` auf den geprüften Aufnahmen. Alle 20 Startversätze aus dem erweiterten Messwerk. Keine Aussage über beliebige Phasen oder Dauerlast.

### Exakte CI-Eingaben und Laufzeit auf #290

**#2913 abgebrochen, #1349 und #1869 grün.** Die drei PR-Läufe sind [oben verlinkt](#erneute-nutzung-der-schrittperiode-auf-290). Kopf 693fbd4a1eb3b3f17ac3d5474ecabe8930342262, Testmerge d0c32793471d2a6393b3570d657b9ae65271dae9. Canonical-Job 152881538795 von 20:25:47 bis 21:27:06 UTC, also 61:19 bei 60 Minuten Joblimit. GitHub meldet für alle 14 Schritte einschließlich Upload Erfolg, für Job und Lauf aber cancelled. Daher kein qualifizierter PR-Stand. Unabhängig davon ist das Archiv vollständig und als Versuchsgrundlage verwendbar.

| Lauf | Artefakt | Bytes | SHA-256 |
|---|---:|---:|---|
| #2913 | 16931952738 | 87.257.618 | e8c7656184bd803b5251983ee5704b4b8ea49f931e200daebd09f767b061bc3f |
| #1349 | 16932377528 | 31.287.094 | 6f3922bdcdf305944a37264dd06b1f85a6d8eb86c70223e4aa911836b3c9bf63 |

Gegenüber dem lokalen Bau gleiche 16 Programmdateien und identische gelinkte Textabschnitte, ELF abweichend. Alle vier ELF-Hashes und je 484 negative Textprüfungen kontrolliert. Native bindet das genaue Canonical-Archiv mit aufgelösten Unterschieden auf allen Boards und sechs Gegenproben. Advance-Bericht 704.427.687 Bytes, vollständig bis Prüfende gelesen, SHA-256 5c9f96163fb2d14a36ef27e86a4533166882b812bf0f90e95003bff77aa2d491. 16 Planner/E-Fälle und acht RX-Fälle. Für X44 ASCII in beiden Ereignisreihenfolgen null Leseabschlüsse im ersten TX-Fenster und sechs beim verschobenen Befehlsblock. Überkredit erreicht jeweils den Terminalzustand einschließlich der zwei v2-Reihenfolgen. [Zusatzlauf #11](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49651965489) auf [5da1d6a0](https://github.com/Nibbels/Repetier-Firmware/commit/5da1d6a0e2307f8d35a31c9bb7b84d5d77da81ab) benötigt genau das #2913-ZIP. [Transfer 49652257038](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49652257038), Job 152927956387, Nextcloud `Repetier-Firmware-Archive/new-evidence/Task0032/pr290-2913-d0c32793-artifact-16931952738.zip`. Größe und SHA-256 beim Rücklesen gleich.

**Erneute Qualifikation.** [c175da9a](https://github.com/Nibbels/Repetier-Firmware/commit/c175da9afe89b407e554e5f817f502941eb4797f) erhöht ausschließlich die CI-Zeitbudgets um 15 Minuten. Canonical 75 Minuten, native Wartezeit 85 Minuten, nativer Job 95 Minuten. Vergleiche, Fehlerbedingungen und AVR-Zeitvorgaben bleiben unverändert. PR-Testmerge f8446f5302499b4259697371e7ce5cf8a2bd45fd gegen 0e915822. Gegenüber d0c32793 nur die beiden Workflows und zwei Akten geändert. [Canonical #2914](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49651926187), [Native #1350](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49651926162), [Simulation #1870](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49651926137). Erst nach erneutem Bildvergleich für die Auswertung von #11 verwenden.

**PR-Testmerge f8446f53 bestanden.** Alle drei genannten Läufe grün. #2914 Artefakt 16936266202, 87.257.157 Bytes, SHA-256 bf72269521dc2f3d12d6d0e607936dbe66a7d928cf4fe796e1b34ac989d3cfc7. #1350 Artefakt 16936796046, 31.286.848 Bytes, SHA-256 cbffae33f6cdd2431a6a9c9d04cd9ca5b29f98e1179a232a20ac4d44784ede52. Gegenüber #2913 alle vier ELF und 16 weiteren Abbilddateien bytegleich, gegenüber #1349 vier native ELF und acht weitere Abbilddateien bytegleich. Auch die Recovery-Texte stimmen überein. Paarbindung und sechs Gegenproben geprüft. Vollständiger Advance-Bericht 704.427.687 Bytes, SHA-256 5b754fe6fbdd455ec7b2bb8e3a07788d13100c6bafc4abd9e0810c32ba9af3c5. Die vier Boards, beide X44-ASCII-Reihenfolgen mit 0 und 6 Überlappungen und der Überkredit sind wie auf #2913 bestätigt. Damit bezieht sich #11 auf genau dieselben Programme. Das archivierte #2913-ZIP bleibt die Eingabe dieser Prüfung. Kein Main-Push mit #290.

### Empfang und Abschaltung auf #290

**[Zusatzlauf #11](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49651965489) bleibt rot.** 14 von 15 Jobs grün. Im achten Stillstandsfall setzt der Test ein bereits gesetztes Timer5-Vergleichsflag voraus. Die Aufnahme des fehlgeschlagenen Jobs 152926924024 blieb vollständig. Alle 14 Teilarchive anhand der GitHub-SHA-256 und aller erwarteten Dateinamen geprüft. Keine fehlenden Fälle. Testmerge d0c32793 und gelinkte Bilder aus dem oben archivierten #2913. Nachbau mit [5da1d6a0](https://github.com/Nibbels/Repetier-Firmware/commit/5da1d6a0e2307f8d35a31c9bb7b84d5d77da81ab) einschließlich der dort festgelegten Quellen, Bindung und Teilung. Das Ergebnis ist eine Prüfung dieser definierten Lastfälle im Modell.

**108/108 reguläre Fahrten.** Mit `g1_rx_delivery.py` und `--plateau` geprüft. Kein beobachteter RX-Verlust oder Fortschrittsfehler. 274.984 innere Timer-Arme bilanziert. 748 reguläre und 648 zeitliche Gegenproben abgewiesen. Reserve wie [auf #289](#zusammengeführte-lastfälle-auf-289), ab Ende der UDR-Lesung bis zum zweiten folgenden Zeichenabschluss. Maxima über die jeweilige Teilmenge, keine allgemeine Stack- oder Dauerlastaussage.

| Board | Fahrten | Kleinste Reserve #289 → #290 in CPU-Takten | Größter Rückstand ab UDR in Bytes auf #290 | Beobachteter Stack in Bytes auf #290 |
|---|---:|---:|---:|---:|
| RF1000 | 14 | 432 → 350 | 126 | 425 |
| RF2000 | 66 | 183 → 238 | 145 | 457 |
| RF2000v2 | 14 | 462 → 258 | 126 | 437 |
| RF2000-X44 | 14 | 259 → 433 | 126 | 432 |

Minimum beim RF2000 bei 39 ohne Advance. Die Einzelfälle bei 60 und 75 mit Advance ergeben 338 und 275 Takte bei 74 und 145 Byte Rückstand. Die 40 gesonderten Phasen oben bleiben eine eigene Stichprobe. Sie liefern kleinere Minima. Den 127er-Kredit und das Leselimit unverändert lassen.

**Stillstand.** Sieben Fälle mit gesetztem Flag, je sieben reguläre und fünf zusätzliche Manipulationen erkannt, alter RF1000-Präfix geprüft. 796 bis 519.885 Takte vom Beginn des OCR5A-Vergleichs bis zum Abfall des Heizpins. Beim X44 mit 75 ist die Lage anders als bei X44 mit 150 aus #8. Genau ein laufender PWM-Interrupt. OCR5A und TCNT5 jeweils 18.864. Der geprüfte AVR-Code liest ab 0x24d60. Zählerprobe bei 4.829.357. Das Modell erreicht den Vergleich bei 4.829.184 und setzt OCF5A erst an der nächsten Timerflanke bei 4.829.440. PB4 fällt bei 4.829.388, also 204 Takte nach Erreichen der Gleichheit und 52 vor der Flagsetzung. Fehlerzustand gesetzt, Heizanforderung null, Aufzeichnung bis 4.829.398. Die Timer3-Freigabe ist zu diesem Zeitpunkt noch gültig.

[Separater Prüfer bcbb0f51](https://github.com/Nibbels/Repetier-Firmware/commit/bcbb0f51d4cbb5635814aec497e1846a33a884ee) reproduziert die Originalspur aus Artefakt 16931668475, prüft die konkrete Lesefolge sowie die nächste modellierte Timerflanke und weist 17 Manipulationen ab. Der alte #8-Bericht bleibt bytegleich. Bei 640 Takten späterem Start fällt PB4 717 Takte nach Vergleichsbeginn. Unveränderter Flagtest und sieben Gegenproben bestanden. [Zusatzlauf #12](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49654910627) auf [8534542a](https://github.com/Nibbels/Repetier-Firmware/commit/8534542ab85f2f29cd377807a6953b97c3072203) grün. Artefakt 16932708305, SHA-256 dbef52c2fadd76300fb009068288af8dbabfe130894c92289c816e6240d44eb5. Beide komprimierten Aufnahmen und der vollständige Bericht stimmen bytegenau mit der lokalen Wiederholung überein.

**16 gemischte E-Folgen.** Job 152938562986 grün. Artefakt 16934446856, SHA-256 fb6f467b0728776af0be1d14bfd270ddb044334a1d9acb37a77ddfaef63edd71. Alle 16 Aufnahmeprüfsummen passen zum Sammelbericht. Je 128 G1, 2.304 Bytes, 128 ACK, 40 belegte Plätze in der Spitze, 1.456 X-Schritte einschließlich Vorlauf, netto 288 E, am Ende weder Vorhalt noch offener Saldo. 384 Gegenproben abgewiesen. Kleinster beobachteter Abstand zwischen E-Anstiegen 2.553 Takte.

[Vorhaltprüfung 44268cd4](https://github.com/Nibbels/Repetier-Firmware/commit/44268cd4d37bf39cc5d264bb01857d810b89f154). 178.386 innere Zielwerte mit Advance entsprechen der Intervallrechnung, 110.934 weitere ohne Advance sind null. In den regulären Fällen sind 118.376 Schritte mit gleicher Rate und unverändertem Vorhalt. In den gemischten Folgen sind es 6.564, dazu genau vier Änderungen. Auf allen vier Boards beim ersten Schritt von G1 114 bei gleichmäßigem Nachschub, Rate 1.493, Verstärkung 163. Der Vorhalt wechselt bei zwischenzeitlichem Saldo +1 von 4 auf 3. Der Saldo vor und nach dem Timer1-Aufruf ist jeweils null. Das Auslassen der Aktualisierung ließe einen offenen Schritt zurück. Die beiden zusätzlichen Fälle bei gruppiertem Nachschub aus #8 treten hier nicht auf.

**Entscheidung.** #290 bleibt Entwurf. Bei 128 G1 mit 75 spart der Versuch im Mittel über sechs Starts vom ersten aktiven Segment bis zum Ende 20,66 ms. Von X-Flanke 769 bis 2.305 kostet er 13,23 ms zusätzlich. Bei 0, 320 und 2.048 Takten Versatz liegt zwischen dem zusätzlichen E-Rückpuls und dem folgenden Vorwärtspuls ein Abstand von 115.776 bis 116.020 Takten, also 7,236 bis 7,251 ms, mit 25 X-Flanken. Die Nettomenge stimmt. Der Gewinn am Ende rechtfertigt keine neue Richtungsumkehr mitten in der Geraden. Keine Änderung an Advance, Nachschubgrenze, Timer1 oder Ausstattungsumfang auf Main. Nächster unabhängiger Versuch auf #289 ist die gemeinsame Berechnung zweier identischer Geschwindigkeitsgrenzen im Planer.

### Gleiche Grenzwerte am Übergang

**Frage.** Können beide Segmente nach sämtlichen Richtungs- und Sprungprüfungen denselben ganzzahligen Grenzwert verwenden? [Versuch cb48ed4a](https://github.com/Nibbels/Repetier-Firmware/commit/cb48ed4a31cbc64dccffa85e805d37fedd3c4d74) auf a8522d42, ohne #290. Grundlage ist der [gemessene Aufwand zweier Begrenzungen auf #289](https://github.com/Nibbels/Repetier-Firmware/tree/d71580fda72a92707b67e26142ca40a2a275b3b7/tools/task0032/junction_equal). Erforderlich sind identische Höchstrate M, bitgleicher Kehrwert I, gleiche Primärbeschleunigung und gleiche Länge in Primärschritten. Unveränderte Prüfung der Sprünge für XY, Z und E vor der Begrenzung. Keine Änderung am Ausführer, an der 8-ms-Regel oder am Vorhalt. Maßstab sind beide veröffentlichten Raten gegen die unabhängige Referenz und anschließend die tatsächlichen Zeiten, Rückpulse und Empfangsreserven im gelinkten Programm.

**Warum kein gemeinsamer gerundeter Geschwindigkeitswert gesucht werden muss.** Beide Seiten verwenden dieselbe monotone Abbildung Q. Wenn die angeforderte Rate bereits zulässig ist, bleibt sie bestehen. Im begrenzten Fall ist die abgerundete ganzzahlige Wurzel r kleiner als die angeforderte Rate. Für 1 ≤ r < M ≤ 31.250 und 2⁻¹²⁶ ≤ I < 2¹¹¹ liegt x = (r + ½)/(M·I) im normalisierten Bereich. Das gilt auch für die Produkte mit I und dann M. Einschließlich der Rundung von x verschieben drei binary32-Rundungen mit je weniger als 2⁻²² relativem Fehler das Ergebnis um weniger als 0,023. Daher ergibt sich Q(x) = r. Wegen Q(x) < Q(join) liegt x unter der Vorgabe. Die größte zulässige darstellbare Geschwindigkeit hat folglich ebenfalls die Rate r. Die zweite identische Begrenzung lässt sie stehen. Nur die beiden Raten werden veröffentlicht. Außerhalb des überprüften Bereichs bleibt die bisherige Berechnung.

**[Regression 0550ff75](https://github.com/Nibbels/Repetier-Firmware/commit/0550ff75b2eb8045155246c44ab684a750eaab84).** 20.000 bestehende Paare, 320 Unterbrechungslagen, 1.440 gleiche Projektionen mit Richtungswechseln und fünf einzelne Grenzfälle. Eine Stufe Unterschied beim Kehrwert kann die zweite Rate ändern. Die drei bisherigen und vier neuen fehlerhaften Varianten werden erkannt. Die [gesonderte Zahlenprüfung und Messbindung](https://github.com/Nibbels/Repetier-Firmware/commit/2f52be3c7a1362df3a9667f912177757856bd935) umfasst 1.237.180 Kombinationen von Rate, Kehrwert und Rundungsnachbarn. Vier lokale Builds aus 4a82ba75700707d3d1e98e1308a43d9e37410ece mit Repetier-Baum 44ec982d1c1118740583c9126498abdbb5194d09, Archiv SHA-256 7f5369de07238629be8ba19978c3a40d5ddeaa892013b300fa4838415a86adb7. RF1000 +446, übrige Boards je +442 Byte Flash, statisches SRAM unverändert. Gekoppelte Fahrten und Qualifikation getrennt bewerten.

### Erste gekoppelte Prüfung des Planers

[Quellbindung 36370aec](https://github.com/Nibbels/Repetier-Firmware/commit/36370aec97e04d616a3a785c536e8b20ae545170). Der geänderte Planer wurde vom bisherigen Nachschubtest zunächst wie vorgesehen abgewiesen. Die Prüfung der Differenz ergibt unveränderte Geometrie, Länge, Primärachse, vMax, Ausgabereihenfolge und E-Anzahl. Die übernommene Abschätzung verwendet vMax, unabhängig von den gewählten Übergangsraten. Die beiden alten Verfahren behalten die alten Quelldateien als Voraussetzung. Alle 23 ausgewählten Hosttests in einem Lauf bestanden, darunter die 168 Eingaben mit je 21.504 Teilfenstern und Abbruchpräfixen, drei negative Nachschubprüfungen sowie der Übergangstest. Der numerische Hosttest lief zusätzlich. Die veränderte Laufzeit braucht eigene Belege.

Die bedingten Timer1-Obergrenzen aus dem gelinkten Kontrollfluss bei einem Schritt je Gruppe sind auf beiden Ständen 12.901 / 13.223 / 13.223 / 12.853 eigene Takte in der Reihenfolge RF1000 / RF2000 / RF2000v2 / X44. Keine Messung der tatsächlich verstrichenen Zeit und keine Einrechnung verschachtelter Interrupts. Die Kontextdiagnose ergibt unverändert 1.672 / 1.686 / 1.686 / 1.684 Byte, die Startdiagnose jeweils fünf Byte vor main. Kein globaler Stacknachweis.

**[Auswertung gleicher Eingaben 5c579276](https://github.com/Nibbels/Repetier-Firmware/commit/5c57927615e729987ef64e4ae9f9bdf06e2eec0d).** Auf den bereits geprüften Kreditfahrten mit fester ADC-Eingabe und Advance 20 ms. Die ersten Kostenprüfungen für verschobene Eingaben erwarteten noch Versatz null und wurden verworfen. [704e7c66](https://github.com/Nibbels/Repetier-Firmware/commit/704e7c6603eeff4f87c20c903978b88a42bbfae4) bindet den angegebenen Versatz. Unpassender Start und andere Nutzdaten werden abgewiesen. Bei RF2000, 96 G1, 60 mm/s und Versatz 320 treffen TX-Abschluss und Schreiben in Takt 2.826.880 zusammen. Beide möglichen Reihenfolgen geprüft. Die G1-Kosten sinken in beiden um 309.375 Takte, die gesamte Fahrt wird um 823.695 bzw. 823.757 Takte kürzer. Beide Ergebnisse gehören zum selben Start.

**128 G1 bei 75, sechs Starts, #289 gegen 36370aec.** Die reine G1-Arbeit sinkt um 379.063 bis 421.157 Takte, im Mittel um 401.632. Bis zur letzten Bestätigung im Mittel +27,00 G1/s. Über den ganzen Weg 26,12 → 26,78 mm/s, fünf Gewinne und ein Verlust. In der Mitte 29,01 → 28,36 mm/s, ein Gewinn und fünf Verluste. Alle sieben E-Rückpulse liegen in allen zwölf Aufnahmen bei X-Zählständen 3.055, 3.055, 3.064, 3.069, 3.071, 3.072 und 3.072. Der bei #290 beobachtete zusätzliche Richtungswechsel entfällt hier.

Die Mitte umfasst die 1.536 X-Abstände von Anstieg 769 bis 2.305. In jedem Lauf 64 aufeinanderfolgende Teilstücke zu 24 X-Schritten, Geschwindigkeit aus Weg und tatsächlicher Zeit. Das mittlere Minimum steigt von 21,24 auf 24,59 mm/s, das mittlere Maximum sinkt von 39,72 auf 35,66. Die Summe der Beträge der 63 Geschwindigkeitsänderungen sinkt bei jedem Start, im Mittel von 90,80 auf 31,38 mm/s. Das misst die Gleichmäßigkeit in diesem Raster. Keine Aussage über mechanische Schwingungen.

**Aufteilung.** Die Summe der Mindestperioden aus den jeweiligen Segmentobergrenzen wächst im Mittel um 45,743 ms. Über diese Mindestperioden hinaus benötigt die Schrittplanung 37,703 ms weniger, die Differenz von gemessenen Flankenabständen zu Sollperioden sinkt um 0,632 ms. Zusammen +7,408 ms in der Mitte bei −18,818 ms über die ganze Fahrt. Beim Start ohne Versatz mit unveränderter 8-ms-Regel gibt es auf #289 zehn Messabstände über 8 ms, im Versuch keinen. Dort bleibt der Nachschubschätzer aktiv. Die höchste Grenze über die Fahrt liegt jetzt bei 7.036 statt 11.428 Schritten/s. Immer dieselbe absolute Zeitbasis verwenden, denn das schnellste beobachtete Segment ändert sich.

### Beide 96er-Serien und die doppelte Strecke

**[20 gepaarte Starts](https://github.com/Nibbels/Repetier-Firmware/commit/d298b5e6a4a69b7023607fadfa359173bb2bed8b).** Je sechs Versätze 0 / 320 / 2.048 / 8.000 / 12.000 / 16.000 für die beiden 96er und die 128er, dazu zwei kürzere Kontrollreihen bei Versatz null. #289 gegen 36370aec, mit Advance 20 ms und identischem Drahtinhalt je Paar. Alle 20 Fensterberichte noch einmal aus den geprüften Rohspuren berechnet und bytegleich verglichen. Die zwei möglichen TX-Reihenfolgen für RF2000 bei 320 ergeben 21 Vergleiche. Untere und obere Mittelwerte je Kennzahl mit genau einer Alternative pro Start. Zwei unpassende Starts sowie sieben zusätzliche Änderungen der Serienzuordnung oder Messergebnisse wurden abgewiesen.

| 96 G1 bei 60 mm/s | RF2000 | RF2000v2 |
|---|---:|---:|
| Eigene G1-Takte im Mittel gespart | 307.403 | 334.981 |
| G1/s bis zum letzten ACK, Differenz | +4,325 bis +4,333 | +25,60 |
| Ganze Fahrt in mm/s, Mittel | 30,75 → 33,40 | 31,83 → 33,99 |
| Schnellere Gesamtfahrten | 6 von 6 | 6 von 6 |
| Mitte in mm/s, Mittel | 38,43 → 39,53 | 38,40 → 37,59 |
| Schnellere Mittelteile | 5 von 6 | 1 von 6 |

Auf dem v2 verlängert die Summe der Mindestperioden die Mitte im Mittel um 103.984 Takte. Der Rest der Sollperioden sinkt um 17.788 Takte, die Differenz zwischen Flanken und Sollperioden steigt um 5.643 Takte. Das ergibt zusammen 91.839 Takte mehr. Bei 12 und 48 G1 auf RF2000 werden 9.826 bzw. 131.761 eigene G1-Takte gespart. Die gesamte Fahrt gewinnt nur 0,046 bzw. 0,003 mm/s.

**Abweichung bei v2 und 16.000.** Der Vergleich gleicher X-Zählstände schlägt einmal an. Die letzten sieben E-Pulse sind in beiden Aufnahmen die einzigen sieben Rückpulse. Der zweite liegt auf #289 304 Takte nach X-Flanke 3.056, im Versuch 729 Takte davor. Die vier Sollperioden 3.054 bis 3.057 stimmen mit 5.504 / 5.659 / 5.828 / 6.013 überein. In allen Vergleichen endet der Versuch mit derselben X-Zuordnung wie oben beim 128er. Je 384 E netto und Vorhalt sowie Rückstand null am Ende. Keine zusätzliche E-Umkehr im Fahrinneren. Eine identische zeitliche Lage aller Impulse ist damit nicht belegt.

**[256 G1, RF2000, 75, Versatz 320](https://github.com/Nibbels/Repetier-Firmware/commit/b4936c9eda448e756cd94df20b83b8f4e3b7ec01).** Doppelte Strecke bei gleicher Segmentlänge, 6.144 X und 768 E netto, 1.740 ms Prüfzeit. Die erste Auswertung beider vollständiger Aufnahmen scheiterte am ersten 16-Bit-Umlauf von Timer5. Der Prüfer verglich den Hardwarezähler mit der ungekürzten Taktzahl geteilt durch 256. Auf den unveränderten Spuren den ursprünglichen Fehler reproduziert, Zähler modulo 65.536 und absolute Frist unabhängig nachgerechnet. Je 17 Heizdienste, kleinste verbleibende Watchdog-Reserve 1.522.575 bzw. 1.524.988 Takte. Je 18 bisherige und zehn zusätzliche Gegenproben verworfen. Kein Eingriff in den Watchdog der Firmware.

Bis zur letzten Bestätigung 172,80 → 196,46 G1/s. Über die ganze Strecke 26,05 → 25,98 mm/s, in der Mitte 25,62 → 25,15. Bei den 128 mittleren Teilstücken zu je 24 X-Schritten steigt das Minimum 13,88 → 20,43 und das Maximum fällt 43,27 → 37,50 mm/s. Summe der absoluten Geschwindigkeitsänderungen 142,55 → 76,49 mm/s. Beide ohne Leerlauf oder inneren Halt, RX-Spitze 126, Rückpulse bei X 6.127 / 6.127 / 6.136 / 6.141 / 6.143 / 6.144 / 6.144. Der einzelne lange Lauf zeigt gleichmäßigere Abschnitte und keine höhere Gesamtgeschwindigkeit.

SHA-256 der komprimierten 256er-Spuren in Tabellenrichtung #289 → Versuch, `34c8bbd36a41ca523c33aa388d1bc6918c35462df3bcafe85ef1195ba798ffc6` und `b2c9d22d2fd7bc0b5ef04d3bb122e97b0d8999e1410eaa275aad829e6a593adc`.

### Heizfreigabe im knappsten Empfangsfenster

**[Zwei wiederholte Programmläufe und Einordnung aller Phasen](https://github.com/Nibbels/Repetier-Firmware/commit/fd760e9a6c229d27c834493608512907d7546a95).** Lokale RF2000-Bilder #289 und 36370aec, je 20 gleiche Versätze bei festem ADC und bei Rampe. Sechs G1 mit Advance 20 ms, B64, 20.000 Kommentarbytes/s im Lastfenster. Auf jeder der 40 neuen Spuren alle 10.108 Bytes verarbeitet, 3.072 X, 384 E netto, positive innere Übergänge, kein Leerlauf. Je 20 veränderte Übergänge verworfen, insgesamt 800. Zehn zusätzliche Änderungen der Zuordnung zwischen Eingangsdaten und Messung verworfen. Kein allgemeiner Maximalnachweis.

| Eingabe | #289 kleinste Reserve | 36370aec kleinste Reserve | Größte Ringbelegung alt → neu | Reserve besser / gleich / schlechter |
|---|---:|---:|---:|---:|
| 75 fest | 199 bei 16.640 | 143 bei 12.000 | 149 → 152 | 9 / 2 / 9 |
| 60 Rampe | 156 bei 12.000 | 182 bei 8.000 | 104 → 103 | 11 / 0 / 9 |

Reserve in CPU-Takten vom abgeschlossenen UDR-Lesen bis zum vollständigen dritten Zeichen. Die Werte rechts von „bei“ sind Startversätze in Takten. **Gleicher Start 12.000** ergibt 273 → 143 fest und 156 → 284 Rampe. Die Differenz der beiden festen Minima beträgt 56 Takte, am gleichen Start sind es 130. Alle bei gleicher kleinster Reserve betroffenen Bytes berücksichtigt. Bei 4.800 fest im Versuch teilen sich zwei Bytes das Minimum von 411. Von 80 Aufnahmen haben genau zwei bei ihrem Minimum ein gerade vollständig empfangenes Byte innerhalb einer Interruptsperre im Vordergrund.

**Beide 370-Takte-Intervalle.** Jeweils 223 ausgeführte Instruktionen nach CLI bis einschließlich Wiederherstellung von SREG in `HAL::setHeaterDuty` aus `Extruder::manageTemperatures`. Der zusätzliche Beobachter zeichnet die Programmadressen auf. Beide vollständigen dekomprimierten Aufnahmen stimmen mit den jeweiligen Originalen überein. Der UART-Empfang läuft im Modell auch bei gesperrten Interrupts weiter.

| Messung | #289 Rampe, Byte 3.709 | 36370aec fest, Byte 5.757 |
|---|---:|---:|
| CLI / SREG, Byteadressen | 0x1919e / 0x191ba | 0x13582 / 0x1359e |
| Intervall in Takten, Ende exklusiv | 4.833.186 bis 4.833.556 | 6.471.654 bis 6.472.024 |
| Bis zum Ende der Sperre ab vollständigem Byte | 300 | 368 |
| Sonstiger Vordergrund | 0 | 2 |
| Timer0 COMPB / Timer1 ohne Verschachtelung / Timer0 OVF | 340 / 371 / 80 | 340 / 314 / 80 |
| USART bis einschließlich Lesen | 33 | 33 |
| Gesamt bis zum Lesen / Rest von 1.280 | 1.124 / 156 | 1.137 / 143 |

Im ersten Fall unterbricht COMPB den Timer1. Im zweiten läuft COMPB vor Timer1. Jede Zeitspanne zählt nur zum innersten gerade ausführenden Kontext. Die 370 Takte sind zwei Beobachtungen am gelinkten Programm. Für andere Kanäle, Ablaufpfade und Startphasen ist die längste zusammenhängende Sperre weiterhin gesondert nachzuweisen.

**Entscheidung und nächster Versuch.** 36370aec bleibt separat. Alle Funktionen bleiben erhalten. Vor Änderungen an der Heizfreigabe [Schutzanforderungen](../../docs/heater-safety.md) und den HAL-Abschnitt der Modulreferenz lesen. Als kleinsten isolierten Versuch das Zustandsbyte in `HeaterSample::consume` erst nach erfolgreichem Timer3-Snapshot einmal lesen und unter derselben Sperre einmal zurückschreiben. Die Synchronisation kann den Zustand beim Umlauf ändern. Frische nur für das übereinstimmende Sample löschen, auch eine zu alte Reservierung verbrauchen, neuere Veröffentlichung und Busy erhalten. Im beobachteten Pfad entfallen rechnerisch rund 16 Takte auf wiederholte Speicherzugriffe und Adressbildung. Das ist weder eine gemessene Einsparung noch ein Beleg für die geforderte Reserve. Keine Verschiebung von Prüfungen, Freigabe, Widerruf oder W1C über die Sperrgrenzen.

Zuerst die Heizungs-, ADC- und Abschaltprüfungen sowie die gelinkten Timer3-/Timer5-Nachweise, dann beide Starts 12.000 und alle 40 Startlagen mit unveränderten Eingaben vergleichen. Bei zu geringer Wirkung die Aufteilung der Arbeit im Zusammenhang mit COMPB und Timer1 untersuchen. Die Gleichzeitigkeit gezielt nachstellen, damit ein reiner Phasenwechsel sichtbar bleibt. Für die Annahme weiterhin den Geschwindigkeitsgewinn auf dem Weg und die E-Pulse gegenprüfen. Der längere Lauf hat den höheren ACK-Durchsatz bereits als alleinige Messgröße widerlegt.

**Wiederholung.** Auf dem [Messzweig fd760e9a](https://github.com/Nibbels/Repetier-Firmware/tree/fd760e9a6c229d27c834493608512907d7546a95/tools/task0032) die beiden Ausgangsbäume [fest](https://github.com/Nibbels/Repetier-Firmware/tree/4e6ec3cbe4e8984a1a548e180b2e22f64b6849b4) und [Rampe](https://github.com/Nibbels/Repetier-Firmware/tree/365a03a340862c75a9a12e257ce72b3b31620311) als fixsim und fixramp verwenden. Die geprüften Bäume stimmen mit diesen Quellständen überein. In g1_rx_ring gelten die Varianten paired für #289 und projecteq für 36370aec. Fester B64-Messstand mit erweiterten Versätzen, Rampe mit ihren vorhandenen Versätzen. g1_rx_mask_phase wertet die geprüften .stats neben den .z aus. g1_rx_mask_owner braucht je einen eigenen Prozess mit gebundenem Messstand, zugehöriger Build-ZIP, entpacktem Build und 12.000er-Aufnahme. Die wiederholten Läufe binden Auftrag und alle Beobachtungen unabhängig vom Erstellzeitpunkt der ZIP. Zusätzlich müssen ELF, Build, Messwerk und die komplette Wiederholung einschließlich Metadaten zusammenpassen.

Komprimierte Spuren SHA-256 für die beiden Programmadressprüfungen in Tabellenreihenfolge Rampe → fest, `b03c1f4c73ad8d282d53aacb11044099d3ae89b9a64f9d9b85676ed9a5c5a9ed` und `f886be03cbcf780842d7828e892bc6bbffc584733c59135b466bcf8733783245`.

### Heizfreigabe und erster Timer1-Einstieg auf PR 291

**Reihenfolge.** [c48ee68a](https://github.com/Nibbels/Repetier-Firmware/commit/c48ee68aaad061493e83227b15e02411f1c4007a) liest den Zustand erst nach erfolgreicher Timer3-Synchronisation. Bei ungültiger Reservierung kein Schreiben. Eine vorhandene Reservierung wird auch nach Ablauf entfernt. Nur bei Übereinstimmung verliert die Veröffentlichung ihre Frische. Busy bleibt bis zum Freigeben gesetzt. Unveränderte Sperrgrenzen, Abbruch, Compare-Flags, Wächter und 200-ms-Fristen. [3aa685a7](https://github.com/Nibbels/Repetier-Firmware/commit/3aa685a79ffb1b3899b81e32380e3fc198467442) prüft den vollständigen Zustand vor der Destruktorbereinigung. 32 Fälle je Bestückung einschließlich 6.250/6.251, neuer Veröffentlichung und Timer3-Umlauf mit und ohne Zeugen. Alle 64 bestanden, außerdem 23 lokale Heizungs-, Abschalt-, ADC-, Scan- und Protokollreplays.

**Messung unter gleichen Anfangsbedingungen.** Zwei getrennte RF2000-Diagnosen mit den bisherigen 12.000er-Aufnahmen. Im AVR-Modell denselben Zustand direkt vor dem CLI wiederholen, bis einschließlich SREG den anderen gelinkten Freigabepfad ausführen. Ab dort das Ausgangsprogramm mit einer bzw. drei Möglichkeiten zur Interruptannahme am ersten Timer1-Einstieg. Nur im Modell kombiniert, keine unveränderte Gesamtfahrt. Die separat überprüfte Änderung allein am Einstieg spart 172 bzw. 228 Takte bis zum Registerlesen. Die Fälle enthalten dort keine wartende E-Anforderung.

| RF2000 | ursprüngliche Sperre | neuer Pfad | ursprüngliche RX-Reserve | nach consume | mit drei Gelegenheiten |
|---|---:|---:|---:|---:|---:|
| 36370aec fest, Byte 5.757 | 370 | 352 | 143 | 161 | 333 |
| #289 Rampe, Byte 3.709 | 370 | 352 | 156 | 174 | 402 |

**[6103a3f5](https://github.com/Nibbels/Repetier-Firmware/commit/6103a3f571c3ac290267d69bdfc89f7ef36e759b)** verlängert das erste Fenster um zwei NOPs. Timer1 ist bereits selbst gesperrt, TOP zunächst 61.000. Nach RETI kann der nächste Vektor erst nach einer fortgesetzten Instruktion eintreten. E hat bei jeder Auswahl Vorrang und behält die sofortige exklusive Nachprüfung nach dem letzten CLI. Die zusätzliche Verzögerung bis zur Bewegung kann die angenommenen Interrupts enthalten. Keine Änderung der späteren CMP-Fenster. Der erste Quelltest wies den alten Timer1-Fingerabdruck zurück. Geprüfte Neuzuordnung und alle Gegenproben bestanden. 14 Tests des Kontrollflusses, lange Wartezeiten, Z, Pause, G1, Nachschub, Übergänge und Heizungsreplays bestanden lokal.

**[Gemeinsamer Versuch 3adfb3e8](https://github.com/Nibbels/Repetier-Firmware/commit/3adfb3e8248b4c3cb01d5038a7efce773188df6f)** enthält zusätzlich 36370aec. Lokale Repetier-Teilbäume a7a5e0d36936950c5225d1b1bc46a794f60db101 und 81d1a8180aecd5f4e1f35553b9c6ab837fe9348c. Build-ZIP SHA-256 e549b2da3e93f35b40777c24f8efda9ef44e0c850bb7546662969d0627553662 und d5f69c6fd5adbd17682097691dad9d0f08a8d5495ed1efeef32eecad8b210dda. Gegenüber #289 Flash −12/−22/−20/−22 bzw. +434/+424/+424/+424, statisches SRAM unverändert. RF1000 / RF2000 / RF2000v2 / X44. Die ersten vollständigen lokalen IRQ-Inventare brachen wegen Speicherdruck ab. Maßgeblich bleiben die kompletten CI-Prüfungen.

**Verknüpfte Grenzen.** [35a1776e](https://github.com/Nibbels/Repetier-Firmware/commit/35a1776e8fd6ca659895f166622ed2a7195e7ee1) erfasst auch den direkten RF1000-Sprung bei abgelehnter Freigabe. Der bisherige Prüfer kannte nur den invertierten Sprung über einen relativen Sprung. Beide Formen müssen jede steigende Flanke dominieren und von der Ablehnung darf keine erreichbar sein. Am lokalen Gesamtversuch ergeben sich für Timer3 bis OCR als konservative Obergrenze 235/250/250/235, Timer5 bis OCR je 80, vom Fortschrittstest bis zur positiven Veröffentlichung bei erfolgreichem Snapshot 650/812/812/702 und bis zum letzten HIGH im PWM-Zweig 189/227/227/176 Takte. Jeweils unter der 1.024-Takte-Wache. Die gröbere Abschätzung ohne Ausschluss des fehlgeschlagenen Snapshots reicht bei RF2000 und v2 mit 1.035 nicht. Keine globale Interrupt- oder Hardwaregarantie.

**Native Prüfgrenze.** [#1353](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49669573343) auf Kopf 68388386bec87c8d1757f19f49018beaba61a43d, Testmerge 2bfed7b5bbaabf7c8bb8f7061baa2780c7e5282c rot. Artefakt 16941600659, SHA-256 14f426a55de9d736727e9a6126aab0dd74f2d96f1f05faf22beed18c38ac8ca5 verifiziert. Die zweite Sperre in updateLookahead springt auf allen Boards mit BRCC über RJMP zur Übernahme. Die bisherige statische Prüfung verlangte BRCS direkt zur Ablehnung. Der bestehende Decoder aus g1_queue_witness prüft beide Formen samt Sprungziel, Zähleradresse und Schwelle am Maschinencode. Zusätzlicher Durchlauf vom Funktionseinstieg bis RET mit zwei, drei auf zwei und durchgängig drei Einträgen. Im zweiten Fall nur geänderter Zähler beim zweiten Lesen, kein modellierter Interrupt. Ausschließlich im dritten Fall darf der veröffentlichte Vorgänger beschrieben werden, dabei beidseitig 1.600 Schritte/s. Sonst bleiben beide Raten null. Alle 24 Fälle auf den vier nativen Bildern von #1348 und #1353 bestanden lokal. Kein Firmwarewechsel. [#1873](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49669573383) grün, [#2917](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49669573411) durch den neuen Prüfstand überholt.

### Lange Diagonale als Gegenprobe zur gemeinsamen Ratenberechnung

**Abgelehnt.** Auf #289 nativ #1348 und im ersten [#291-Lauf #1353](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49669573343) mit dem kompletten gemeinsamen Planer. 1.000 binäre G1, RF1000, 20 vorgefüllt, Advance 30. Je 5.387 X- und Y-Schritte und 512 E netto. Das bisherige Limit von 18 ließ die zehn zusätzlichen E-Rückpulse zu. Das neue Limit sieben für genau diesen Lauf entspricht dem qualifizierten Stand. Der Decoder und die beiden Queue-Sperren bestanden in [#1354](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49671394035) die native Bewegungsprüfung. Dessen überholter kompletter Testmerge ist kein Integrationsbeleg.

**Trennung der Einflüsse.** Lokale Aufrufe von `tools/task0044/task0044-timed-admission.py --artifacts DIR --case diagonal --advance 30 --moves 1000 --prefill 20`, jeweils auf dem gelinkten RF1000. Reale Simulationszeit der Flanken im Ablauf mit unmittelbar bereitgestelltem Frame, ohne Draht, Heizung oder DMS. Die Variation ist die Summe der absoluten Änderungen der Sollgeschwindigkeiten, separat vom mittleren Tempo der Bewegung.

| Versuch | geregelte G1 | letzte geregelte Zeile | E zurück | Tempo mm/s | Variation mm/s |
|---|---:|---:|---:|---:|---:|
| #289 | 566 | 1.000 | 7 | 14,095 | 4.031,08 |
| Heizfreigabe | 566 | 1.000 | 7 | 14,095 | 4.031,08 |
| Heizfreigabe und Timer1-Einstieg | 563 | 1.000 | 7 | 14,107 | 4.107,73 |
| nur 36370aec | 30 | 40 | 17 | 14,222 | 4.807,72 |
| alle drei Änderungen | 30 | 40 | 17 | 14,218 | 4.807,72 |
| Raten gemeinsam nur für X oder Y, sonst wie vorige Zeile | 605 | 1.000 | 7 | 14,088 | 3.955,59 |

**Fortsetzung.** [#292](https://github.com/Nibbels/Repetier-Firmware/pull/292) prüft den isolierten Heizpfad und die engere Rückpulsgrenze getrennt. #291 begrenzt die Abkürzung auf genau eine gemeinsame bewegte Raumachse X oder Y, mit oder ohne E. Für Z und gemischte Raumachsen gilt die allgemeine Rechnung. Unveränderte Richtungs- und Sprungprüfungen, 8 ms, Advance, Heizfunktionen und Z. Repetier-Baum 3b8187123c5851084856e3159c45cb94dc803743. Die beiden Nachschubprüfungen binden den geprüften neuen Quelltext. 20.000 Paare mit 320 Unterbrechungslagen, 1.440 gemeinsame Projektionen, sieben negative Änderungen, Nachschub, Quellgrenzen, Gitter und beide Timerprüfungen bestanden lokal. Ein lokaler Build brach beim X44 wegen Speicherdruck ab. Maßgeblich bleiben vollständige Läufe und die [getrennten Messwerkzeuge](https://github.com/Nibbels/Repetier-Firmware/commit/d13cdf7a6df0fbdc19d27302f64af105cf30e918).

### Vier Unterbrechungsmöglichkeiten ohne zusätzliche Eigenzeit

[Messprotokoll, Referenzen und Nextcloud-Belege](https://github.com/Nibbels/Repetier-Firmware/blob/d4282382dba9286c37ab01f5ca061b6397a0fecd/coordination/tasks/Task0032-grant-comparison.md). [#292](https://github.com/Nibbels/Repetier-Firmware/pull/292) allein verkürzt die Heizfreigabe. Die doppelte Strecke wird dabei langsamer und ungleichmäßiger. Der alte #291-Stand 6fec1dd5 verbessert 128 und 256 G1. Bei 96 G1, RF2000, 60, Versatz 12.000 bleiben 178 statt mindestens 357 Takte unter den sechs Starts. Bei Byte 1.268 belegen PWM, E und Überlauf die drei freien Stellen, dann vergehen 173 Takte bis zum nächsten RX-Eintritt. Die getrennten Lastfälle mit 20.000 Kommentarbytes/s erreichen 301 und 407 Takte statt 199 und 156. Gleichzeitig steigt der höchste Rückstand von 149 auf 167 Byte. Kein innerer Halt. Beide Kennzahlen getrennt weiterführen.

[Timer1 c85a75fa](https://github.com/Nibbels/Repetier-Firmware/commit/c85a75fa0889f762e56b5e4c800eefcb4153e9f2) ersetzt die NOPs durch die Prüfung aller vier Bytes der bereits lokalen Restzeit. TOP und Selbstsperre vor SEI, die exklusive E-Nachprüfung direkt nach CLI, Bewegungsentscheidung erst danach. Lokale Viererbilder je vier Byte kleiner als 6fec1dd5 und zwei eigene Takte weniger bis zur Entscheidung. Bei zusätzlichen Interrupts kann die verstrichene Zeit steigen. Der vollständige Kontrollfluss bleibt prüfpflichtig. [#293](https://github.com/Nibbels/Repetier-Firmware/pull/293) mit zusätzlicher Bremsänderung bleibt nach elf Rückpulsen ausgeschlossen. Auf dem isolierten Timer1-Stand lokal sieben.

**Erweiterte Zeitlagen.** #2919 auf 62115e89 rot, X44 M112 nach 107 ms. Programmierung vollständig, letzter NACK bereits gestoppt, Transferinstanz noch aktiv. [7c4de1df](https://github.com/Nibbels/Repetier-Firmware/commit/7c4de1df3a530ad6f330f0e844f070a68434d31f) prüft diesen Zustand einschließlich Seiteninhalt und unveröffentlichtem RAM sowie einen zweiten positiven Heizfall bei 106 ms mit zwingend laufendem Schreibzyklus. Auf dem Fehlerbild 5.621/5.804 Takte vom Drahtende bis zur Annahme, keine Aussage zum Abschaltsuffix.

#2920 auf a79df89e rot, RF1000 Kredit 63. Alle 200 Bytes 10.353 Takte vor DMS-START verbraucht. [499ceb25](https://github.com/Nibbels/Repetier-Firmware/commit/499ceb2569cd904073f20aa60b1bde4743b9380a) belässt die 20 Befehle und ergänzt einen zweiten Lauf mit vier weiteren. Gleiche Startzeit, gleicher Drahtpräfix, echter Kredit. Im erweiterten ersten DMS auf dem Fehlerbild 50 RX-Übernahmen einschließlich aller 40 neuen Bytes, 35 TX-Frames und 40 UDRE-Aufrufe. Separater später Nachschub und Kredit 127 bleiben erhalten. Beide Teständerungen gemeinsam lokal mit den Hostfällen, langen Wartezeiten und Timer1-Kontrollfluss bestanden. [Zusatzlauf 17](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49680554214) auf dem Firmwarestand vor den beiden Teständerungen. Exakte Qualifikation weiter offen.

### Versetzte PWM und Heizfreigabe

[#291](https://github.com/Nibbels/Repetier-Firmware/pull/291), Testmerge 598be186, [Canonical #2922](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49681023567), [Native #1358](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49681023555) und [Supplemental #1878](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49681023503) grün. Bei den vier Textabbildern gegenüber [17](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49680554214) ändert sich je ein Byte des Datums von 15 auf 16. Die Bilder sind nicht identisch. 264 Z-Fälle gegen #289 unverändert. [Messprotokoll und Gegenfälle](https://github.com/Nibbels/Repetier-Firmware/blob/ea48551fc7dd4abf63db41154b777691f8de512b/coordination/tasks/Task0032-grant-comparison.md). Kürzere Heizfreigabe, bei RF2000 und v2 am ersten Kanal 370 → 352 Takte gesperrt. Bei gleichzeitiger PWM, E und Überlauf trotzdem 277 Takte RX-Reserve bei 128 und 256 G1, nur 173 auf v2 in der langen Diagonale. Deshalb keine Übernahme. [18](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49683043260) spart Rechenzeit nur bei konstantem Rohwert und erzeugt eine zusätzliche E-Umkehr bei X1776. Ebenfalls ausgeschlossen.

[19](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49684632273) versetzt im laufenden Modell auf den vier Eingabebildern von 17 nur den ersten PWM-Vergleich. Vorrang, Masken, Überlauf, Teiler und +64 bleiben gleich. Über 20 feste und 20 ansteigende ADC-Starts je mindestens 345/456 Takte statt 199/156, Rückstand höchstens 136/103 statt 149/104 Byte. 21 Kreditfahrten mit gleichen E-Basispositionen, Pulsfolgen und Richtungen. Auf v2 wechselt ein Rückimpuls die Seite der X3056-Flanke. Die 64 kurzen X8/E2-Sätze außerhalb der Kreditreihe verlangen auf allen vier Boards ein weiteres Vor- und Rückpulspaar bei gleicher Richtungsfolge. Separat prüfen.

| Kreditfahrten gegen #289 | ganze Fahrt mm/s | Variation über 24 Schritte | kleinste Reserve in Takten |
|---|---:|---:|---:|
| RF2000 128 × 75, sechs Starts | 26,123 → 26,822 | 90,799 → 39,495 | 401 → 486 |
| RF2000 256 × 75, ein Start | 26,052 → 26,113 | 142,547 → 76,529 | 416 → 534 |
| RF2000 96 × 60, sechs Starts | 30,752 → 33,242 | 69,469 → 71,747 | 357 → 548 |
| RF2000v2 96 × 60, sechs Starts | 31,827 → 34,040 | 71,590 → 68,430 | 399 → 463 |
| RF2000 12 × 60, ein Start | 39,169 → 39,271 | 26,836 → 33,340 | 918 → 945 |
| RF2000 48 × 60, ein Start | 37,149 → 37,167 | 47,371 → 56,986 | 623 → 589 |

[Startwert 159](https://github.com/Nibbels/Repetier-Firmware/commit/13a63c16ca78b6126bdc83365513e5b3dd1f3b98), Repetier-Baum 688acc4876cc0b1259f8558c55bbbc24eb1d108a. Mit Zähler und Teiler bei null wird das erste B-Flag nach 10.240 statt 4.160 Takten sichtbar. Die spätere Löschung vor Freigabe kann den ersten Termin überspringen. Je 16.384 Anfangslagen für alt und neu geprüft. Im laufenden Normalbetrieb liegt das letzte mögliche Flag vor Überlauf bei −2.048, die nächste Gleichheit bei +1.984. Der geschärfte bedingte Überlaufnachweis fordert höchstens einen offenen B-Dienst und prüft dafür vom Auswählen bis zur Rückkehr strikt unter 2.048 Takten ohne Verschachtelung. Das erneute Setzen muss unabhängig davon vor 4.032 Takten erfolgen. Keine Annahme einer bereits vor Überlauf erfolgten Aktualisierung. Der SenseOffset-Test führt die alten vier Bytes auf beiden Startwerten aus. Keine neue Freigabe für Dauerlast oder Hardware. [Gekoppeltes Messwerkzeug](https://github.com/Nibbels/Repetier-Firmware/commit/e6720d050005166d7c7ecf6dfca509c0f70f26f7).

### Gekoppelte Gegenfälle mit vorhergesagtem PWM-Termin

[#294](https://github.com/Nibbels/Repetier-Firmware/pull/294), erster Kopf 1417f4e50a197a2b9ddadae6fcb09b07dc6a538b, Testmerge bf26866a975459de67021c92afdfd781de175d6f, identischer Baum 87086decd0facb4fb187e35d558dcd9faf9b5490. [Zusatzlauf 20](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49688209076) baut den Kopf. [Eingabebilder, Flash und getrennte Prüfungen](https://github.com/Nibbels/Repetier-Firmware/blob/c99687b6061f3d554c69d9af06f64d0363198348/coordination/tasks/Task0032-grant-comparison.md#neue-phase-im-firmwarebild). Vier Warmstarts auf v2, 136 SenseOffset-Fälle auf beiden Phasen und acht gekoppelte Dauerempfangsfälle lokal bestanden. Die lokalen Teilprüfungen mit diesen vier Bildern reproduzieren weitere zeitabhängige Grenzen der Beobachter. [#2923](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49688147532) und [#1359](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49688147539) des ersten Kopfs sind keine Abnahme. Die Nachprüfung ändert ausschließlich Tests und Akten.

- X44, M112 bei 106 ms. Programmierung 1.622.932 bis 1.702.932, Eintritt 1.706.460. Der letzte NACK ist schon abgearbeitet. Beide ursprünglichen 106/107-ms-Eingaben behalten den Heizrahmenstand 204. Für den Positivfall bei 105 ms wird der warme Heizrahmen mit 212 um vier PWM-Termine vorgezogen. Reale steigende Flanke bei 1.673.403, Drahtbeginn 1.680.000, Annahme 1.689.549. Beim dritten Lauf bei 107 ms dauert die Annahme ab Drahtende 21.208 Takte. Die gleiche Dreierreihe für den bleibenden UART-Rahmenfehler auf allen vier Boards. Bei 105 ms sind eine laufende Programmierung und ein tatsächlich positiver Ausgang Pflicht.
- RF2000v2, Rahmenfehler bei 106 ms. START bei 1.697.765, Programmierung erst bei 1.698.113 fertig. Maßgeblich für die simulierte ACK-Entscheidung ist der tatsächliche Beginn des Adressbytes. Gleichheit ist bereit, ein Takt vorher noch nicht. Bei 107 ms auf RF2000 und v2 trifft der Fehler die Zeigerübertragung. Vor dem Terminaleintrag erfolgt das vollständige Rücklesen des Headers. Stopp nach 47.448 bzw. 46.154 Takten ab Drahtende. Bus, Eigentümer, letzte Bestätigung, Zeiger, 18 gelesene Bytes, vollständiges EEPROM, unveröffentlichter RAM und Aufrufstapel geprüft. Die Annahmegrenze ist vom nachfolgenden Abschalten getrennt.
- RF1000, Kredit 63. Fertigmeldung bei 2.080.000 innerhalb des ersten Statusbits ab 2.079.854. Beide Lesewerte mit frischem Zustand, vollständigem TX-Nachweis je Ausgang und denselben beiden alten Datenbytes. Nur der nachfolgende Ergebnisrahmen darf den Messwert publizieren. Einmal −1.234 bei 2.257.614 bzw. 2.146.801. Beide mit der unabhängigen 24-Befehle-Erweiterung geprüft. Bei separat verzögertem Nachschub behält der Lauf ab 85 ms die Lücke mit null RX-Leseabschlüssen in laufenden TX-Frames. Die zusätzliche Pflichtfahrt ab 85,5 ms ergibt 14. Für X44 beide bisherigen Phasen unverändert.

Hostprüfungen zu TWI, Kredit, Freigabe, Ablauf und Timergrenzen bestanden. Neue Negativprüfungen für Einzelstatus, unvollständige TX-Ordnungen, falsche Adresszeit, vorzeitige Bestätigung, unvollständige Rückleseübertragung und fehlende positive Zeitlage. Die neuen Eingaben sind feste Startdaten des Replays. Keine Eingriffe in laufende Firmware, keine Zusage für physische TWI-Zeitlagen.
