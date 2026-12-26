# Task0032 · Wechselnde ACK-Zeiten unter Bewegung und Heizlast

## Was sich gegenüber den bisherigen Läufen ändert

Die [bisherige Zeitprüfung](Task0032-point5.md#gemeinsames-programm-am-26-dezember-2026) setzte den Empfang jeder Bestätigung im Host 640 CPU-Takte hinter dem letzten wirklich übertragenen ACK-Byte an. Der [erweiterte Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/9f4ce8294a226d57dc2f184a201fd2e3fa37d2a7/research/task0032-ports/ack_phase.py) ändert diesen Abstand im laufenden Druck. Neue Sendezeitpunkte ändern den Ablauf auf dem simulierten AVR. Jeder Durchlauf berechnet alle Interrupts und die Arbeit im Hauptprogramm neu.

Die [Eingaben](https://github.com/Nibbels/Repetier-Firmware/blob/9f4ce8294a226d57dc2f184a201fd2e3fa37d2a7/research/task0032-ports/README.md) sind die [archivierte Viererprüfung #2988](Task0032-p0-ownership.md#gemeinsames-einzelprofil-am-26-dezember-2026) und die Beobachter aus [0e71ea8a](https://github.com/Nibbels/Repetier-Firmware/tree/0e71ea8a15103c89ce9c47b9260db9541e0947a2). Das gemeinsame RF2000-ELF hat SHA-256 `4d9df1aa1ee7299bbb3ae03a7d720a0e7e2b521ce3cb51d8ba35f0f36a251cdb`. Der Modus X19 On bzw. X44 Auto ist die einzige Änderung zwischen den beiden Druckern. X45 bleibt auf Auto.

## 640 verschiedene Empfangsverzögerungen

Jede Folge umfasst 256 G1 in Binary V2 mit 22 Byte von N15 bis N270 bei 250.000 Baud. Das Hostfenster mit 127 Byte fasst fünf vollständige Pakete. Der Platz für Auftrag j (ab null) wird erst beim Empfang seines vollständigen ACK freigegeben. Die zusätzliche Verzögerung in Takten ist `1 + ((257 × (j + k)) mod 640)` mit k = 0, 256 oder 512. Da 257 und 640 teilerfremd sind, kommen über die drei Versuche alle 640 Werte vor. Sie gelten für verschiedene Befehle. Es wurden weder alle 640 Zeitlagen pro Befehl noch alle Kombinationen geprüft.

**32 vollständige Abläufe aus 30 Zeitfolgen.** Bei X44 mit 90 mm/s und k = 256 sowie mit 98 mm/s und k = 512 fallen Sendeende und Schreibzugriff auf denselben Takt. Der Prüfer führt in diesen beiden Fällen beide Reihenfolgen bis zum Ende aus. Die Auswertung zählt jeden vollständigen Ablauf separat. In Summe ergeben sich 180.224 gelesene Bytes, 8.192 bestätigte und ausgeführte Befehle, 275.448 X-Anstiege einschließlich Vorlauf und 24.976 E-Nettoschritte. Die Queue erreicht 40 Plätze und wird vor dem Ende nie leer. Kein Byteverlust. Keine vorzeitige X-Flanke. Die größte zusätzliche Verzögerung einer X-Flanke beträgt 3.635 Takte. Für den ADC verbleiben mindestens 1.691 Takte.

**Warum beide Reihenfolgen zählen.** Bei 90 mm/s verschiebt sich genau eine Bestätigung um 64 Takte. Alle X- und E-Flanken bleiben zeitgleich. Bei 98 mm/s fällt das Ende von TX-Byte 411 auf Takt 8.225.536. Wird das Sendeende vor dem Schreibzugriff verarbeitet, bleiben gemessen mindestens 170 Takte bis zur 1.280-Takt-Grenze. In der umgekehrten Reihenfolge bleiben 375. Die Zeitpunkte von 197 Bestätigungen, 192 Sendestarts, 14.408 der 19.212 X-Flanken und 822 der 910 E-Pulse unterscheiden sich. Reihenfolge und Richtung der Bewegungsereignisse bleiben gleich. Beide Abläufe liefern 896 E-Nettoschritte. Dieses Beispiel zeigt die Auswirkung der Zeitlage im selben Programm. Es bestimmt nicht, welche Reihenfolge ein reales Board verwendet.

Alle Zeiten in CPU-Takten bei 16 MHz. „Mit Kredit“ prüft den frühestmöglichen Empfang an jeder bisherigen Auswahlmöglichkeit mit der bereits übertragenen Bestätigung. „1.280“ ist der kleinste Rest ab Byteende bis zur UDR-Lesung bei durchgehendem Zeichentakt. „Leitung“ verwendet jeweils die wirkliche Fertigstellung des übernächsten Zeichens einschließlich Sendepausen. Die drei Minima können an verschiedenen Stellen liegen. Overflow und PWM nennen die größten Zeiten bis Quittung bzw. erneutem Scharfschalten.

| Port | Segment mm | Soll mm/s | Mit Kredit | 1.280 | Leitung | Overflow | PWM | E-Saldo ≥ 2 im Betrag, längste Dauer bei gleichem Vorzeichen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| X19 | 0,20 | 100 | 125 | 183 | 183 | 1.043 | 589 | 5.423 |
| X44 | 0,20 | 100 | 212 | 235 | 235 | 1.027 | 681 | 5.423 |
| X19 | 0,20 | 99 | 7 | 293 | 293 | 1.033 | 618 | 5.499 |
| X44 | 0,20 | 99 | 4 | 146 | 146 | 1.016 | 672 | 5.500 |
| X19 | 0,20 | 98 | 121 | 131 | 131 | 1.074 | 555 | 5.502 |
| X44 | 0,20 | 98 | 123 | 170 | 170 | 1.090 | 585 | 5.500 |
| X19 | 0,20 | 90 | 125 | 299 | 299 | 1.052 | 691 | 5.377 |
| X44 | 0,20 | 90 | 146 | 178 | 178 | 1.012 | 772 | 5.377 |
| X19 | 0,0625 | 45 | 285 | 326 | 326 | 1.012 | 515 | 5.412 |
| X44 | 0,0625 | 45 | 214 | 294 | 406 | 972 | 564 | 5.409 |

**Extruder.** Bei 0,20 mm liegt die Position am STEP-Ausgang relativ zur bisherigen Basissumme zwischen −2 und +17 Schritten, bei 0,0625 mm zwischen −1 und +6. Der positive Anteil enthält den angeforderten Vorhalt. Gegen das Soll einschließlich Advance beträgt der größte Fehler in allen Fällen zwei Schritte. Ein einzelner Schritt bleibt bis zu 1.088.423 bzw. 4.706.840 Takte offen (68,03 bzw. 294,18 ms). Alle Läufe enden mit Vorhalt und Saldo null. Bei 0,20 mm sind jeweils 896, bei 0,0625 mm 280 E-Nettoschritte ausgegeben. Die [Zeitgrenze bis auf einen Schritt](Task0032-e-tracking.md) betrifft die bleibende Anforderung. Die Dauer des einzelnen Richtungsrests ist separat zu bewerten.

**Dienstreserve.** Mit dem [Gruppenverfahren](Task0032-point5.md#welche-wiederholungen-gedeckt-sind) für die tatsächlichen Aktivierungen, Anfahrt separat und 85 Dreiergruppen, I = 36 und vollem ECMP-Zuschlag liegen die bedingten Obergrenzen bei 22 bzw. 21 offenen Schritten. Der reproduzierbare Prüflauf rechnet vorsichtshalber mit R = 4.253. Für die beobachteten Profile bei 100 / 99 / 98 / 90 / 45 mm/s reicht die Forderung von zehn Prozent E-Dienstreserve je frei wiederholbarer Einzellinie bis I = 38 / 38 / 42 / 42 / 62. Für die 19 variablen Abläufe bei 99, 90 und 45 mm/s bestätigt die Nachrechnung mit R = 4.225 dieselben Saldogrenzen und ergibt I = 39 / 43 / 63. Das setzt dieselben gerundeten Bewegungsdaten und Mindestperioden voraus. Eine andere Kalibrierung kann beides ändern.

## Wann zwölf Takte und 215 Takte gleichzeitig zutreffen

Im [X44-Vergleich mit festen 640 Takten bei 90 mm/s](Task0032-point5.md#dauerlast-und-wiederanlauf) bleiben für Byte 1.870 bei einzeln verschiebbaren Bytes zwölf Takte. Bei lückenlosen Paketen und **denselben ausgewählten RX-Interrupts** sind es 215. Der Unterschied lässt sich aus den Auswahlzeitpunkten und den Quittungen bestimmen.

1. Die Auswahl für Byte i liegt 33 Takte vor der UDR-Lesung. War die vorangehende Auswahlmöglichkeit ungenutzt, muss dieses Byte strikt später fertig werden. Andernfalls wäre es bereits gewählt worden.
2. Für Byte k ab null in Paket j liegt die Untergrenze zusätzlich bei `ACK-Ende(j − 5) + 616 + 640k`. Vor dem sechsten Paket gilt als Startgrenze null. Eine zusätzliche Hostverzögerung wird hier zugunsten der früheren Ankunft weggelassen.
3. Bei unabhängigen Bytes ist auch das früheste vorige Byte plus 640 zu beachten. Für ein lückenloses Paket werden die Untergrenzen der 22 Bytes um jeweils 640k zurückgeschoben. Ihr Maximum und die Grenze aus dem vorherigen Paket bestimmen den frühesten Anfang. Die nachfolgenden Bytes liegen jeweils 640 Takte auseinander. Der Prüfer fordert für jedes Byte, dass beide Untergrenzen spätestens bei der wirklichen Ankunft liegen und dass die Auswahl erst danach oder gleichzeitig erfolgt.

Bei 99 mm/s und k = 0 bleiben für X19 und X44 mit festgehaltenen Auswahlen 293 und 233 Takte. Die sieben und vier Takte aus der Tabelle erlauben eine andere erste Auswahl oder rechnen mit lockereren Ankunftsgrenzen. Die präzisere Rechnung gilt nur für dieselben Auswahlen. Kein Wert ist eine Garantie für andere Empfangsfolgen.

Am Beispiel X44 mit 99 mm/s und k = 0 liegt die letzte Auswahlmöglichkeit vor dem langen Abstand bei Takt 12.140.261. Für Byte 2.253 setzt die gröbere Rechnung eine mögliche Fertigstellung bei 12.140.262 an. Bis zur UDR-Lesung bei 12.141.538 vergehen dann 1.276 Takte. Tatsächlich war Byte 2.252 erst bei 12.139.851 fertig. Bei mindestens 640 Takten Abstand kann das Folgebyte dann frühestens bei 12.140.491 eintreffen. Genau dort trifft es ein. Damit bleiben 233 Takte. Auch bei gemeinsamer Verschiebung der Bytes unter Beibehaltung der RX-Auswahlen ergibt der [Paketprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/9f4ce8294a226d57dc2f184a201fd2e3fa37d2a7/research/task0032-ports/ack_phase.py) 233 Takte.

## Verarbeitung der Bestätigungen im Millisekundentakt

Der Host gibt vollständige Bestätigungen erst am nächsten strikt späteren Vielfachen von 16.000 CPU-Takten weiter. Die zehn vollständigen Läufe umfassen 56.320 Bytes, 2.560 Befehle und 85.412 X-Anstiege. Kein Empfangsverlust und keine vorzeitige Leerfahrt. Die kleinste ADC-Reserve beträgt 1.691 Takte, die größte zusätzliche Verzögerung einer X-Flanke 3.644 Takte. Für alle Tabellenzeilen stimmen der kleinste Rest zum übernächsten Zeichen und der kleinste Rest zur starren Grenze von 1.280 Takten überein.

| Soll mm/s | Segment mm | Gemessen X19 | Gemessen X44 | Mit Kredit X19 | Mit Kredit X44 |
|---|---:|---:|---:|---:|---:|
| 100 | 0,20 | 231 | 268 | 6 | 112 |
| 99 | 0,20 | 56 | 159 | 56 | 143 |
| 98 | 0,20 | 479 | 233 | 61 | 59 |
| 90 | 0,20 | 297 | 421 | 128 | 214 |
| 45 | 0,0625 | 439 | 406 | 271 | 214 |

**Engster gemessener Fall in diesem Modell.** Bei X19 und 99 mm/s benötigt Byte 4.284 ab null 1.224 Takte bis zur Lesung. Auf Timer1 entfallen 550, auf PWM 557, auf den Timer0-Überlauf 80, auf das Hauptprogramm vier und auf den RX-Eintritt bis UDR 33. Die Reserve beträgt 56 Takte (3,5 µs). Dieser Fall bleibt auch bei lückenloser Paketgrenze bestehen. Ein Prozent weniger Sollvorschub wäre hier ungünstiger als der Ausgangswert.

## Vergleich der fünf Sollvorschübe

Jeder Sollvorschub wurde mit beiden Portbelegungen und denselben fünf Zeitfolgen geprüft. Zu den zehn [früheren Läufen mit festem Abstand](Task0032-point5.md#dauerlast-und-wiederanlauf) kommen 32 mit wechselndem Abstand und zehn mit Abfrage im Millisekundentakt. Die **52 vollständigen Simulationsläufe** ergeben 292.864 gelesene Bytes, 13.312 bestätigte und ausgeführte Befehle, 446.272 X-Anstiege einschließlich Vorlauf und 40.432 E-Nettoschritte. Reine Wiederholungen mit zusätzlicher Beobachtung zählen nur einmal. Alle Läufe beendeten die Bewegung mit korrekter E-Summe, ohne vorzeitiges Leerlaufen und ohne Byteverlust.

Die X-Spanne zeigt das kleinste und größte Mittel über N17 bis N269 einschließlich der Segmentübergänge. Die vier rechten Spalten enthalten jeweils das Minimum der UART-Reserve in CPU-Takten über alle Abläufe einer Zeile. „Frei“ erlaubt beliebige Ankunftsphasen an den beobachteten Interruptmöglichkeiten ohne das Sendefenster. Negative Werte kennzeichnen eine Lücke in dieser Abschätzung. Die Spalten „Mit Kredit“ und „Frei“ sind bedingte Rechnungen. Beide setzen die beobachtete Vorgeschichte bis zur jeweiligen Empfangsmöglichkeit voraus.

| Soll mm/s | Segment mm | Läufe | X-Mittel mm/s | 1.280 | Leitung | Mit Kredit | Frei |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100 | 0,20 | 10 | 31,65–31,96 | 183 | 183 | 6 | −150 |
| 99 | 0,20 | 10 | 30,84–30,91 | 56 | 56 | 4 | −11 |
| 98 | 0,20 | 11 | 31,36–32,14 | 131 | 131 | 59 | −147 |
| 90 | 0,20 | 11 | 30,17–30,57 | 178 | 178 | 12 | −294 |
| 45 | 0,0625 | 10 | 14,48–14,54 | 294 | 326 | 214 | 111 |

**Entscheidung für den nächsten Test.** Für 0,20 mm ist 98 mm/s der günstigste Prüfpunkt nach der kleinsten Reserve mit Sendefenster (59 Takte). Von den vier Vorschüben bei dieser Segmentlänge hat 100 mm/s die größte direkt gemessene Mindestreserve (183 Takte). Der frühere Vorschlag von 99 mm/s bezog sich auf feste ACK-Zeiten. Bereits der Wechsel zum Millisekundenmodell macht diesen Wert zum engsten gemessenen Fall. Bei 0,0625 mm bleibt 45 mm/s die separate Referenz. Die tatsächliche mittlere X-Geschwindigkeit bei kurzen Segmenten liegt deutlich unter dem Soll. Aus keinem der Abschläge um 1, 2 oder 10 Prozent folgt eine allgemeine Zeitgarantie. Die Geschwindigkeitsgrenzen bleiben unverändert.

**Nachprüfung mit neu berechneten Interrupts.** Die [neun Paketfenster bei 98 und 99 mm/s](Task0032-98.md#ergebnis-am-empfang) umfassen beide offenen Stellen. Bei X19 lässt sich die Reserve von 56 Takten an Byte 4.284 durch diese Verschiebungen nicht weiter verringern. Bei X44 und k = 0 verlagert sich das Minimum von Byte 2.253 auf 2.252 und fällt auf zwei Takte. Für 98 mm/s sind 61 Takte bei X19 und 59 bei X44 jetzt auch in vollständigen Abläufen beobachtet. Die Tabelle oben bleibt auf die ursprünglichen 52 Läufe beschränkt.

## Wiederanlauf und Gültigkeit der Nutzdaten

Der [Empfängertest](../../tests/serial-recovery.inc) prüft in Binary V1 und V2 einen beschädigten ersten G1 bei fünf offenen Aufträgen am Überlauf von 65535 auf 0. Die Anfrage lautet `Resend:65536`. Alte N65535 und vorgezogene N1 werden verworfen. Nach 64 Synchronisationsbytes folgen die unveränderten N0 bis N4. Alle 160 bzw. 175 Aufteilungen vor, zwischen und nach den Bytes passieren. Jeder Auftrag erreicht mit seinen X-, E- und F-Werten einmal den Befehlsverteiler im Test. Der Test hält die Uhr fest und ergänzt die [getakteten Wiederanläufe](Task0032-point5.md#fünf-offene-befehle-unter-heizlast).

Der [Hostvertrag](../../docs/communication.md) verlangt die unveränderten Originale des offenen Fensters und den Ausschluss alter Daten aus früheren Sitzungen oder Zählerumläufen. Ein fremdes gültiges Paket mit derselben 16-Bit-Nummer ist auf der Leitung nicht unterscheidbar. Das einzelne `ok` nach einer Wiederholungsanforderung bestätigt keine Bewegung. Die [frühere Serverprobe](Task0032-server-host.md) belegt ausgewählte Abläufe. Die hier verwendeten Hostzeiten sind Modellannahmen.

## Integrationsnachweis vom 26. Dezember 2026

[Die übernommenen Tests](https://github.com/Nibbels/Repetier-Firmware/commit/cdc154548174d6f26fe04340e1bf295b7807bfc0) und [PR #309](https://github.com/Nibbels/Repetier-Firmware/pull/309) wurden mit einem gemeinsamen Push auf [9b6cb964](https://github.com/Nibbels/Repetier-Firmware/commit/9b6cb964735b47afbda15afed25a17e8fe996e81) geprüft. Alle drei Workflows waren erfolgreich. Die [Simulation #1945](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51936775748) enthält zwei aktive Jobs für 3.200.000 Operationen des Vergleichstakts und 1.440 Zeilen der Kostenuntersuchung. Die zusätzlichen Lastversuche oben sind separate Diagnosen mit dem archivierten Programm.

| Lauf | Artefakt | Byte | SHA-256 des geprüften ZIP |
|---|---|---:|---|
| [Arduino #2989](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51936775730/job/160578022993) | [17909380874](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51936775730/artifacts/17909380874) | 91.899.277 | `13c0ada2dd10c40e06dda2abf6f4d2d51837a0c64ee345e71faa74fa8f5b39e2` |
| [Native #1425](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51936775764/job/160578023199) | [17909465530](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51936775764/artifacts/17909465530) | 31.460.804 | `29fb7ada1c3cec549f3f5c0da1712353adcdf1a60dd6dc78e1360ac8a4152899` |

- Unter den 259 Hostprüfungen sind die 335 neuen Aufteilungen des seriellen Wiederanlaufs zusätzlich zu 328 bestehenden Fällen. Die [ADC-Prüfung](../../tests/temperature-sensors-replay.py) kontrolliert je Lesepfad 1.048.576 Umrechnungen auf RF1000 und RF2000 einschließlich identischer Rohwerte, ungültiger Messungen und Änderungen. Die [Reglerprüfung](../../tests/temperature-control-replay.py) ergänzt Zeitstempel und Sensorwechsel in den 200 / 212 / 200 Fällen.
- Der integrierte [Porttest](../../tests/eeprom-port-cuts.cpp) prüft 664.512 Schreibabbrüche und 140.544 blockierte Schreibvorgänge auf den vier Profilen. Der vollständige lokale Durchlauf mit `--exhaustive` prüft alle 256 Werte jedes tatsächlich geschriebenen Bytes und damit 35.979.264 Unterbrechungen sowie dieselben 140.544 Schreibfehler. Beide Läufe umfassen ein gesperrtes Bett und einen gespeicherten Grenzwert von 85 °C. Entweder bleibt der Grenzwert exakt erhalten oder die Freigabe erlischt. Ein unsicherer Portblock kann auf Werkseinstellungen mit X19 Aus zurückfallen. Die Prüfung umfasst jeweils eine Änderung und einen Fehler. Sie garantiert keine unterbrechungsfreie Versorgung einer angeschlossenen Pumpe.
- Alle acht Builds bestanden jeweils 36 Recovery-Fälle. Der [erneute Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-inputs.py) umfasst 512 Abhängigkeitsdateien und sechs Gegenproben. Die Unterschiede zwischen den beiden Bauwegen sind für alle Boards zugeordnet. Im Vergleich zum jeweiligen Vorgänger #2988 bzw. #1424 sind alle 16 ELF- und HEX-Dateien **bytegleich**. Auch alle vier Arduino-Disassemblierungen stimmen ab dem Inhalt nach dem temporären Pfad überein. Deshalb bleiben die [bereits gesicherten Eingaben](Task0032-p0-ownership.md#verifizierte-eingaben-und-archiv) die Referenz. Keine doppelte Archivierung.
- Die [strenge P0-Nachprüfung](../../tools/task0034/global-a73-evidence.py) des fertigen Arduino-Archivs mit `--linked --require-p0-proof` bestätigt 48 von 48 Bedingungen und 364 Gegenproben. Gegenüber dem eingebetteten Bericht weicht ausschließlich der Archiv-Hash ab. Die [unabhängige IRQ-Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-h3-irq.py) bestätigt die geprüften Pfade und je zehn Gegenproben pro Board. Der bedingte freie SRAM nach Stack liegt bei 735 / 577 / 557 / 720 Byte in der Reihenfolge RF1000 / RF2000 / RF2000v2 / gemeinsamer RF2000. Die P0-Aussage gilt für die geprüften Softwarebedingungen der Heizungsabschaltung. Hardwareabnahme und vollständige Timer1-Laufzeitschranke bleiben offen.
