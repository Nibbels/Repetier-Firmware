# Task0044 – Advance und kurze G1-Züge

**Historischer Versuch.** [Ausgewählter 40er-Stand, Ergebnisse und offene Abnahme](task0044-selection.md)

Stand 12.12.2026 auf [4786d1f3](https://github.com/Nibbels/Repetier-Firmware/commit/4786d1f33a3dcd02fa56f2d675d445b0332bb3d0), Firmwarebaum `5d128c4e42c6ec623ea1088f5f3ccf22f2a0f001`. Dieser Entwicklungszweig ergänzt den [bisherigen Tiefenvergleich](task0044-queue-patch.md). Der [Abnahmevermerk von 0032](../coordination/tasks/Task0032-cu070-selective-integration.md) gilt für Main 7b7110fd. Die spätere Dokumentation e1ec4f5b ist als zweiter Elternstand in f3a48e86 enthalten. Die übernommenen Methoden für Paargrenzen und Veröffentlichung sind bytegleich. Die nachfolgende Änderung an der Profilvorbereitung derselben Datei gehört zum Kandidaten.

## Bedeutung des Werkswerts

[Werkswert L20](https://github.com/Nibbels/Repetier-Firmware/commit/e4c1f42ce7a4a542926f96423e9e7799c2bf59e6) gilt je vorhandenem Extruder für neue oder auf Werkseinstellungen zurückgesetzte Werte. Ein gültiger gespeicherter Wert einschließlich L0 bleibt bestehen. L20 ist die kleinste dauerhaft speicherbare positive Einstellung. Der aktuelle Menüschritt unterhalb 20 führt direkt zu 0. Die normale Startlinie verwendet auf diesem Zweig die aktive Einstellung. Die geplante Messung der Startlinie ohne Advance ist getrennt mit 0043 abzustimmen.

L ist eine Zeit in Millisekunden. Bei positiver Extrusion entlang einer räumlichen Bahn gilt im kontinuierlichen Modell

`Vorhalt [mm Filament] = L / 1000 × Filamentgeschwindigkeit [mm/s]`.

Beim Abbremsen zählt die Differenz der Vorhalte. Ein reiner Retract hat keinen eigenen Advance-Gewinn. Die reale Firmware quantisiert zuerst den Faktor und dann das Produkt mit der jeweiligen primären Schrittrate. Das Ergebnis ist ein veränderliches Ziel für die E-Ausgabe. Vorwärts- und Rückwärtspulse können sich mit der Basisförderung verrechnen.

| Filamentgeschwindigkeit | L20 | L40 | Ideale Schrittäquivalente bei 256/mm, L20 und L40 |
|---|---:|---:|---:|
| 0,527 mm/s | 0,0105 mm | 0,0211 mm | 2,7 und 5,4 |
| 1,000 mm/s | 0,0200 mm | 0,0400 mm | 5,1 und 10,2 |
| 2,400 mm/s | 0,0480 mm | 0,0960 mm | 12,3 und 24,6 |

Ein Retract von 0,6 mm entspricht rechnerisch 153,6 bzw. 168 Schritten bei 256 bzw. 280 Schritten/mm. L24 am Volcano und L32 an der 0,35-mm-Düse sind historische Erfahrungswerte. Material und Steifigkeit, Förderweg, Düse, Temperatur und Durchsatz gehören zum Vergleich. Frühere Pulsdauer und gebündelte Ausgabe sind mögliche Einflüsse. Aus den Einstellungen folgt weder ein nachgewiesener Schrittverlust noch ein Optimum für PLA oder Flex. Getestet werden L0, L20, alle ganzen L24 bis L32 sowie L35 und L40.

## Was die Eingabedateien zeigen

[Lokale Auswertung](../research/task0044-lookahead/trace_profile.py) von 15 metrischen Dateien mit absoluten XY/E-Druckzügen. Die Auswertung zählt G1 nach positiver logischer E-Differenz und bekanntem XY-Weg vor Schrittrundung. Kommentare trennen keine Folge, andere Befehle schon. Unter 664.565 G1 gab es 569.683 solche Druckzüge. 876 bewegte XY-Züge mit unverändertem E blieben getrennt. Zeitgewichteter Median der nominalen Filamentgeschwindigkeit 0,52672 mm/s, 95. Perzentil 1,01577 mm/s, 99. Perzentil 1,12737 mm/s. Die Rechnung verwendet die XY-Sehne, modales F und unveränderten Fluss. Sie enthält keine Beschleunigung, Achslimits oder Wartezeiten.

| Strikte Längengrenze | Druckzüge darunter | Längste Folge |
|---|---:|---:|
| 0,010 mm | 1.491 | 3 |
| 0,025 mm | 4.261 | 10 |
| 0,050 mm | 9.102 | 10 |
| 0,100 mm | 29.366 | 69 |
| 0,200 mm | 67.533 | 73 |

Unter 0,05 mm liegen 1,598 % der Druckzüge, aber nur 241,3 von 2.416.432,7 mm XY-Weg. Das Minimum beträgt 0,001414 mm. **0,05 mm ist der Auslegungspunkt.** Kürzere Befehle bleiben legal. Kein Löschen, Zusammenlegen von Wegpunkten oder pauschales Absenken des Vorschubs.

Für nummeriertes Binary V2 und 20.000 B/s Nachschub benötigt die dichteste Folge unter 0,05 mm nominal 220 B in 3,399 ms. Maximaler rechnerischer Fehlbetrag innerhalb durchgehender Druckfolgen 152,02 B. Höchster nominaler Bedarf über 8/16/24 aufeinanderfolgende Druckzüge 75.270/10.876/10.644 B/s. Das spricht für vorausschauende Pufferung. Parser, Bestätigungen, gleichzeitige IRQ-Last und Rechenzeit fehlen in dieser Transportrechnung.

## Reproduzierter Fehler und Änderung

[Reproduzent 8350df19](https://github.com/Nibbels/Repetier-Firmware/commit/8350df1967c1baaa067d8c1e47507a354bbb3bcc) und [Korrektur 4786d1f3](https://github.com/Nibbels/Repetier-Firmware/commit/4786d1f33a3dcd02fa56f2d675d445b0332bb3d0). Gerade von 50 mm aus 1.000 Befehlen zu 0,05 mm, 60 mm/s, E/Weg 0,04, XY 152,38 und E 256 Schritte/mm, E-Jerk 12 mm/s, 24 Plätze. Ein Befehl entspricht 7,619 X-Schritten und 0,512 E-Schritten. Der alte Advance-Faktor teilte die ungerundete E-Anforderung abwechselnd durch sieben oder acht. Unterschiedliche Faktoren begrenzen die Vorschau beim Wechsel des E-Motorbits auf den Paarplaner. Wiederholte Änderungen des Vorhalts können zusätzliche Rückwärtspulse auslösen, selbst wenn die Nettoförderung stimmt.

Die [Vorbereitung](../Repetier/MotionPlanner.cpp) verwendet für den Advance-Nenner bei geraden X- oder Y-Hostzügen mit weniger als einem positiven angeforderten E-Schritt die vorzeichenrichtige ungerundete Koordinatendifferenz einschließlich Rest. Die anderen Raumachsen müssen sowohl im Ziel als auch in der Schrittgeometrie unverändert sein. Nur bei mindestens einem angeforderten Primärschritt und weniger als einem Schritt Differenz kommt die Korrektur in Betracht. Die relative Änderung des unquantisierten Faktors ist auf mehr als 1 % bis einschließlich 12,5 % begrenzt. Beides sind Versuchsgrenzen. Die Untergrenze verhindert das Auftrennen nahezu gleicher Züge. Die Obergrenze vermeidet große Änderungen an sehr kurzen Zügen. In diesem Zweig bleibt E/Nenner kleiner als eins. Die bisherige Obergrenze des Q16-Faktors bleibt gültig. E-Anforderung, Akkumulator, Druckrichtung, XYZ-Geometrie, Geschwindigkeits- und Bremsgrenzen bleiben erhalten.

| L | Zeit vorher → jetzt | Vorhaltänderungen vorher → jetzt | E-Rückpulse vorher → jetzt | E netto |
|---:|---:|---:|---:|---:|
| 0 | 0,926 → 0,926 s | 0 → 0 | 0 → 0 | 512 |
| 20 | 3,757 → 0,926 s | 776 → 22 | 2 → 3 | 512 |
| 26 | 3,757 → 0,926 s | 1.520 → 40 | 743 → 5 | 512 |
| 32 | 3,757 → 0,926 s | 2.008 → 36 | 33 → 8 | 512 |
| 40 | 3,757 → 0,926 s | 2.764 → 56 | 775 → 12 | 512 |

Bei allen 13 Werten ergeben sich 14.811.173 ideale Takte bis zur letzten Bewegungsentnahme. Bei L20 fallen 744 reine Paargrenzen weg. Der Spitzenvorhalt steigt wegen der höheren Geschwindigkeit von 3 auf 11 Schritte. Die neue Regression prüft das einmalige Auf- und Abbauen des Vorhalts für L20. Andere Einstellungen können weiterhin um die Ganzzahlschwellen schwanken, z. B. 122 beobachtete Änderungen bei L24. Die Zahl der Änderungen zählt Unterschiede nach einem Timer1-Aufruf. Sie erfasst keine zwischenzeitlich aufgehobenen Schreibzugriffe innerhalb desselben Aufrufs.

Der [Hostlauf](../research/task0044-lookahead/trace_replay.py) bindet den vollständigen Schrittausführer und den E-Timer aus dem bestehenden Startlinientest ein. Jeder Lauf startet isoliert in Ruhe mit warmen Motoren, ohne Druck- oder Z-Korrektur. Zehn Platzhalter simulieren beim Einreihen eine bereits gefüllte Queue und werden vor dem ersten Timertakt entfernt. Danach wird bei jeder Entnahme unverzüglich nachgefüllt. Nach dem Auslaufen stimmen die vorzeichenbehafteten Achspulse, E-Rest, E-Saldo und die fallenden Flanken. Ideale Timerbedienung ohne reale Rechenlatenz oder Transport. Die Zeitwerte sind kein Nachweis einer erreichbaren Druckgeschwindigkeit.

**Echte Ausschnitte.** Die längsten Folgen unter 0,05 und 0,10 mm umfassen 10 und 69 G1, 0,136 bzw. 4,739 mm und 0,0017 bzw. 0,1078 mm angefordertes Filament. Eingang mit 0 oder 0,25 E-Schritten Rest. Die Basisförderung beträgt im ersten Ausschnitt 0 bzw. 1 Schritt, im zweiten jeweils 28. Eine zunächst breitere Korrektur verlängerte den zweiten Ausschnitt z. B. bei L26 um 3,4 %. Bei der gewählten Begrenzung stimmen alle protokollierten Größen beider Ausschnitte in 52 Kombinationen mit 8350df19 überein. Bei L20 bleiben im zweiten Ausschnitt 56 reine Paarübergänge und neun Rückpulse bei Eingang mit Rest null. Weitere Kurvenarbeit ist offen. Die Eingabedateien verbleiben außerhalb des Repositories.

**Kurze Zwischenbeschleunigung.** [ffab0011](https://github.com/Nibbels/Repetier-Firmware/commit/ffab0011bbd1f398a1283536328a049e41c901a8) erweitert die Unterdrückung kleiner Spitzen auf abfallende Ausgänge. Bei acht Schritten von 7.000 nach 6.900 Schritten/s verschwindet die Zwischenspitze von 7.031. Die berechnete Periodensumme steigt von 18.347 auf 18.365 Takte, entsprechend 1,125 µs bei 16 MHz. Bremsgrenze, Pause, Stop und druckbedingte Reduzierung behalten Vorrang. Der Test schützt auch den Fall einer Eintrittsrate gleich vMax und eine größere erwünschte Beschleunigung.

## Lokale Nachweise und Grenzen

Die 26 bisherigen Hostläufe, [Advance-Regression](../tests/task0044-advance.py), sechs Werksdefinitionen und acht EEPROM-Konfigurationen bestanden. Die neue Geradenprüfung scheitert beim Stand 8350df19 an den reinen Paargrenzen. [Tiefenprüfung](../tests/task0044-depth.py) mit 24/32/40/48 Plätzen, je 1.475 Serien und 1.202.000 metrischen G1 sowie insgesamt 34.848 Bremsfällen. Die 243 früheren Serien sind darin enthalten. Der Test der E-Bedarfsgrenzen besteht 243.634 interne Fälle, die Quellanker für 7b7110fd, 8350df19 und 4786d1f3 stimmen. Die neue Prüfsignatur enthält den zusätzlichen Zeiger auf das vorgemerkte Ziel. Vollständige gelinkte G1-Aufzeichnungen mit dieser Signatur fehlen noch.

| Board | 0044 Flash | 0044 statisches SRAM | Kombination mit 0043 | Mindestfehlbetrag |
|---|---:|---:|---:|---:|
| RF1000 | 244.576 B | 4.380 B | 248.368 B | 0 |
| RF2000 | 252.140 B | 4.523 B | 255.320 B vor Padding | 1.880 B |
| RF2000v2 | 252.100 B | 4.543 B | 255.280 B vor Padding | 1.840 B |
| RF2000-X44 | 247.208 B | 4.389 B | 250.650 B | 0 |

Alle vier lokalen nativen Builds mit Recovery für 4786d1f3 bestehen. Gegenüber e4c1f42c kostet die Projektion je 578 Byte Flash und kein statisches SRAM. Der [gelinkte Suffix-Test](../tools/task0044/task0044-linked.py) mit Wiederholung besteht auf allen vier Bildern. Höchster beobachteter Wert für X7/8 E0/1 J12 je 10.149 Takte für die Rückwärtsrechnung allein. Die Zeit für die neue Profilvorbereitung, der Timer1-Pfad und die gemeinsame Last sind zusätzlich zu prüfen.

Die getrennte Größenprobe verwendet den Firmwarebaum von [0043 b4437c31](https://github.com/Nibbels/Repetier-Firmware/commit/b4437c31ebc37355e4111cd8f09b1ca9408c1753) mit dem Firmwareunterschied von 7b7110fd zu 4786d1f3. Beim Übergang bleiben der Widerruf der DMS-Beobachtung bei Eintritt mit null und der entsprechende Widerruf vor der zweiten Kopie erhalten. Gemeinsamer lokaler Firmwarebaum `5c8b9df769e91b65a23998a9a0d84d32294bb00a`. RF2000 und v2 scheitern an der Größenprüfung. Obergrenze 253.440 Byte nach Abzug beider erforderlichen Reserven vor zusätzlichem Padding. Kein Entfall von Digit-CMP, SenseOffset oder Queue-Plätzen. Die Gesamtabnahme bleibt offen.

Für die nächste Entscheidung sind reale Nachfüllpausen, G1-Verarbeitung samt neuer Projektion, gleichzeitig laufende E- und DMS-Dienste, Stackreserve und Übergänge mit wechselnder XY-Steigung zu messen. Dabei 24, 32 und 40 Plätze unter derselben Last vergleichen. Die aktuellen Prüfungen ersetzen weder Integrations-CI noch die spätere Geräteprüfung.
