# Task0032/0039/0044 – Heizperiode, Empfang und kurze G1 am 16. Dezember 2026

**Entscheidung.** Bei 256 µs für Timer0 COMPB und 32,768 ms für die Heiz-PWM bleiben. Die untersuchten Änderungen bleiben in den Messzweigen. Entwicklungsreferenz bleibt [#289](Task0032-rx-g1.md#integration-von-289). Alle nachstehenden Beobachtungen stammen aus begrenzten AVR-Simulationen. Keine neue Qualifikation, kein Flashen und keine Messung am Leistungsschalter.

## Abschaltung auf X44

Die rote [Stillstandsprobe in Lauf 23](https://github.com/Nibbels/Repetier-Firmware/blob/21c3f4ad09ad92ec3d6287a348794d358a4df06e/coordination/tasks/Task0032-grant-comparison.md#x44-bei-150-in-lauf-23) wurde lokal bytegleich wiederholt. PB4 von Hotend 0 wurde 148 CPU-Takte nach Timer5-Gleichheit und 108 Takte vor Sichtbarkeit des Ablauf-Flags LOW. Bei um 640 Takte versetztem Eingang auf demselben ELF bestand die strenge Prüfung mit gesetztem Flag. Das erklärt den Testabbruch bei 150 mm/s. Die beiden Fälle bleiben getrennt erhalten. Daraus folgt kein Anlass, eine Schutzfrist zu verlängern.

## Was Rechenzeit kostet

[Kontrolllauf 24](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49696391819) verwendet [be693f4d](https://github.com/Nibbels/Repetier-Firmware/commit/be693f4dd5bfadd77ed0720012dcbe956ced3b1f) mit dem Planer von #289, kürzerer Heizfreigabe, vier zusätzlichen Interrupt-Eintrittsmöglichkeiten und OCR0B anfangs 159. Die CPU-Anteile gelten für diesen Kontrollstand. Die absoluten Werte für #289 unten stammen aus den früheren Messungen. Der Kontrollstand selbst hat bei RF2000 128 × 75 mit Versatz 16000 zwei zusätzliche Rückpulse.

Zwischen erster und letzter steigender X-Flanke der 61 Fahrten liegen 555.939.854 CPU-Takte. In den 135.742 vollständig enthaltenen COMPB-Aufrufen wurden 42.712.075 davon verbraucht. Keine angeschnittenen Dienste. Für jeden Aufruf die gelinkten Pfade am tatsächlichen ADC-Lesezeitpunkt und am Ende des Interrupts geprüft. Die Bewegung kann vor dem ersten Heizimpuls beginnen. Ein Hotend aktiv, Lüfter aus, keine Tasteneingabe.

| Anteil | CPU-Takte | Prozent der Bewegungszeit |
|---|---:|---:|
| Interrupt-Eintritt und Rückkehr | 19.003.880 | 3,418 |
| ADC mit Veröffentlichung | 5.832.800 | 1,049 |
| Tasten | 5.362.913 | 0,965 |
| Heiz-PWM | 4.336.346 | 0,780 |
| Zeitbasis, Lüfter, Kompensation, Fristprüfung und Neusetzen des Termins | 8.176.136 | 1,471 |
| Gesamt | 42.712.075 | 7,683 |

Über die 31 Takte des normalen Heizpfades hinaus entfallen 128.344 Takte auf die zusätzlichen Rahmen- und Schaltarbeiten. Das sind 0,023 Prozentpunkte. Nur den Heizrahmen zu verlängern würde bei gleichbleibendem Interruptabstand den größten Kostenblock bestehen lassen. Die separate, zeitweise gesperrte Erneuerung einer Heizfreigabe läuft im Vordergrund. Alle 4.266 ADC-Veröffentlichungen im Bewegungsfenster treffen bei diesem warmen Start auf eine Tastenabfrage. Das ist phasenabhängig.

Die [Ausgänge](../../docs/heater-safety.md#independent-hardware-falling-edge-options-not-selected-or-qualified) werden in der Firmware per Software geschaltet. PE2 am RF2000, v2 und X44 besitzt keinen OC-Ausgang. PH5 am RF1000 hat OC4C. Ein längeres Bett-PWM-Fenster allein spart keine der gemeinsamen Interrupt-Eintritte. Weder Bettlast noch mechanische oder thermische Reaktion wurden simuliert. Aus den Messungen ergibt sich keine allgemeine Hardwaregrenze.

## Verdoppelter Interruptabstand

[9642411f](https://github.com/Nibbels/Repetier-Firmware/commit/9642411f778642e7acfd06e1a8ef1dc1085f72c0) verwendet bei 16 MHz und Timer0 /64 einen Abstand von 128 statt 64 Timertakten. Der Heizrahmen wächst von 32,768 auf 65,536 ms. Timer3 und Timer5 behalten je 12.500 Ticks (200 ms) und vier Ticks Schutzabstand. Der Temperaturregler läuft im Mittel alle 100,096 ms mit Restübertrag. WDI und Kompensation bleiben im Mittel bei 16 ms.

Bei vier ADC-Kanälen, 32 Proben und 512 µs würde eine Runde 65,536 ms dauern. Beispiel mit Kanal 0 bei Aufruf 32, 160, 288, 416 und 544. Beim dritten Regeldurchgang (196, 391, 587) hat der zuvor umgerechnete Messwert von Aufruf 288 schon 153,088 ms erreicht. Die 150-ms-Prüfung in `sampleForControl` findet vor dem Ersetzen statt. Deshalb im Versuch 16 Proben und zwei Schiebestellen, weiterhin 8,192 ms pro Mittelwert und maximal 4092. Die Eingangsfilterung ändert sich. Auch Sekundärlüfter, X24-PWM, PDM und Anlauf (100,352 statt 100,096 ms) ändern sich. Tasten werden alle 512 µs abgefragt. Der Versuch isoliert das Gesamtpaket, keine Einzelwirkung des Heizbetts.

[25](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49776552461) erzeugte die vier gelinkten Bilder. Flash gegenüber 24 in der Reihenfolge RF1000, RF2000, v2, X44 um 8, 8, 10 und 10 Byte kleiner. Statisches SRAM um 2, 0, 0 und 2 Byte kleiner. Der Diagnosebau verwendet für den IRQ-Lauf nur `--timer1-own-budget`. Die bisherigen statischen PWM-Prämissen gelten für 256 µs und 32 Proben. Keine Übertragung der Pflichtprüfungen.

[26](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49777291055) mit unverändertem warmem Phasenzähler 204 bleibt rot. Der erste positive Rahmen wird erst bei Takt 2.320.384 fällig, nach dem Start der Empfangslast bei 1.952.000. Alle 40 Lastfälle scheitern am geforderten frühen Heizbeginn. Im separaten Kreditlauf 128 × 75, Versatz 2048, erscheinen außerdem zwei zusätzliche Rückpulse bei X1392 und X1800. [27](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49777872021) hatte eine doppelte YAML-Bedingung und keine Messungen.

[28](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49778022746) startete alle 61 Fälle auf demselben ELF neu. Nur die Startphase des Messaufbaus geht bei 512 µs von 204 auf 102. Dienst 206 trifft dadurch denselben Solltermin wie Dienst 411 der Kontrolle, Takt 1.689.600 (105,6 ms). Der beobachtete erste Anstieg liegt bei 1.689.792 bis 1.689.935 bzw. 1.689.793 bis 1.689.929. Die ursprüngliche Bedingung für die Lastüberlappung bleibt erhalten. Alle drei Sätze wurden auf gleichen G1-Inhalt und Versatz, echte ADC-Lesezugriffe, Timer, Freigaben, GPIO, Empfangsreihenfolge und physische Pulse geprüft. Bei Kreditsteuerung darf der Zeitpunkt späterer Bytes den jeweiligen Antworten folgen.

## Ergebnis mit voller Heizleistung

Anteil COMPB an der Bewegungszeit in 28 insgesamt 23.704.894 von 541.983.051 Takten (4,374 %). Der längste beobachtete Aufruf in den vollständigen Spuren verkürzt sich nur von 689 auf 687 Takte. G1-Gesamttempo in 21 von 21 Kreditfahrten höher, im arithmetischen Mittel der paarweisen Zuwächse um 5,20 % (1,29 bis 9,28 %). Im mittleren Streckenabschnitt sind 13 von 21 schneller. Advance 20 ms, Hostkredit 127 Byte. Alle 61 Fahrten von 28 haben sieben negative E-Pulse und die geforderte Nettomenge. Keine Garantie für andere Phasen, wie Lauf 26 zeigt.

| Folge | Tempo 24 → 28 in mm/s | Variation 24 → 28 | RX-Minimum 24 → 28 in Takten |
|---|---:|---:|---:|
| RF2000 128 × 75, sechs Starts | 26,101 → 27,438 | 154,27 → 129,83 | 501 → 514 |
| RF2000 96 × 60, sechs Starts | 30,657 → 32,599 | 136,03 → 140,75 | 334 → 352 |
| RF2000v2 96 × 60, sechs Starts | 31,791 → 33,591 | 165,19 → 164,38 | 521 → 224 |
| RF2000 12 × 60 | 39,241 → 39,748 | 97,76 → 108,64 | 934 → 943 |
| RF2000 48 × 60 | 37,196 → 38,005 | 136,65 → 141,21 | 747 → 790 |
| RF2000 256 × 75 | 26,110 → 26,869 | 266,78 → 299,84 | 592 → 683 |

Variation ist die über 24 Ausrichtungen gemittelte Summe der Geschwindigkeitsänderungen über die ganze Fahrt. Nur innerhalb derselben Folge vergleichen. Bei #289 lag sie für RF2000/96 bei 131,56 und für RF2000/256 bei 270,08. Das RX-Minimum für v2/96 lag bei 399. Die geringere Reserve auf v2 ist auch gegenüber der Entwicklungsreferenz relevant.

Bei den 40 zusätzlichen RF2000-Fahrten pro Bild laufen sechs G1 mit 10.000 Kommentarbytes von 122 bis 622 ms bei 20.000 B/s. Pro Fall alle 10.108 Bytes verarbeitet. Der maximale Rückstand vom Lesen des UART-Registers bis zum Verbrauch sinkt in 40 von 40 Paaren, fest bei 75 von höchstens 138 auf 115 und bei der Rampe mit 60 von 103 auf 98. Die kleinste Zeitreserve bis zum dritten Zeichen sinkt dagegen in 23 von 40 Paaren. Die Reihenminima betragen 341 → 334 und 363 → 302 Takte. Die entsprechenden historischen Werte von #289 lagen bei 199 und 156 Takten.

Der engste Fall von 28 liegt auf v2/96 bei Startversatz null. Ab Abschluss von Byteindex 980 bei Takt 3.147.625 bis zum Ende des Lesens bei 3.148.681 entfallen 228 Takte auf Timer1 selbst, 555 auf COMPB mit ADC-Veröffentlichung im 384. Dienst, 240 auf E und 33 auf RX. Von 1.280 Takten bis zum dritten Zeichen bleiben 224 (14 µs). Verschachtelte Zeiten sind nur einmal gezählt. Auch die Lastminima für fest und Rampe enthalten eine ADC-Veröffentlichung. Das erklärt den Unterschied zwischen mittlerer CPU-Entlastung und knappen einzelnen Empfangsfenstern.

## Halten bei einem Viertel der Leistung

Ergänzende lokale Messung mit denselben RF2000-Bildern aus 24 und 25. Je Bild 20 Versätze bei 60 und bei 75, E0 fest auf ADC 90 (Kanal 13), übrige Kanäle 512, Soll und Ist 200 °C, Integralanteil und Tastwert 64, Advance 20 ms. Gleicher vorgewärmter Start und angeglichener positiver Rahmen wie in 24 und 28. Keine Simulation von Wärmekapazität, Sensorrauschen oder PID-Einschwingen. Der Start liegt bei beiden vor der Zusatzlast. Der Pin schaltet im Lastfenster mehrfach ein und aus.

| RF2000 | Kleinste Reserve 256 → 512 µs | Maximaler Rückstand in Byte | Größere / gleiche / kleinere Reserve |
|---|---:|---:|---:|
| 60 mm/s | 288 → 209 Takte | 80 → 73 | 8 / 1 / 11 |
| 75 mm/s | 199 → 337 Takte | 156 → 124 | 11 / 0 / 9 |

Alle 80 Spuren mit 10.108 verarbeiteten Bytes, 3.072 X-Schritten, 384 E netto und sieben Rückpulsen. Die Mittelwerte der tatsächlichen HIGH-Zeiten liegen je nach Geschwindigkeit bei 8,187 bzw. 16,379 ms, mit 52 bzw. 26 Flanken in der jeweiligen Aufnahme. Über beide Geschwindigkeiten sinkt die Reserve in 20 Paaren, steigt in 19 und bleibt einmal gleich. Der maximale Rückstand sinkt in 39 Paaren. Bei 75 und Versatz 640 steigt er von 123 auf 124 Byte. Die Minima aller vier Gruppen enthalten eine ADC-Veröffentlichung.

## Gleichmäßig verteilte Tasten bei 256 µs

[29](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49780237168) hat den geänderten Tastenzeitpunkt im bisherigen statischen Prüfer korrekt zurückgewiesen. Die alte Annahme der gegenseitigen Ausschließlichkeit von Heizrahmen und Tastenabfrage gilt für diese Variante nicht. [30](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49781043365) verwendet denselben Repetier-Baum `3d53ffcf180e0a4ef698079c306f1ced787cea6f` mit [angepasster Kostenprüfung im Versuch](https://github.com/Nibbels/Repetier-Firmware/commit/ae7c20495bb1de8696b4c988a499ec42a109346e). Der Prüfer bindet die Quellfassung und den Bit-Test im Maschinenprogramm und lässt für die neue Fassung alle Kombinationen in der Spitzenberechnung zu.

Im gelinkten Interrupt unterscheidet sich auf allen vier Boards gegenüber 24 genau eine Anweisung. `SBRS r24,1` ersetzt `SBRS r24,2` nach dem Fortschalten des Heizzählers um zwei. Damit wird alle 512 µs einmal abgefragt. Bisher folgten im Wechsel Abstände von 256 und 768 µs. Flash und statisches SRAM bleiben identisch. Die rechnerische Spitze des Interrupt-Rumpfs ohne Eintrittskosten steigt in der Reihenfolge RF1000, RF2000, v2 und X44 von 1321, 1576, 1576 und 1425 auf 1496, 1783, 1783 und 1592 Takte. Das ist die konservative Pfadgrenze mit möglichen Fehlerfällen. Die Messung ohne gedrückte Taste deckt diese Pfade nur teilweise ab.

Die 61 neu aufgezeichneten Fahrten von 30 bestehen einschließlich der sieben negativen E-Pulse pro Fall. Zwischen den X-Flanken fallen die ADC-Veröffentlichungen in diesem Aufbau nie mehr auf eine Tastenabfrage. Am längsten dauert der beobachtete Dienst noch 620 statt 689 Takte, bei den 40 Lastfahrten 557 statt 626. Die mittlere CPU-Last beträgt 7,6825 % (42.662.180 von 555.316.603 Takten). Die engste Reserve unter den 21 Kreditfahrten steigt von 334 auf 475 Takte, unter den 40 Lastfahrten von 341 auf 355. Bei der Rampe allein steigt das Minimum von 363 auf 445. Bei fester Last erreicht der Rückstand allerdings bis zu 149 statt 138 Byte.

Nur 12 von 21 Kreditfahrten sind schneller. Der Mittelwert der Einzelgewinne liegt bei 0,27 %. Die RF2000-Fahrt über 256 Zeilen fällt von 26,110 auf 25,715 mm/s. Bei 128 Zeilen steigt die Geschwindigkeitsvariation von 154,27 auf 170,21 (Referenz #289 bei 162,54). Bei RF2000/96 steigt sie von 136,03 auf 138,46. Für v2/96 sinkt sie von 165,19 auf 150,93. Auch diese Variante bleibt separat. Für einen nächsten Versuch bei 256 µs zuerst die seltenen ADC- und Tastenpfade im kompilierten Interrupt untersuchen. Die Begrenzung für das gemeinsame Auftreten von Heizrahmen und Tastenabfrage soll erhalten bleiben.

[Messablauf 30](https://github.com/Nibbels/Repetier-Firmware/commit/03ece46cb8ba6e38796909c8874d0d4c1432e55e), 11/11 Jobs grün, Eingabe 16993225965, 37.721.809 Byte, SHA-256 `87129c16df8a8bd5988e772d13d8786a13961edef1d221e6e4aaa0457fdba1eb`. Eingabe und zehn Teile einzeln gegen GitHub geprüft. Für diesen reproduzierbaren Versuch genügen der festgehaltene Quellstand und die beiden gebundenen ELF-Prüfsummen im [Vergleichsprogramm](https://github.com/Nibbels/Repetier-Firmware/blob/6c0b299130b609b1561c8db19de1dd38d5080169/tools/task0032/g1_pwm_compare.py). Der angepasste Prüfer und die Firmwareänderung sind ausschließlich auf dem Versuchszweig vorhanden.

## Wiederholung und Aufbewahrung

[Prüfer 6c0b2991](https://github.com/Nibbels/Repetier-Firmware/tree/6c0b299130b609b1561c8db19de1dd38d5080169/tools/task0032). Eingebundene Stände des Messablaufs für [24](https://github.com/Nibbels/Repetier-Firmware/commit/7da1620362d2caeddfeb4129aa500def5c9e5578), [25](https://github.com/Nibbels/Repetier-Firmware/commit/d0fee281950126f75a79b9dba1426b4eed469e92), [26](https://github.com/Nibbels/Repetier-Firmware/commit/d5659a6472b971241e32b19df6a53de87c64e30e) und [28](https://github.com/Nibbels/Repetier-Firmware/commit/2575b6db7c3c777f841237e636824f79816263a4). Für die älteren Aufnahmen den jeweiligen Messstand des Laufs beibehalten, insbesondere den Zähler 204 in 26. Zehn Teile je Serie gegen die veröffentlichten SHA-256 geprüft, darunter 21 Kreditfahrten und 20 Versätze je ADC-Profil. Die Eingabebilder werden für die exakte Wiederholung benötigt. Die umfangreichen, erneut erzeugbaren Lastspuren werden nicht dauerhaft archiviert.

1. Je Teil mit `g1_rx_grant_series.py` wie im jeweiligen Workflow fahren. Die geprüften Teile derselben Reihe in einem gemeinsamen Ordner entpacken. Die Reihen getrennt halten.
2. `python3 -B tools/task0032/g1_pwm_cost.py BUILD24.zip PART24-*.zip` liefert die Kosten je Aufnahme. Ausschließlich für Stand 24. Für die Volllastprüfung `python3 -B tools/task0032/g1_pwm_compare.py N BUILD.zip ORDNER` mit N = 24, 26, 28 oder 30. Für 26 und 28 die unveränderte ZIP aus 25 verwenden. Standardausgabe je Lauf in eine eigene Datei umleiten. `g1_pwm_delta.py ALT NEU` paart die Berichte 24 und 28 oder 24 und 30 über Fall, Versatz und G1-Prüfsumme. Acht Gegenproben zum Paarvergleich und zehn veränderte Einzelwerte in der festen 75er-Aufnahme von 28 mit Versatz null wurden lokal zurückgewiesen.
3. Je Variante in einem eigenen Arbeitsordner vom gebundenen festen 159er-Messstand ausgehen. `python3 -B tools/task0032/g1_rx_heat.py MESSSTAND HOT BUILD.zip` erzeugt den 200-°C-Aufbau. `python3 -B tools/task0032/g1_pwm_hold.py HOT BUILD.zip DATEN --record BUILD` mit dem entpackten Archiv in BUILD. Ohne `--record BUILD` werden vorhandene Spuren neu geprüft. Je Variante Standardausgabe getrennt sichern und mit demselben Paarvergleich prüfen.

[Die beiden Eingaben aus 23 und 24](https://github.com/Nibbels/Repetier-Firmware/blob/21c3f4ad09ad92ec3d6287a348794d358a4df06e/coordination/tasks/Task0032-grant-comparison.md#x44-bei-150-in-lauf-23) sind mit Rückleseprüfung abgelegt. Identischer Nextcloud-Ordner `Repetier-Firmware-Archive/new-evidence/Task0032/`. Die gemeinsame Eingabe aus 25 bindet den Gegenfall mit spätem Heizbeginn, den angeglichenen Lauf und die Teillastmessung an das identische ELF. Upload und Rücklesen stimmen jeweils in Größe und Prüfsumme überein.

- [pwm-25-inputs-9642411f-artifact-16988287177.zip](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49778471563), 37710379 Byte, SHA-256 fc12613deaf57215935505ebe990b452d69265dcaf2caab273900f572b3ef060.
