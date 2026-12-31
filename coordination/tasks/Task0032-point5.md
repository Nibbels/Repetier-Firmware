# Task0032 · Entscheidung zu Punkt 5

Die [Fortsetzung mit wechselnden Hostzeiten](Task0032-ack-phase.md) prüft denselben Einzel-Extruder mit beiden Portbelegungen. Die [neue Rechnung zum Extruder](Task0032-e-tracking.md) trennt den dauerhaft möglichen einzelnen Richtungsrest von der Zeit bis zum Abbau größerer Rückstände.

## Gemeinsames Programm am 26. Dezember 2026

**Stand für den Einzel-Extruder.** Beide [Drucker](Task0032-rf2000-single.md#ein-programm-für-beide-drucker-am-26-dezember-2026) verwenden dasselbe Programm. In den folgenden AVR-Simulationen unterscheiden sich nur die gespeicherten Portmodi X19 On bzw. X44 Auto. X45 bleibt auf Auto. Der Simulator hält die Heizfreigabe aktiv und führt die echten Empfangs-, Bewegungs-, PWM-, ADC- und Überwachungsroutinen aus. Die Ergebnisse begründen keine allgemeine Freigabe für eine Geschwindigkeit, andere Kalibrierungen oder Hardware.

### Dauerlast und Wiederanlauf

Zehn Folgen mit je 256 G1 in Binary V2 (N15 bis N270) bei 250.000 Baud ergeben 56.320 empfangene Bytes und 2.560 bestätigte Aufträge. Jedes Sendefenster fasst fünf ganze Befehle zu 22 Byte. Es wird erst nach dem tatsächlichen ACK auf der Leitung wieder frei. Kein Lauf leert die Bewegungswarteschlange vor dem Ende. Die mittlere X-Geschwindigkeit bezieht sich auf den inneren Abschnitt N17 bis N269, einschließlich der Übergänge, und unterscheidet sich deutlich vom programmierten Vorschub.

Alle Reserven in CPU-Takten bei 16 MHz. „Frei“ lässt die Phase des nächsten Bytes in der beobachteten Abfolge von Empfangsmöglichkeiten offen. „Mit Kredit“ berücksichtigt zusätzlich belegte Empfangszeitpunkte und bereits übertragene Bestätigungen. „Gemessen“ ist der kleinste Abstand zwischen der UDR-Lesung für Byte i und dem tatsächlichen Empfangsende von Byte i+2. Dieser Wert enthält etwaige Sendepausen. Eine Reserve von null würde nicht genügen.

| Port | Segment mm | Soll mm/s | X-Mittel mm/s | Frei | Mit Kredit | Gemessen | Overflow bis Quittung, max. | PWM bis erneuter Freigabe, max. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| X19 | 0,20 | 100 | 31,88 | −150 | 217 | 299 | 1.205 | 489 |
| X44 | 0,20 | 100 | 31,87 | −83 | 122 | 297 | 991 | 609 |
| X19 | 0,20 | 99 | 30,84 | 36 | 124 | 447 | 951 | 585 |
| X44 | 0,20 | 99 | 30,91 | 67 | 283 | 448 | 1.045 | 505 |
| X19 | 0,20 | 98 | 32,07 | 60 | 143 | 371 | 913 | 503 |
| X44 | 0,20 | 98 | 32,10 | 46 | 143 | 183 | 980 | 522 |
| X19 | 0,20 | 90 | 30,55 | 71 | 269 | 458 | 1.072 | 583 |
| X44 | 0,20 | 90 | 30,43 | −294 | 12 | 215 | 1.186 | 584 |
| X19 | 0,0625 | 45 | 14,51 | 111 | 298 | 393 | 919 | 539 |
| X44 | 0,0625 | 45 | 14,54 | 146 | 214 | 395 | 867 | 512 |

Legt man stattdessen für jedes Byte unabhängig von Sendepausen exakt 1.280 Takte ab Empfangsende an, bleibt beim X44-Lauf mit 99 mm/s ein Minimum von **304** Takten (Byteindex 4.002, 976 bis zur Lesung). Der kleinste gemessene Abstand zum tatsächlichen übernächsten Byte tritt bei Index 400 auf und beträgt 448 Takte. Für die anderen neun Läufe stimmen die Minima beider Auswertungen überein.

Bei 100 mm/s reicht die Rechnung mit freier Phase in beiden Einstellungen nicht aus. Im tatsächlichen Lauf ging kein Byte verloren. Der Vorschlag von 99 mm/s für die 0,20-mm-Folge galt nur bei festem ACK-Abstand. Der [Vergleich mit wechselnden Antwortzeiten](Task0032-ack-phase.md#vergleich-der-fünf-sollvorschübe) legt 98 mm/s als nächsten Prüfpunkt nahe. Der Vergleich der Kreditspalte bei X19 zeigt, weshalb eine pauschale Reduktion um 1 % keine Zeitgarantie liefert. 45 mm/s bleibt der Prüfpunkt für 0,0625 mm. Keine Änderung der Geschwindigkeitsgrenzen im Druckkern.

**Vergleich von 1, 2 und 10 % Abschlag.** Bei 98 mm/s ist die gemittelte Bewegung sogar etwas schneller als bei 100 mm/s, aber die kleinste gemessene Reserve des X44-Laufs fällt auf 183 Takte. Bei 90 mm/s bleiben mit Kredit auf X44 rechnerisch nur 12 Takte übrig. Die Empfangspause ist dort besonders ungünstig ausgerichtet. Für Byte 1.870 (ab null) vergehen tatsächlich 1.065 Takte bis zum Lesen. Davon entfallen 617 auf Timer1, 333 auf PWM, 80 auf Timer0-Overflow, 33 auf den Empfang und zwei auf das Hauptprogramm. Es bleiben gemessen 215 Takte. Die 12 Takte stammen aus der konservativen Rechnung für dieselbe Auswahlmöglichkeit. Ein niedrigerer Sollwert ist deshalb kein Ersatz für die gemeinsame Zeitprüfung.

In den zehn Läufen sind alle 85.412 X-Anstiege einschließlich Vorlauf einer programmierten Periode zugeordnet. Ab dem zweiten Anstieg jedes Laufs unterschreitet kein Abstand die programmierte Periode. Die größte zusätzliche Verzögerung beträgt 3.479 Takte. Für den ADC bleiben nach Auslesen des High-Bytes mindestens 1.691 Takte bis zum nächsten Ergebnis. Beim Extruder stehen höchstens zwei Schritte aus. Die 0,20-mm-Läufe enden je mit 896 Nettoschritten aus 910 Pulsen und maximal 17 Schritten Vorhalt, die kurzen Läufe mit 280 aus 290 und maximal sechs. Am Ende sind Saldo und Vorhalt null.

Für die [Zeitannahmen im regulären Queue-Betrieb](#wann-die-interruptgrenzen-gelten) erhält der gemeinsame Build 3.963 Takte bis zur Auswahl des E-Dienstes und 262 weitere für Eintritt und Dienst. Die Summe beträgt 4.225. Die Dauerlastrechnung verwendet zusätzlich konservativ die frühere Obergrenze von 4.253. Mit den [Gruppenannahmen](#extruder-und-advance-unter-dauerlast-am-22-dezember-2026) und 36 Timer-Ticks beträgt die bedingte Saldogrenze 22 Schritte bei 0,20 mm und 21 bei 0,0625 mm. Der Nachweis erfasst alle fünf EEPROM-Stellen mit jeweils vier zusätzlichen Takten. Timer0 bleibt unter den dokumentierten Voraussetzungen bei höchstens 14.266 von 16.384 Takten bis zur Overflow-Quittung. Die drei PWM-Grenzen von 3.489, 3.446 und 1.875 bleiben jeweils unter 4.032.

**Zwei Befehle nach einer Pause.** Nach 32 Aufträgen zu je 18 Byte bestimmt die Auswertung für jedes zulässige erste Empfangsende im jeweiligen Zeitfenster den ersten möglichen Lesezeitpunkt. Ein zweiter vollständiger Lauf sendet N33 und N34 lückenlos am kritischsten gefundenen Zeitpunkt. Damit ist der erste Empfang nach der Pause im untersuchten Fenster abgedeckt. Die 35 Folgebytes wurden an diesen sechs Startpunkten geprüft.

| Soll mm/s | Erstes Byte fertig bei Takt X19 / X44 | Rest bis zur Grenze, beide | Höchster E-Saldo, beide |
|---|---:|---:|---:|
| 10,0 | 5.373.629 / 5.373.628 | 44 | 6 |
| 9,9 | 2.883.371 / 2.883.350 | 109 | 5 |
| 9,8 | 4.587.485 / 4.587.491 | 199 | 5 |

Alle sechs Läufe enden nach 123 E-Nettoschritten mit ausgeglichenem Saldo. Timer0 benötigt höchstens 1.023 Takte bis zur Overflow-Quittung, PWM höchstens 580 bis zur erneuten Freigabe.

### Fünf offene Befehle unter Heizlast

Die [Servermessung](Task0032-server-host.md) liefert das Format und die Daten der 256 Binary-V1-Zeilen. Der Simulator vergleicht den vollständigen SHA-256 und verwendet daraus N16 bis N63, jeweils 19 Byte mit X, E und F3600. Hostzeiten, Portwahl und Fehler sind Eingaben des Modells. Die Messung des realen Servers wurde dafür nicht wiederholt.

Nach 32 quittierten G1 stehen N48 bis N52 zusammen aus. Die 95 Byte bleiben beim Host reserviert. Fehlt N48, erkennt die Firmware die Lücke an N49 und leert 57 Byte aus dem Ring. Bei beschädigter N48 sind es 76. Die Auswertung zählt alle UDR-Zugriffe einschließlich der später verworfenen Bytes. Das einzelne `ok` nach `Resend:48` erlaubt keinen neuen Auftrag. Der Host sendet nach der vollständigen Antwort 64 Nullbytes und alle fünf Originalzeilen erneut. Erst die nummerierte Quittung für N52 öffnet die letzte Gruppe. Für die zusätzliche Störung stehen vor der richtigen Wiederholung noch zweimal 64 Nullbytes mit gültiger, aber alter N47 bzw. vorgezogener N49.

Wertepaare in der Reihenfolge **X19 On / X44 Auto**. Die Zeitreserven folgen derselben Berechnung wie oben. Für die Wiederholung wird der früheste Zeitpunkt aus den tatsächlich vollständig gesendeten Antworten und der Zeichenfolge hergeleitet. Die separate zusätzliche Wartezeit des Hostmodells wird der Mindestreserve nicht gutgeschrieben.

| Störung bei N48 | RX / TX in Byte je Lauf | Frei | Mit Kredit | Gemessen |
|---|---:|---:|---:|---:|
| Ganze Zeile fehlt | 1.052 / 353 | 74 / 209 | 298 / 298 | 460 / 508 |
| Falsche Prüfsumme | 1.071 / 375 | 12 / 65 | 298 / 298 | 585 / 622 |
| Lücke, dann N47 und N49 | 1.218 / 353 | −16 / −18 | 272 / 298 | 312 / 488 |
| Lücke, Wiederholung erst bei 0,8 s | 1.052 / 353 | 168 / 146 | 168 / 217 | 460 / 392 |

Je Lauf wurden alle 48 Befehle genau einmal angenommen, ausgeführt und abgeschlossen. Einschließlich Vorlauf ergaben sich 3.617 X-Anstiege, netto 829 X-Schritte, null Z-Schritte und 210 E-Nettoschritte. Vorhalt und E-Saldo enden bei null. Der größte ausstehende Saldo ist zwei. Ohne Wartephase bleiben N47 und N48 mit 4.167 Schritten/s verbunden. Dabei entstehen 224 E-Pulse. Bei der späten Wiederholung läuft die Queue bei Takt 10.524.888 bzw. 10.520.670 leer. Vor dem Wiederanlauf ist E vollständig abgebaut. Vier Anlaufplätze gehen der neuen N48 voraus. Der Übergang erfolgt mit null Schritten/s und insgesamt 238 E-Pulsen. In allen acht Läufen bleiben Overflow bei höchstens 1.072 und PWM bei höchstens 583 Takten. Kein ADC-Ergebnis geht verloren. Die unabhängige Auswertung verwirft in jedem Lauf zwölf manipulierte Datensätze.

### Stoppen am Ende und während der Wiederholung

| Fall | Aufträge vor Stopp | Queue | Letztes RX-Zeichen bis Eintritt bzw. Fehlermeldung im RAM, Takte | Bis beide Heizpins LOW, Takte |
|---|---:|---:|---:|---:|
| M112 als N53 nach ACK 52 | 37 | 34 | 67.176 / 67.279 | 67.199 / 67.302 |
| USART-Rahmenfehler am ersten Wiederholungsbyte | 32 | 29 | 321 / 828 | 677 / 1.184 |

Zu Beginn war der Hotend-Pin HIGH und die Heizfreigabe gültig. Der Beobachter verfolgt beide Pins bis LOW, die Tastwerte bis null und die Sperre von Timer3. Der Abstand beginnt beim simulierten RX-Abschluss des letzten Zeichens, also ohne Wartezeit im Host oder auf einem USB-Kabel. 67.302 Takte entsprechen rund 4,21 ms und 1.184 Takte 74 µs. Das sind Beobachtungen bis zum Abschalten der Heizpins. Mechanischer Stillstand, Abkühlzeit und eine obere Schranke für beliebige Eingaben sind damit nicht nachgewiesen.

**Grenze des Protokolls.** M112 wird hier nach erfolgreicher Wiederaufnahme angenommen. Im noch offenen Wiederholungsfenster darf der [Empfänger](../../Repetier/GCodeInput.cpp) den erwarteten Auftrag nicht durch einen Sonderbefehl ersetzen. Ein serielles M112 in diesem Fenster ist kein zugesicherter Sofortstopp. Alte N47 und vorgezogene N49 wurden abgewiesen. Eine alte, inhaltlich andere N48 mit gültiger Prüfsumme nach einem Zählerumlauf ist anhand der Nummer allein nicht unterscheidbar. [Beleg mit dem Server und Gegenprobe](Task0032-server-host.md). Die acht Wiederanläufe halten auch bei pauschal 1.280 Takten pro Byte dieselben gemessenen Minima ein. Für den gesamten Übertragungsweg bleiben die Aktualität der Antwort, weitere Hostabläufe und zeitlich abweichende Interruptfolgen offen.

**Wiederholung.** Die [Diagnoseprogramme mit Fallliste und Eingaben](https://github.com/Nibbels/Repetier-Firmware/tree/19d59e7a2935e2463474551195a918671887de58/research/task0032-ports) kombinieren die Beobachter aus [0e71ea8a](https://github.com/Nibbels/Repetier-Firmware/tree/0e71ea8a15103c89ce9c47b9260db9541e0947a2) mit dem aktuellen Portmodell. Alle Ergebnisse in diesem Abschnitt stammen aus ergänzenden lokalen Rechnungen bzw. Ausführungen. Der [reguläre Prüfstand](Task0032-p0-ownership.md) hält die zugehörigen Eingaben fest. Die älteren Abschnitte unten behandeln frühere Programme.

## Gestörte Übertragung beim RF2000 Solo am 22. Dezember 2026

**H2, ein offener Befehl.** Der [Test auf dem AVR-Simulator](https://github.com/Nibbels/Repetier-Firmware/blob/a38500d4ec47201eedc51d539f6d9d121fc6c0c0/tools/task0032-single-recovery.py) nutzt das unveränderte [Solo-Programm](Task0032-rf2000-single.md#herkunft-und-wiederholung) mit Heizlast, Advance und Mesh. Alle vier Jobs des [Vergleichs #16](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51022808105) bestanden. Im [Solo-Test](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51022808105/job/157526851132) sendet der simulierte Host nach dem vollständigen `ok 33` einen G1 mit einem gekippten Bit im letzten Fletcher-Byte. Bei der Ablehnung stehen noch 24 Einträge in der Bewegungswarteschlange. Während der Fehlerantwort bewegt sich X weiter.

Erst nach der vollständigen Antwort mit `Error:Wrong checksum`, `Resend:34` und `ok` sendet der Host 31 Nullbytes und die unveränderte Originalzeile N34. Das alleinstehende `ok` gibt keinen neuen Auftrag frei. Alle 661 RX- und 268 TX-Bytes stimmen. Jeder der 34 Binary-V2-Befehle wird genau einmal angenommen, nummeriert bestätigt, ausgeführt und aus der Queue entfernt. Beide Reihenfolgen bei gleichzeitigem TX-Schreibzugriff und Zeichenende ergeben dieselben Prüfwerte. Alle zehn Gegenproben pro Zeitpunkt schlagen wie erwartet an.

| Beginn der Wiederholung nach der Antwort | Übergang N33 auf N34 in X-Schritten/s | E vor / zurück | Heizfreigaben | Beginn des letzten E-Pulses nach dem endgültigen Queue-Ende in Takten |
|---|---|---|---:|---:|
| 40 µs | 1.523 ohne Halt | 134 / 11 | 6 | 10.882 |
| 300,612 ms | 0, Neustart aus dem Stand | 141 / 18 | 6 | 16.142 |
| 600,612 ms | 0, Neustart aus dem Stand | 141 / 18 | 9 | 16.052 |

**Leere Queue und ruhender Extruder sind zwei verschiedene Zeitpunkte.** Bei verspäteter Wiederholung steigt die X-Periode in N33 von 10.506 auf 47.338 Takte. Die Queue wird bei Takt 6.420.180 leer. Erst 13.599 Takte später (0,850 ms) beginnt der letzte E-Puls vor dem Neustart. Bis zur erneuten Übertragung sind Advance und E-Rückstand wieder null. In der langen Pause erneuert die Firmware danach noch dreimal die Heizfreigabe. N34 beginnt bei null und erreicht maximal 697 X-Schritte/s.

An den simulierten Ausgängen zählen wir jeweils 432 vorbereitete und 272 weitere X-Schritte sowie netto 119 reguläre und vier zusätzliche E-Schritte aus ECMP. Kein X-Puls unterschreitet die programmierte Periode. Advance und E-Rückstand enden bei null. In diesen drei V2-Folgen benötigt die Timer0-Überlaufquittierung höchstens 1.020 Takte, das Neusetzen des PWM-Vergleichs höchstens 531. Bis zum Lesen des UART-Datenregisters vergehen höchstens 635 von 1.280 Takten. Die 645 Takte Reserve gelten nur für diese Versuche. Die Heizfreigabe läuft nie ab, die Zahl der Watchdog-Bedienungen stimmt mit den abgeschlossenen Heizzyklen überein.

### Abgleich mit dem Serverformat

Die [Servermessung mit Version 1.4.18](Task0032-server-host.md) zeigte 64 Nullbytes und G1 in Binary V1. Zwei **lokale Ergänzungen** zum CI-Test verändern nur Übertragung und Beobachter. Die drei Startvorgaben bleiben gleich. Die Wiederholung beginnt frühestens 640 Takte nach Ende der Antwort, im zweiten und dritten Fall bei Takt 8.000.000 bzw. 12.800.000.

- V2 mit 64 Nullbytes ergibt 694 RX-Bytes. Alle sechs Durchläufe bestehen, die kleinste Reserve bleibt bei 645 Takten.
- V1 mit 64 Nullbytes ergibt 729 RX-Bytes. Die gleichen X- und E-Koordinaten werden mit F600 übermittelt. Jeder der drei Durchläufe hat eine eindeutige TX-Reihenfolge. Der letzte E-Puls vor dem Neustart beginnt 13.612 Takte nach dem Leerlaufen. Die Endsalden und die Zahl der Heizfreigaben entsprechen der Tabelle. Die kleinste Reserve von 320 Takten liegt bei N27, vor dem Fehler. Während der Wiederholung selbst bleiben mindestens 800 Takte. Auch diese beiden Varianten bestehen jeweils 30 Gegenproben.

Zur Wiederholung für V1 den [19-Byte-Aufbau](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-v1-bridge.py) mit Maske `0x01cd`, N1 bis N34, G1, X, E und F600 verwenden. Die 646 fehlerfreien Eingabebytes haben SHA-256 `10234d7c0d3c1778b126c1fbc54521ebad62351464ceff4d94b7fb1c76446b69`. Die Längenprüfung, der dekodierte Feldsatz, die Ringposition und die Wiederholungsgrenze folgen der jeweiligen Rahmengröße. Die Sollgeschwindigkeit bleibt 10 mm/s.

**Grenze des Nachweises.** Das kontrollierte Leerlaufen prüft keinen Not-Halt. Der Host hält genau einen Auftrag offen und bewahrt das Original. Mehrere offene Zeilen, alte Antworten und der [reale Server unter Last](Task0032-rx-recovery.md#nächste-entscheidung) bleiben gesondert zu prüfen. Die terminalen Pfade für UART-Fehler und Ringverlust bleiben unverändert. Für Solo fehlen insbesondere der [vollständige P0-Abgleich des konkreten Programms](Task0032-rf2000-single.md#registerzugriffe-und-heizfreigabe), die unabhängige Prüfung und der [Nachweis der Pumpenversorgung mit dem vorgesehenen Programm](Task0032-rf2000-single.md#wasserkühlung-am-solo). Keine Hardwarefreigabe.

## Gemeinsamer Zeitnachweis am 22. Dezember 2026

**H2 für den RF2000 mit einem Hotend.** Der [Vergleich #15](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51017102206) verbindet die Bewegung mit UART, Timer0, ADC, Hauptprogramm und Heizfreigabe. Solo ist das erste Ziel, X44 die Kontrolle. Die [Programme und das Prüfmodell](Task0032-rf2000-single.md#herkunft-und-wiederholung) sind unverändert. Der [Ablauf](https://github.com/Nibbels/Repetier-Firmware/blob/246320f2fb2b6719dc15e8c2dbc05db543e457ae/.github/workflows/task0032-single.yml) bindet die Quellstände und prüft beide Firmwaredateien. Keine Änderung an Tempo oder Puffern.

### Fristen auf der regulären Warteschlange

Die [Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/246320f2fb2b6719dc15e8c2dbc05db543e457ae/tools/task0032-single-timer.py) verwendet den Ablaufgraphen jedes Programms, die Kurve des Hauptprogramms und den [Zuschlag für EEPROM-Zugriffe](Task0032-irq-pacing.md#gegenprobe-mit-zusätzlicher-eeprom-wartezeit). Für die [Schritte innerhalb einer Warteschlange](Task0032-irq-pacing.md#timer0-und-eeprom) gelten die dort angegebenen Voraussetzungen. Dazu zählen eine feste E-Wartezeit von 36 bis 254 Timer-Ticks ohne kurzen Altabschnitt, keine frühere Fristverletzung und keine direkte Bewegung, Pause oder Eigentumsübergabe. Die Rechnung umfasst bereits laufende Interrupts und die Rückkehr aus verschachtelten Aufrufen. Sie berücksichtigt bis zu fünf PWM-Aufrufe einschließlich der Anteile für Tasten, ADC, Kompensation und Heizung.

| Obergrenze in CPU-Takten | Solo | X44 | Frist |
|---|---:|---:|---:|
| Timer0-Überlauf bis Quittierung | 14.266 | 14.398 | < 16.384 |
| COMPB-Flag bis Neusetzen, 0 / 1 / 2 Vorgänger | 3.489 / 3.446 / 1.875 | 3.489 / 3.474 / 1.955 | < 4.032 |
| COMPA-Flag bis Rückkehr bei eingeschaltetem E-Dienst | 4.225 | 4.253 | [Bedingungen für den E-Dienst](Task0032-response-debt.md#voraussetzungen-und-herleitung) |

Für den Überlauf kommen zum ermittelten Maximum höchstens 28 Takte hinzu. Für die drei COMPB-Fälle sind es 13, 16 und 19 Takte. Auch die Ausschlüsse weiterer Interrupts müssen mit diesen zusätzlichen Kosten gültig bleiben. Beim Solo bleiben 2.118 Takte bis zur Überlauffrist und mindestens 543 bis zur PWM-Frist.

### Empfang während der Bewegung

Die [fünf Druckfolgen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51017102206/job/157507533094) enthalten jeweils 256 Befehle mit 5.632 Byte auf der Leitung. Angegeben sind Sollgeschwindigkeiten in mm/s und Zeitwerte in CPU-Takten bei 16 MHz. Die ersten drei Zeitspalten sind zunehmend genauere Untergrenzen für die Empfangsreserve auf der jeweiligen Ausführung. Die vierte verwendet die tatsächlich beobachteten Ankünfte und rechnet ebenfalls mit zwei unmittelbar folgenden Zeichen. Die letzte Spalte misst die größte zusätzliche Zeit bis zur X-Flanke gegenüber der programmierten Periode.

| Profil, Segment, Soll | Freie Phase | Mit belegten RX-Zeitpunkten | Zusätzlich mit Hostkredit | Beobachtet bei 1.280 Takten | X-Zusatz |
|---|---:|---:|---:|---:|---:|
| Solo 0,20 mm, 100 | -150 | -150 | 218 | 301 | 3.062 |
| Solo 0,20 mm, 99 | 61 | 68 | 214 | 349 | 3.385 |
| Solo 0,0625 mm, 75 | 92 | 92 | 298 | 410 | 2.594 |
| Solo 0,0625 mm, 45 | 141 | 141 | 141 | 444 | 1.888 |
| X44 0,20 mm, 100 | -24 | 25 | 204 | 307 | 3.363 |

Bei allen fünf Läufen blieb die Bewegungswarteschlange bis zum regulären Ende gefüllt. Jede der 37.382 beobachteten X-Flanken einschließlich des vorbereiteten Vorlaufs wurde ihrer Periode zugeordnet. Ab der zweiten Flanke jeder Folge kam keine vor Ablauf der programmierten Periode. Die Spitze der Zusatzzeit beträgt 3.385 Takte bei einem Segmentwechsel. Sie kann bei 99 mm/s größer sein als bei 100 mm/s. Die beiden negativen Tabellenwerte bezeichnen fehlende Deckung der jeweiligen Annahme. Kein Zeichen ging verloren.

Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/246320f2fb2b6719dc15e8c2dbc05db543e457ae/tools/task0032-single-joint.py) betrachtet alle Zeitpunkte, an denen der AVR nach höher priorisierten Interrupts, Sperren und der Pflichtinstruktion nach SEI oder RETI den RX-Vektor wählen kann. Bei anfangs leerem Empfang und mindestens 640 Takten zwischen zwei fertigen Zeichen gilt für den Abstand g zum vorigen Zeitpunkt und die bisherige Wartezeitgrenze D die folgende Rechnung.

1. War der vorige Zeitpunkt frei, kann das nächste Zeichen frühestens einen Takt später fertig geworden sein. Die Wartezeit ist höchstens `g − 1`. Wurde dort ein Zeichen bedient, sind es höchstens `D + g − 640`. Die erste Spalte nimmt immer das Maximum beider Möglichkeiten. Die zweite verwendet die tatsächliche Belegung. Ein virtueller Zeitpunkt bei −1 deckt den Anfang ab.
2. Für den Hostkredit zählen nur vollständige Bestätigungen auf der Leitung. Bei 127 Byte passen fünf Befehle zu 22 Byte oder sieben zu 18 Byte. Das erste Zeichen des nächsten Befehls kann frühestens 616 Takte nach dem erforderlichen ACK fertig sein. Je Folgezeichen kommen mindestens 640 Takte hinzu. Zusätzliche Hostwartezeit wird nicht gutgeschrieben. Ein `wait` gibt keinen Kredit frei.
3. Der Zugriff auf UDR ist 33 Takte nach Auswahl abgeschlossen. Es muss `D + 33 < 1280` gelten. Gleiche Zeitpunkte zählen als verfehlt. Der Prüfer gleicht jedes Zeichen mit der ersten tatsächlich möglichen Auswahl ab und zählt in jedem Wartefenster verschachtelte Interrupts genau einmal. Dazu kommen je 32.768 unabhängige Vergleiche für freie und belegte Zeitpunkte.

**Solo bei 100 mm/s.** Ab Takt 3.538.891 vergehen bis zur Auswahlmöglichkeit 1.397 Takte. Davon entfallen 365 auf das Hauptprogramm, 395 auf Timer1, 557 auf PWM und 80 auf den Überlauf. Mit dem UDR-Zugriff ergäbe sich eine Überschreitung um 150 Takte. An dieser Stelle wäre der 31. Befehl der Folge (N45) an der Reihe. Das ACK für den 26. Befehl (N40) endet erst bei 3.778.176, das erste Zeichen kann frühestens bei 3.778.792 eintreffen. Das Fenster ist damit ausgeschlossen.

**X44 bei 100 mm/s.** Bei 15.990.763 wurde bereits Byte 3.069 ausgewählt, gezählt ab null. Der vorangehende freie Zeitpunkt war 15.990.758. Das Folgebyte kann frühestens bei 15.991.399 fertig sein. Bis zum Lesen bei 15.992.068 sind das höchstens 669 Takte. Die scheinbare Überschreitung um 24 Takte setzt einen ungenutzten RX-Zeitpunkt voraus.

### Heizlast und Wiederanlauf

[Die Wiederanlaufprüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51017102206/job/157507532967) umfasst 19 Fälle mit 28 Ausführungen und 60 erkannten Gegenproben. Bei 34 und 38 Befehlen zu 18 Byte ergeben sich je Ausführung 612 bzw. 684 gelesene Zeichen. Durch die vorgegebenen Sendepausen kann die Queue vor dem Ende bis zu zweimal leer werden. Diese Wartezeiten zählen gesondert. Bei gefüllter Queue beträgt der größte Zusatz zur programmierten X-Periode 1.987 Takte auf Solo und 2.001 auf X44.

Die kleinste Empfangsreserve mit Hostkredit beträgt 21 Takte auf Solo und 202 auf X44. Beim engsten Solo-Fall ab Takt 6.422.182 entfallen von 1.259 Takten bis zum Lesen 365 auf das Hauptprogramm, 227 auf Timer1, 554 auf PWM, 80 auf den Überlauf und 33 auf RX. Es bleiben rund 1,31 µs. Die [bereits untersuchten Ankunftsphasen](Task0032-response-debt.md#zwei-befehle-ohne-sendelücke) bleiben eigene Tests.

Über Druckfolgen und Wiederanläufe hinweg vergingen höchstens 1.212 Takte bis zur Überlaufquittierung und 616 bis zum Neusetzen des PWM-Vergleichs. Die ADC-Lesungen waren mindestens 1.691 Takte vor dem nächsten Wandlungsergebnis abgeschlossen. In jedem Lauf stimmten die Anzahlen der abgeschlossenen Temperaturprüfungen, Watchdog-Bedienungen und Heizfreigaben überein. Die kleinste beobachtete Restlaufzeit der Heizfreigabe betrug 4.918 Timer3-Ticks.

**Grenze des Nachweises.** Die Timergrenzen sind bedingte Rechnungen. Die UART-Rechnung gilt für Ausführungen mit den geprüften Abständen, Belegungen und Kreditbedingungen. Andere Ankünfte können die Ausführung selbst verändern. Allgemeine Abdeckung aller Bewegungs- und Interruptzustände, gestörter Übertragung, Abbremsen, Fehlerpfade und Messungen am Gerät bleiben offen. Punkt 5 bleibt offen.

## Extruder und Advance unter Dauerlast am 22. Dezember 2026

**H1 für die geprüften Folgen.** Im [Paarlauf #14](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51000853193/job/157453363219) stimmen nach allen drei Folgen von je 256 Befehlen die Nettoschritte. Saldo und Vorlauf enden jeweils bei null. Die [Programme](Task0032-rf2000-single.md#herkunft-und-wiederholung) und ihre Geschwindigkeiten bleiben unverändert. Es gelten weiterhin die [Dienstvoraussetzungen](Task0032-response-debt.md#voraussetzungen-und-herleitung) einschließlich der bedingten COMPA-Antwort. Die zehn Prozent Reserve beziehen sich auf die E-Pulsleistung.

| Profil, Segment, Soll | Nettoschritte / Pulse | Vorlauf beobachtet / Grenze | Größter Betrag des Saldos beobachtet / Grenze | Längster Abschnitt ab zwei Schritten gleichen Vorzeichens in Takten |
|---|---:|---:|---:|---:|
| Solo 0,20 mm, 99 mm/s | 896 / 910 | 17 / 17 | 2 / 22 | 5.377 |
| Solo 0,0625 mm, 75 mm/s | 280 / 290 | 6 / 27 | 2 / 32 | 5.394 |
| X44 0,20 mm, 100 mm/s | 896 / 912 | 17 / 17 | 2 / 22 | 5.379 |

Die Messwerte kommen aus der AVR-Simulation mit Advance ohne ECMP-Zusatz. Die Grenzen bei I = 36 kalkulieren bis zu einen Zusatzpuls je Basisschritt ein. Kürzeste gemessene Zeiten in Takten über die drei Läufe waren 31 HIGH, 2.527 LOW, 2.558 zwischen steigenden Flanken und 2.784 vom Setzen der Richtung bis zur Flanke.

**Zusätzliche lokale Vergleiche am gleichen Solo-Programm.** In allen drei Fällen waren höchstens zwei Schritte offen. Am Ende waren Saldo und Vorlauf null. Die [bestehende Empfehlung für kurze Segmente](Task0032-rf2000-single.md) bleibt bestehen.

| Segment, Soll | Nettoschritte / Pulse | Größtes festes I bei vollem Zusatz und einzeln wiederholbaren Segmenten |
|---|---:|---:|
| 0,20 mm, 100 mm/s | 896 / 910 | 39 |
| 0,0625 mm, 45 mm/s | 280 / 290 | 63 |
| 0,11 mm, 100 mm/s | 493 / 505 | 127 |

### Welche Wiederholungen gedeckt sind

Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/20e500a19c88100d2cc66d15a3de571d381b7848/tools/task0032-single-debt.py) liest die aktivierten Profile, ordnet jede Buchung der zugehörigen X-Flanke zu und prüft jeden inneren Abstand gegen die scharfgestellte Periode und `T = ceil(16.000.000 / maximumRate)`. Für die Rechnung muss jede Wurzel einschließlich Eintritt im jeweiligen Geschwindigkeitsbereich bleiben. Ausgehend von null genügt für L das größte abgerundete Produkt `maximumRate × leadGain / 65.536`. `trackLead` rundet nur beim Abbau auf und überschreitet dabei den bisherigen Vorlauf nie.

Die Anfahrt zählt separat. Die übrigen 255 Profile bilden 85 feste Dreiergruppen. Jede ganze Gruppe darf unter den gleichen Profilgrenzen beliebig oft und in beliebiger Reihenfolge auftreten. Bei der Verkettung wird weder Zeit zwischen Segmenten gutgeschrieben noch der Rückstand zurückgesetzt. Die Dreiergruppe ist eine Rechengrenze. Sie ändert keine Bewegungsplanung. Für jede vollständige Gruppe und für die separate Anfahrt muss der Bedarf höchstens 90 Prozent des Dienstes aus den inneren Abständen belegen. Die [bisherige Rechnung für Übertrag und Spitze](Task0032-response-debt.md#voraussetzungen-und-herleitung) läuft zusätzlich über jedes Teilstück bis zur einzelnen Buchung. So ist auch eine Spitze erfasst, die vor einem Gruppenwechsel beginnt und danach endet.

| Größtes festes I mit 10 % Reserve | Voller Zusatz einzeln / Dreiergruppen | Gültige automatische Kompensation einzeln / Dreiergruppen |
|---|---:|---:|
| Solo 99 | 39 / 51 | 136 / 159 |
| Solo 75 | keines / 205 | 82 / 254 |
| X44 100 | 42 / 54 | 143 / 164 |

I bezeichnet den kalibrierten Mindestabstand in Timer0-Ticks. Die Rechnung umfasst 36 bis 254. Beim kurzen Solo-Profil mit 75 mm/s genügt die volle Zusatzrechnung für frei wiederholbare Einzelsegmente selbst bei 36 nicht. Das ist kein beobachteter Schrittverlust. Die letzte Spalte setzt bei jeder Buchung [0 bis 419.430 Q23-Einheiten](Task0032-ecmp-rounding.md) und einen ohne Rücksetzung fortgeschriebenen Rest voraus. In jedem Fenster mit m berührten Buchungen ist der Betrag der signierten Zusatzsumme durch `m/20 + 1` begrenzt. Die Restdifferenz kostet höchstens einen Puls pro Fenster. Bei wechselnder Richtung können deutlich mehr gegenläufige Pulse anfallen. Die Abschätzung gilt für den Saldo. Ohne diese Voraussetzungen gilt die volle Rechnung.

Der [Wiederanlauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51000853193/job/157453363135) mit ECMP ergibt für die Achtersegmente bei Rate höchstens 1.523 und Verstärkung 573 jetzt L ≤ 13 und Betrag des Saldos ≤ 19. Bei I = 36 dauert der explizit angeforderte Abbau auf Solo höchstens 138.006 Takte, auf X44 höchstens 138.594. In 19 Wiederanlauffällen mit 28 Ausführungen unter Heizlast wurden je nach Länge alle 123 bzw. 137 Nettoschritte ausgegeben. Der größte beobachtete Betrag war sechs, die längste zusammenhängende Phase ab zwei Schritten gleichen Vorzeichens 13.785 Takte. Minima in Takten waren 31 HIGH, 2.522 LOW, 2.553 zwischen steigenden Flanken und 2.753 für die Richtung. Alle 60 Gegenproben wurden abgewiesen, darunter zu kurze Pulse und zu kurze Wartezeiten nach Richtungswechsel. 525.600 zusätzliche Fenstervergleiche decken dichte Abschnitte mit Rücklauf und Bewegung ohne E ab. Die Prüfung umfasst für beide Programme und jeden untersuchten I-Wert die rechnerische Grenze und einen Takt zu wenig.

Zur Wiederholung den [Ablauf #14](https://github.com/Nibbels/Repetier-Firmware/blob/20e500a19c88100d2cc66d15a3de571d381b7848/.github/workflows/task0032-single.yml) mit den dort gebundenen Quellen und Prüfwerkzeugen verwenden. Für die zusätzlichen Solo-Vergleiche den vollständigen Durchlauf mit Frame-Index null und den Argumenten `v2-100 6000`, `v2-75 2700` und `v2-20k 6000` ausführen. Beim letzten Vergleich wurden die Rohdaten des vollständigen Durchlaufs lokal mit `sustained` nachgeprüft.

**Offen bleiben** die Übertragung auf andere Bewegungen und Kalibrierungen, die durchgehende Einhaltung der Zeitannahmen, die mechanisch zulässige Abweichung und das Alter eines einzelnen Gegenschritts ohne Abbauanforderung. Keine Hardwarefreigabe.

## Stand auf #2985 am 22. Dezember 2026

**Die beiden P0-Nachweise sind abgeschlossen.** [Registerzugriffe und Heizfreigabe](Task0032-p0-ownership.md) ergeben 48 von 48 Bedingungen mit 340 Gegenproben. Die vier Standardprogramme bleiben bytegleich mit #2984. Der [zusätzliche Solo-Vergleich](Task0032-p0-ownership.md#solo-und-x44) prüft beide Ein-Hotend-Programme getrennt. Für die positive Heizfreigabe bleiben bei beiden 305 Takte Reserve.

Punkt 5 bleibt wegen der [gemeinsamen Abschlussbedingungen](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) offen. Als Nächstes sind die Voraussetzungen für den Extruderdienst und die Zeitgrenzen unter Bewegung gemeinsam zu belegen. Die Geschwindigkeitsvorgaben bleiben unverändert.

## Stand auf #2984 am 22. Dezember 2026

**Punkt 5 bleibt offen.** [Die Abschaltrechnung](Task0032-response-debt.md#abschaltung-der-vier-standardprogramme) ergänzt je Standardprogramm eine P0-Bedingung. [#2984, #1420 und #1940](Task0032-response-debt.md#vier-standardprogramme) sind erfolgreich. P0 bestätigt 40 von 48 Bedingungen. Pro Programm fehlen die vollständige Zuordnung der Schreibzugriffe und die davon abhängige Zeitprüfung bis zur Heizfreigabe. Die [Datumsänderung](Task0032-response-debt.md#datumswechsel-und-bindung-an-das-programm) ist für jedes Programm einzeln geprüft.

[Zwei lückenlos gesendete Befehle nach der Pause](Task0032-response-debt.md#zwei-befehle-ohne-sendelücke) bestätigen 9,8 mm/s als zusätzlichen Prüfpunkt für Solo und X44. Die [Grenze für den Extruderrückstand](Task0032-response-debt.md#e-saldo-mit-wechselndem-vorlauf) gilt für die beschriebenen Folgen und Voraussetzungen. Kein pauschaler Geschwindigkeitsabzug. [H1 bis H4](Task0032-response-debt.md#was-den-abschluss-noch-verhindert) bleiben offen. Keine Hardwarefreigabe.

## Stand auf #2982 am 21. Dezember 2026

**Punkt 5 bleibt offen.** [Die Standardprüfungen](Task0032-stack-resume.md#vier-standardprogramme) bestätigen 36 von 48 P0-Bedingungen. Der erweiterte Stacknachweis lässt rechnerisch mindestens 565 Byte frei. Die Firmwaredateien der vier Standardprogramme sind je Bauweg unverändert. Drei Bedingungen je Board und die unabhängige Prüfung stehen aus.

Beim [Wiederanlauf mit einem Hotend](Task0032-stack-resume.md) bleiben im knappsten untersuchten Solo-Fall 21 Takte. Für den gewählten Vorlauf helfen 2 Prozent Tempoabzug mehr als 10 Prozent. Beim X44 schneidet der Ausgangswert am besten ab. Beim [kontinuierlichen Angebot mit 0,20-mm-Segmenten](Task0032-stack-resume.md#kontinuierlicher-nachschub-mit-020-mm-segmenten) hat 99 mm/s in beiden Profilen die größte gemessene UART-Reserve bei verschobener Ankunft des ausgewählten Befehls. Daraus leiten wir keine allgemeine Tempogrenze ab. Die [übernommenen Regressionen](Task0032-stack-resume.md#übernommene-regressionen) ergänzen die regulären Tests. [H1 bis H4](Task0032-stack-resume.md#offene-bedingungen) verlangen weitere Nachweise. Keine Hardwarefreigabe.

## Stand auf #2980 am 21. Dezember 2026

**Priorität für den ersten Teststand.** Kleine, begründete Tempoabstriche sind zulässig. Spitzenleistung kann warten. Die [Vorschubvergleiche und zusätzlichen Prüfungen](Task0032-speed-reserve.md) belegen eine bedingte Reserve beim Extruderdienst. Die Fristen für Empfang und Abschaltung bleiben unverändert.

[Die drei regulären Prüfgruppen und der Binärvergleich](Task0032-irq-pacing.md#ci-und-binärvergleich-auf-2980) bestätigen 32 von 48 P0-Bedingungen. Start und Sprungtabellen, die Reihenfolge der terminalen Abschaltung sowie die getrennten Interruptkosten sind für jedes der vier Programme erneut belegt. Vier Punkte je Board bleiben offen. Die [UART-Phasenprüfung](Task0032-irq-pacing.md#was-aus-169-und-93-takten-folgt) erklärt die 76 Takte. Die [Timer0-Grenzen](Task0032-irq-pacing.md#timer0-und-eeprom) setzen bestimmte Bewegungs- und Interruptzustände voraus.

**Punkt 5 bleibt offen.** Für H1 fehlen unter anderem die Grenzen dynamischer E-Rückstände und die endgültige Pulsgruppierung. H2 verlangt den gemeinsamen Zeitnachweis auch für die übrigen zulässigen Lastkombinationen. H3 umfasst die verbleibenden P0-Bedingungen mit unabhängiger Prüfung. Für H4 stehen die abschließende Prüfung der Werkzeuge und die Übergabe aus. Keine Hardwarefreigabe.

## Stand auf #2978 am 21. Dezember 2026

[Die drei regulären Prüfgruppen](Task0032-ci-runtime.md) bestätigen die unveränderten acht Programme und die umfangreicheren Prüfungen des E-Treibers. P0 bleibt bei 20 von 48. H1 bis H4 sind offen.

- [Einzelne E-Schritte und Abschaltpfade](Task0032-service-checks.md) unterscheiden die Wartezeit bis zur Freigabe von der Zeit bis zum ersten Puls. Die seriellen Heizerausgänge und der Stack sind auf zusätzlichen Pfaden geprüft. Die gemeinsame Reaktionszeit und die indirekten Registerzugriffe bleiben offen.
- [Die unterbrochene Anlieferung](Task0032-restart.md) erklärt die sechs Auffälligkeiten, die zusätzliche X-Lücke und den E-Rückpuls. Der Zeitpunkt, ab dem der Host weiterliefern kann, beeinflusst die Bewertung.
- [Die umgekehrte Vorschubwirkung](Task0032-low-depth.md) bleibt reproduzierbar. Die Gegenproben mit längeren Fenstern verschlechtern einzelne Folgen. Der geschützte Anfang der Queue, die bisherigen Bewegungsgrenzen und die Übertragungsregeln bleiben erhalten.

## Stand auf #2977 am 21. Dezember 2026

[Die neue Nachschubregel und die Vergleiche mit #2976](Task0032-filter.md) ergänzen H1 und H2. Ein einzelner gegenläufiger E-Auftrag bleibt im langen RF1000-Beispiel über 1.540 X-Schritte offen. Der zusätzliche Interruptvergleich bestätigt die heutigen Kosten je Ereignis und lässt die gesamte Timer1-Laufzeit offen. Die Sprungtabellen und 117 direkten Registerschreibstellen je Board stimmen relativ zum Vorgänger überein. Alle sieben offenen Einzelbedingungen je Board bestehen fort. P0 bleibt bei 20 von 48.

## Stand auf #2976 am 21. Dezember 2026

Das [aktuelle Hostinventar](Task0032-ci-runtime.md) ist bestätigt. Die gemeinsame Prüfung `reviewedHostInventory` ist jetzt erfüllt. Alle sieben offenen Einzelbedingungen je Board bestehen fort. Die [E-Flanken](Task0032-horizon.md) und die [Schrittzeiten bei hoher Belegung](Task0032-step-times.md) ergänzen H1 und H2. Keine Freigabe.

## Stand nach #302 am 20. Dezember 2026

[Die neuen Vergleiche](Task0032-print-flow.md) ersetzen die Durchsatzbewertung durch die tatsächlich gefahrenen X-Abstände, die Wartezeit bei voller Queue und die Reaktion auf Übertragungsfehler. Für den weiteren Ausbau sind gleichzeitige G1- und Interruptkosten entscheidend. Die unteren Lastversuche bleiben historische Belege. Einzelne E-Reste bei Sendepausen behalten die vereinbarte Semantik.

## Stand nach #300 und #301 am 20. Dezember 2026

**Vorgabe vom 20. Dezember.** Maßgeblich sind der möglichst schnelle und gleichmäßige Druck, korrekte Rückmeldungen bei voller Queue und die sichere Reaktion auf Fehler bei 250.000 Baud. Rechnungen mit 20.000 B/s sind Lastversuche. Die weiter unten festgehaltenen historischen Zielvergleiche begründen keine geforderte Dauerrate.

[Integrationsnachweise, Archiv und gemeinsames Zeitfenster für G1 und Interrupts](Task0032-integration-2954.md). Bei 0,2 mm pro G1 und F6000 erreichen die acht langen V1- und V2-Vergleichsfenster 28,38 bis 29,77 mm/s. Für den [V2-Fall mit nominell 20.000 B/s](Task0032-integration-2954.md#v2-bei-20000-bs-und-f6000) bei 0,11 mm erreichen die vier Boards im mittleren Quittungsfenster 3.996 bis 4.209 B/s. Die weiter unten aufgeführte V1-Serverfolge besitzt eine andere Segmentlänge und Vorgabegeschwindigkeit.

**Der reproduzierte Byteverlust beim letzten physischen E-Warten ist behoben; Punkt 5 bleibt insgesamt technisch offen.** [#300](https://github.com/Nibbels/Repetier-Firmware/pull/300) ist bei [86be2fd4](https://github.com/Nibbels/Repetier-Firmware/commit/86be2fd4733372f949532f8330575ade98598ae8) integriert. [#301](https://github.com/Nibbels/Repetier-Firmware/pull/301) ist bei [2776ff9f](https://github.com/Nibbels/Repetier-Firmware/commit/2776ff9fa2173a129adfd73756faa02ba337a3c4) integriert; sein Baum und beide Eltern entsprechen dem geprüften Testmerge 67dfd05e.

Die erste integrierte Canonical-Wiederholung [#2953](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50586341407) erreichte zweimal ausschließlich das frühere 60-Minuten-Joblimit im letzten Replay; Native #1389 und Simulation #1909 waren grün. [a8ccf704](https://github.com/Nibbels/Repetier-Firmware/commit/a8ccf704d3a0b89a9efc15d030996fe2ae566db9) erhöht ausschließlich dieses Workflowlimit auf 90 Minuten. Der exakte Push [#2954](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50597711526), [#1390](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50597711507) und [#1910](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50597711508) ist vollständig grün. Beide geprüften Archive nennen `a8ccf704`, enthalten keine Fehler; ZIP-SHA-256 sind `b576c500…c04f8b` und `144864e1…3234`, das kanonische Archiv enthält exakt die vier qualifizierten ELF-Prüfsummen.

| Teilprüfung | Belegtes Ergebnis | Verbleibende Grenze |
|---|---|---|
| Letztes E-Warten | Auf #2943 und #2947 ging Byte 3 auf allen vier Boards verloren. [#301](Task0032-queued-e-wait.md) liest während des aktiven Wartens weiter; 40/40 kanonische RX-Kontrollen behalten jedes Byte. Erster Wartewert 1.000, weitere offene Wiederholungen 1.280 Takte. | Modellierter verknüpfter Code, keine reale USB- oder Druckermessung. |
| RX-Phasen und IRQ | [Acht Jobs mit zusammen 72.024 Kombinationen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50583509964) passieren. Die späteste erste Lesung benötigt 1.220 von 1.280 Takten; keine geprüfte Phase erreicht 1.280, kein Byte fällt aus. | Endliche vorbereitete/geplante Folgen; kein allgemeiner Beweis für jede Interruptfolge. |
| E-Summe und Bewegung | Der vorzeichenbehaftete Rest wird über Sendepausen fortgeführt. Held-Step-Neustart und M400 passieren. In den [400 Z/E-Vergleichen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50601729241) bleiben die Bewegungsbilanzen gleich. Zeitwerte und Wartezähler ändern sich. `nominalDebtRetries` sinkt in Fall 2 auf RF2000 3.130→3.129, X44 3.127→3.126 und v2 3.219→3.218. | Größere dynamische Rückstände und mechanisch sichtbare Abweichungen sind nicht freigegeben. Keine Korrektur nach Druckende oder Motor-Aus. |
| Ressourcen | Flash 246.630/253.636/253.596/248.432 Byte, also +866/+988/+988/+854. Statischer SRAM-Verbrauch 5.591/5.723/5.743/5.591 Byte, verfügbar vor dem Stapelansatz 2.601/2.469/2.449/2.601 Byte. Bedingt frei bleiben 786/639/619/773 Byte. Kleinste Anwendungsreserve: 316 Byte auf RF2000. | Kein zusätzlicher Ressourcenpuffer abgeleitet. |
| H3/P0 | Die vorhandenen Heizungs- und Abschaltprüfer laufen auf den neuen Eingaben. | Berechneter Status bleibt 19/48; unabhängige Gesamt- und Hardwareabnahme offen. |

Der [vollständige V1-Lauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50585772783) verarbeitet je Board 4.864 Byte mit unveränderter E-Endsumme, zeigt dabei den Einfluss der Rückmeldungen auf den Nachschub.

| Board | Empfang gesamt in B/s | Bis letztes ACK in B/s | Empfang Mitte in B/s | Schnellste 32 Zeilen in B/s | G1-Eigentakte Mitte |
|---|---:|---:|---:|---:|---:|
| RF1000 | 4.008,58 | 3.936,04 | 4.310,31 | 5.640,49 | 3.846.814 |
| RF2000 | 3.996,49 | 3.920,84 | 4.297,97 | 5.664,88 | 3.886.240 |
| RF2000v2 | 3.906,63 | 3.838,27 | 4.162,84 | 5.405,79 | 4.058.897 |
| RF2000-X44 | 4.013,71 | 3.938,05 | 4.336,82 | 5.723,54 | 3.835.425 |

Die Einsparung durch wiederverwendete geprüfte G1-Ziele und Vorschübe ist messbar. Die Advance-Regel bleibt: einen einzelnen vorzeichenbehafteten E-Rest über eine Pause verrechnen, keine Fehler anhäufen, auf explizite Anforderung vollständig ausgleichen und nach Druckende oder Motor-Aus keine neue Korrekturbewegung starten. Repository-Quellen genügen für diesen Entwicklungsstand; keine Pakete, README-, Veröffentlichungs- oder Hardwarefreigabe.

## Prüfung der Abschlussbedingungen auf #2943

**Punkt 5 bleibt technisch offen.** Der [Durchsatztest](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50562899274) verfehlt das Ziel auch im mittleren Teil der Fahrt. Für P0 sind 19 von 48 Kriterien positiv. Die Tests sichern den Befund und die Grenzen der Rechnung. Sie geben keine Hardware frei.

### H1 · Ein E-Mikroschritt und die Endsumme

**Entscheidung vom 20. Dezember.** Für eine Sendepause im laufenden Druck bleibt der einzelne E-Mikroschritt im bestehenden Saldo. Keine zusätzliche Frist und kein neuer Richtungswechsel beim Wechsel der Anzeige auf „Bereit“. Entscheidend sind die richtige Bilanz bei Fortsetzung, keine Fehleranhäufung und kein sichtbarer Layerversatz. Nach Druckende oder Motor-Aus verlangt der Eigentümer keine spätere Korrektur. Ein explizit angeforderter vollständiger Ausgleich behält seine bestehende Semantik. Diese Toleranz gilt für den einzelnen Richtungswechsel. Sie legt keine zulässige Höhe für größere, dynamische Rückstände fest.

Die Verrechnung kostet gegenüber #2943 weder zusätzliche Takte noch Flash oder SRAM. Eine zeitgesteuerte Korrektur könnte die vorhandene Leerlaufmeldung verwenden. Sie müsste die erneute Bewegungsfreigabe, die Behandlung eines inzwischen eingetroffenen Auftrags und die Übergabe an Pause, Stop und Abschaltung regeln. Ohne relevanten Nutzen für einen einzelnen Schritt entfällt dieser zusätzliche Pfad. Ein Zahlenvergleich für die verworfene Variante liegt nicht vor.

Der [Summenprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/557e0d6df905d35184b540d534fb15cc413dd3c9/tools/task0032-e-sum.py) verwendet die unveränderten gemeinsamen C++-Quellen mit nachgebildeten Registern und einem gültigen, aktiven Extruder. Er prüft während der Ausführung die Gleichung

**Gebuchte Basisschritte einschließlich Korrekturen = ausgegebene Nettoschritte + offener Saldo − Advance-Vorlauf.**

Ein neuer Vorlauf ändert den Saldo um genau dieselbe Differenz. Ein Puls verändert die Nettoausgabe und den Saldo entgegengesetzt. Bei Vorlauf null kann ein offener Gegenimpuls mit einem neuen Vorwärtsschritt verrechnet werden. Fordert der nächste Auftrag ebenfalls einen Rückschritt, werden beide ausgeführt. Beim erfolgreichen expliziten Abschluss sind Vorlauf und Saldo null.

- Bei 256 und 280 Schritten/mm bleiben nach je 4.096 gleichen Folgen 8.193 Nettoschritte bei 8.192 Soll. Nach dem Abschluss sind es genau 8.192. Ein weiterer Abschluss erzeugt keinen Puls. Je Kalibrierung bestanden außerdem 100.000 wechselnde Buchungen und Vorlaufänderungen.
- [Die drei verknüpften M400-Fälle](Task0032-planner-cost.md#ausstehender-rückschritt) bestätigen den Abbau unter Last. Das ACK kann vor dem letzten Puls eintreffen. Der reguläre Druckabschluss und das direkte Abschaltkommando M84 ohne Zeitparameter warten ebenfalls auf alle Ausgänge. Die Prüfung dieser Aufrufstellen ersetzt keinen vollständigen Ablauf jeder Bedienfolge.
- **Bewusste Grenze beim Abschalten.** Ein direkter Aufruf von `inhibit(MotorsDisabled)` mit Saldo −1 meldet und verwirft den Schritt. Ein danach leerer Saldo beweist keine korrekte Endsumme. Die automatische Abschaltung nach Inaktivität und die direkte Panelabschaltung können die Motoren ohne den Wartepfad abschalten. Der [Quelltest](https://github.com/Nibbels/Repetier-Firmware/blob/376af4b92ea00fd3a7901221adc3d6c955298481/tools/task0032-e-off.py) prüft den Leerlauf, die Zeitgrenze und den Abschaltpfad mit leerer Queue, inaktivem Paneljog und nachgebildeten Ein- und Ausgängen. Das Ergebnis der [16 Kombinationen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50564451031) hängt vom vorherigen Ausgleich ab. Ohne ihn stehen zwei Sollschritten drei ausgegebene Nettoschritte gegenüber. Mit vorherigem Ausgleich stimmen alle Summen. Der Test setzt den Eingangszustand und bildet keine elektrische Bewegung nach. Sicherheitsabschaltungen bleiben vorrangig. Die Prüfung misst keine Rotorbewegung oder Schichtlage.

**Bedingte Dienstgrenzen.** Der [Prüfer für #2943](https://github.com/Nibbels/Repetier-Firmware/blob/557e0d6df905d35184b540d534fb15cc413dd3c9/tools/task0032-point5/queue_e_2943.py) übernimmt die [Annahmen der Saldenrechnung](#e-dienst-bei-beliebig-langen-folgen-von-warteschlangensegmenten) einschließlich festem Werkzeug, intaktem Timer, gleicher Kalibrierung, einem Slot je Aufruf und der bedingten COMPA-Bedienung. Ohne Advance reichen bei bis zu zwei Pulsen höchstens 26.881 Takte. Für Advance gelten folgende hinreichende Grenzen.

| Ganze E-Basisschritte je Primärschritt | ECMP | Zusatzbedingung | Betrag des Saldos |
|---|---|---|---:|
| bis 1/15 | bis 419.431 Q23-Einheiten | keine zusätzliche Profilgrenze | ≤ L + 5 |
| bis 1/27 | bis 100 % | keine zusätzliche Profilgrenze | ≤ L + 5 |
| bis 5/38 | wie oben für 5 % bzw. 100 % | mindestens 38 Slots, Profilwurzeln höchstens 15.000 bzw. 8.000 | ≤ L + 6 |

L ist der maximale Vorlauf. Für die letzte Zeile bleibt die Restzeit aller Vergleiche erhalten. Auch die wiederverwendeten und Ruheperioden erfüllen die Untergrenze. Bei N beitragenden Slots fallen zwei Randintervalle weg. Unter den übrigen sind höchstens ⌈(N−2)/38⌉ letzte Slots ohne Mindestdauer. Damit ist N ≤ 3 + t/M mit M = 37/38 der Mindestperiode in Takten.

Der [Kurzsegmenttest](https://github.com/Nibbels/Repetier-Firmware/blob/557e0d6df905d35184b540d534fb15cc413dd3c9/tools/task0032-v1-density.py) prüft den vollständigen 256er-Datenstrom und alle 32 Rundungsphasen. Für gleichbleibende Anforderungen von 1/256 mm E je Segment, mindestens neun Slots, Q16-Verstärkung bis 160 und fortgeführten Rest ergibt sich eine entsprechende Grenze mit M = 8/9 der Mindestperiode. Bei 280 Schritten/mm kommen in S Segmenten höchstens ⌈3S/32⌉ zusätzliche Basisschritte vor. Bei 256 entfällt dieser Zusatz. Für N Slots sind höchstens 2 + N/9 Segmente beteiligt. Mit beiden Profilwurzeln bis 12.000 und 5 % ECMP ist der Saldo im Betrag höchstens 36, bei 7.000 und voller ECMP höchstens 26. Diese konservativen Modellwerte sind keine mechanisch erlaubten Abweichungen. Die Profilbedingungen gelten nicht automatisch für jede Fahrt.

### H2 · Empfang und tatsächliche Verarbeitung

Die [neuen Empfangsketten](Task0032-timer-startup.md#empfangsketten-und-belegter-fifo) decken bis zu vier Zeichen unter den genannten Dienstgrenzen ab. Bei einem bereits ungelesenen Zeichen bleiben auf X44 im geprüften PWM-Fall drei Takte. Für beliebige Interruptfolgen fehlt weiter ein durchgehender Nachweis.

Der [V1-Test](https://github.com/Nibbels/Repetier-Firmware/blob/71ae6eb0a88f7bd9cc38760b11f14ff13b66eb60/tools/task0032-v1-rate.py) bietet 256 Zeilen zu 19 Byte an. Der echte Server lieferte den Inhalt. ACK-Rückkopplung, Wärme- und Bewegungszustand und Versandzeiten sind modelliert. Die mittleren 128 Zeilen N79–206 haben bei 20.000 B/s zusammen 1.945.600 Takte. Die letzte Spalte zählt nur die G1-Eigenzeit ohne Interrupts.

| Board | Empfang gesamt in B/s | Bis letztes ACK in B/s | Empfang Mitte in B/s | Schnellste 32 Zeilen in B/s | G1-Eigentakte Mitte |
|---|---:|---:|---:|---:|---:|
| RF1000 | 3.963,83 | 3.892,94 | 4.241,04 | 5.531,30 | 3.973.811 |
| RF2000 | 3.940,81 | 3.871,86 | 4.249,88 | 5.617,57 | 3.988.893 |
| RF2000v2 | 3.858,70 | 3.790,68 | 4.121,31 | 5.347,97 | 4.182.939 |
| RF2000-X44 | 3.956,66 | 3.887,19 | 4.251,42 | 5.507,04 | 3.983.048 |

Alle 4.864 Bytes je Lauf wurden gelesen und dem Softwarering entnommen. 248 Sendestarts je Board lagen wegen der Kreditsteuerung später als im Zielraster. Die G1-Eigenzeit allein beträgt das 2,04- bis 2,15-Fache des Budgets. Selbst eine vollständige Beseitigung der IRQ-Kosten aus dieser Rechnung würde nicht genügen. Die Werte betreffen diese Spur. Die [erste Messung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50562711078) verwendete auf v2 irrtümlich den alten ganzzahligen Advance-Vergleich. Der [vollständige Wiederholungslauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50562899274) prüft dort zusätzlich die bestehende Projektion und die Rückpulse. Der reale Betrieb über USB bleibt ungemessen.

**Wo die Zeit bleibt.** Der [Wiederholungslauf auf allen vier Boards](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50564694697) zerlegt die Zeit zwischen der Rückkehr aus N78 und N206. Je Board sind genau 128 Aufrufe von `prepareCheckedMove` und 128 von `updateLookahead` enthalten. Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/864d4fd6a1e7fc3cac8b3c30822568f06468cf19/tools/task0032-v1-rate.py) zählt die Interrupts einschließlich Schachtelung nur einmal. Die fünf Zeitanteile in Takten ergeben jeweils die letzte Spalte.

| Board | Vorbereitung | Lookahead | Übrige G1-Arbeit | Interrupts | Übriger Vordergrund | Gesamt |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 797.047 | 1.029.332 | 2.147.432 | 3.639.820 | 1.455.795 | 9.069.426 |
| RF2000 | 796.313 | 1.010.743 | 2.181.837 | 3.583.651 | 1.481.978 | 9.054.522 |
| RF2000v2 | 1.000.416 | 1.032.946 | 2.149.577 | 3.608.147 | 1.486.863 | 9.277.949 |
| RF2000-X44 | 796.300 | 1.034.826 | 2.151.922 | 3.613.672 | 1.461.505 | 9.058.225 |

Bereits die übrige G1-Arbeit überschreitet auf jedem Board das gesamte Budget von 1.945.600 Takten. Die Interrupts für sich genommen ebenfalls. Daraus folgt keine Untergrenze für einen geänderten Ablauf. Enthaltene Wartearbeit und vom Compiler integrierte Nachschubberechnungen sind nicht einzeln aufgelöst.

**Aufteilung der übrigen G1-Arbeit.** Der [Vergleich auf vier Boards](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50565965155) verwendet dieselben 128 Befehle. Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/87bbd9d46f92d51f64d976dc9671bc445efaa69f/tools/task0032-v1-detail.py) zieht für jeden beobachteten Aufruf die Zeit seiner direkten Kinder ab. Die beiden schon ausgewiesenen Blöcke Vorbereitung und Lookahead bleiben jeweils vollständig zusammen. Die Zeilensummen in Takten stimmen mit der Spalte „Übrige G1-Arbeit“ überein.

| Board | XYZ-Ziele | prepareQueueMove ohne Kinder | Übrige Befehlsausführung | extendLookahead ohne Kinder | E-Schritte | Geometrie | Weitere Aufrufe |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 558.465 | 516.423 | 347.602 | 282.077 | 227.054 | 99.587 | 116.224 |
| RF2000 | 558.977 | 523.626 | 350.930 | 280.863 | 227.054 | 99.587 | 140.800 |
| RF2000v2 | 558.465 | 529.164 | 350.930 | 252.933 | 217.682 | 99.603 | 140.800 |
| RF2000-X44 | 558.465 | 516.308 | 347.602 | 286.666 | 227.054 | 99.603 | 116.224 |

Je Befehl entfallen auf die drei XYZ-Ziele im Mittel 4.363 bis 4.367 Takte. Die letzte Spalte enthält die Koordinatenübernahme (63.232 Takte), die Kalibrierprüfungen (48.128 oder 72.704) und 128 Aufrufe von `waitForFreeLine` mit zusammen 4.864 Takten. Damit kostet die Platzprüfung hier im Mittel 38 Takte. Eine Änderung der Wartepolitik hätte für diese Spur wenig Potenzial. Inline-Code und unbeobachtete Aufrufe verbleiben im jeweiligen Elternblock.

**Interrupts im selben Zeitfenster.** Der Prüfer schneidet die Aufrufe an beiden Fenstergrenzen ab und rechnet verschachtelte Dienste nur ihrem eigenen Vektor zu. Die Zeilensummen stimmen mit der Spalte „Interrupts“ überein.

| Board | Timer1 | E | PWM | Überlauf | UART RX | UART TX |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 2.576.347 | 65.463 | 672.171 | 44.385 | 199.424 | 82.030 |
| RF2000 | 2.495.481 | 66.487 | 695.924 | 44.305 | 199.424 | 82.030 |
| RF2000v2 | 2.511.827 | 56.522 | 712.999 | 45.345 | 199.424 | 82.030 |
| RF2000-X44 | 2.517.845 | 63.343 | 706.725 | 44.305 | 199.424 | 82.030 |

Timer1 belegt 69,6 bis 70,8 % der Interruptzeit und überschreitet allein das Zielbudget. Je Board wurden 2.432 RX- und 1.131 TX-Aufrufe erfasst. Der RX-Anteil entspricht 82 Takten pro Byte. Das sind beobachtete Zeiten im Modell. Die kürzere G1-Rechnung kann auch die Lage der Interrupts und die tatsächliche Bewegung ändern.

### H3 und H4 · Abschaltung und Weitergabe

Der [separate Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/557e0d6df905d35184b540d534fb15cc413dd3c9/tools/task0032-p0-cut.py) vergleicht Anwendungs-HEX und ELF und dekodiert die Befehle ab 22 Vektoreintritten und vier terminalen Abschaltpfaden. Alle 70 veränderten Befehlsstellen wurden als Gegenproben erkannt. Ab der ersten ISR-Instruktion bis zum letzten PORT-Low ergeben sich über alle Boards höchstens 86 Takte für Timer1, 55 für COMPA, 92 für COMPB und 56 für Timer3. Der Ablauf der Freigabe muss beim Lesen bereits sichtbar sein. Die Wartezeit davor, alle späteren Schreiber, die elektrische Wirkung und die unabhängige Gesamtabnahme bleiben offen. Die [sieben offenen Kriterien je Board](#heizfreigabe-und-unabhängige-gegenprüfung) und das gemeinsame Inventar sind auf #2943 erneut negativ.

**Für die Entwicklung genügt das Repository.** Der Eigentümer hat am 20. Dezember den Quellstand im Repository als ausreichend bestätigt. Für den jetzigen Stand gibt es keinen Auftrag für Releases oder zusätzliche HEX-Pakete. README und Benutzeranleitung folgen erst nach getesteter Firmware. Die [Bestandsprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/557e0d6df905d35184b540d534fb15cc413dd3c9/tools/task0032-point5/pair_2943.py) bestätigt die beiden Archive #2943 und #1379, 512 Abhängigkeitsdateien und 74 oder 75 eingebundene Bibliotheksmitglieder je Board. Die sieben abweichenden Herstellerheader bleiben in der [Herkunftsliste](Task0039-distribution.md) dokumentiert. Eine eventuelle separate Binärveröffentlichung ist eine spätere Entscheidung. Die Nachweise bleiben erhalten. Keine alten Prüfhilfen entfernt.

[Gemeinsame Nachprüfung mit Summenbilanz](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50564104107) · [V1-Empfang](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50562899274) · [UART-Ketten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50563422737) · [Historische Kontrollläufe](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50562987708). Alle neuen Prüfungen liegen auf dem Diagnosezweig. Das integrierte AVR-Programm ist unverändert.

**Nachweise zum Wiederaufnehmen.** [PWM und UART](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50562201276), [Wartepfade](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50558669987), [Startprüfungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50007328726), [vollständige Timer1-Graphen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50007783566) und [feste Empfangszeitpunkte](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50000728880) sind getrennt überprüfbar. Die [Prüfprogramme](https://github.com/Nibbels/Repetier-Firmware/tree/43c6022705dab19d05115a5e326857d01ff269e7/tools) bleiben an den Diagnose-Commit gebunden. Artefakt und Prüfsumme stehen im [Startbericht](Task0032-timer-startup.md).

## Historische Prüfung vom 16. Dezember 2026 auf #2935

Die Tabelle gibt die Bewertung vom 16. Dezember wieder. Seit dem
20. Dezember entfällt die dort genannte Durchsatzvorgabe. Aktuell
gilt der [Maßstab für den Solo-Abschluss](Task0032-abschluss.md#maßstab-für-den-solo-abschluss).

**Keine Freigabe auf #2935.** Der Entwicklungsstand nach [#297](https://github.com/Nibbels/Repetier-Firmware/pull/297) bleibt erhalten. Der gemessene G1-Durchsatz verfehlt das Ziel und der berechnete P0-Nachweis bleibt negativ. Alle 36 ergänzenden Jobs in den sechs unten verlinkten Abschlussläufen bestanden. Dazu zählen Diagnosen, die ausdrücklich einen Gegenfall verlangen. Die Prüfer verändern weder Firmware noch Freigabekriterien. Die beiden gehaltenen Rückschritte sind reproduzierbare Gegenbeispiele zur Annahme, dass eine leere Bewegungswarteschlange bereits alle E-Pulse garantiert.

| Teil von [Abschnitt H](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) | Was jetzt belegt ist | Was den Abschluss verhindert |
|---|---|---|
| H1 · Bewegung und E | Bedingte Salden für beliebig lange Folgen in zwei Dichtebereichen. Expliziter Abschluss beider 33-G1-Fälle. | Dichtere Profile, Kalibrierwechsel, Alter, mechanisch zulässiger Fehler, Domänentabellen, vollständige Profil- und Gruppierungsentscheidung aus E/F |
| H2 · Echtzeit | Zeitgrenzen für reguläre Queue-Abschnitte, 15 späte V2-Folgen, [echter Server und zwölf V1-Fenster](Task0032-server-host.md) | Übergänge, beliebige RX-Phasen unter konkurrierender Last und Verarbeitung mit 20.000 B/s. Das kurze Fenster erreicht 4.665 bis 4.726 B/s bis zum letzten ACK. |
| H3 · P0 | Lokale Prüfung der Heizungsfreigabe und ihrer Aufrufer im ELF. Die vier Bildpaare sind auf die gesicherten Archive zurückgeführt. | Gemeinsames Inventar und sieben Kriterien je Board im berechneten Softwarestatus sind falsch. Unabhängige Gesamtabnahme fehlt. |
| H4 · Werkzeuge und Übergabe | [Bestand, Abhängigkeiten und lokale Regressionen](Task0039-distribution.md) sowie Status von 0032, 0039 und 0044 aktualisiert | Offene Herkunfts- und Verteilungsfragen. Keine Hilfen entfernt. Vor einer Aussonderung noch benötigte Regressionen regulär übernehmen. |

**Folgerung für die nächste Änderung.** Die nachgewiesenen 92 Takte RX-Mindestreserve in den späten V2-Fällen und 47 Takte bedingte PWM-Reserve bleiben zu schützen. Der nächste überprüfbare Durchsatzschritt ist ein Vergleich der Vorbereitung und des Lookaheads mit identischen G1-Fenstern und getrennten IRQ-Kosten. Im kurzen Fenster waren maximal 31 von 40 Queue-Plätzen belegt. Die [Aufteilung des älteren V2-Laufs](Task0032-joint-closeout.md#gemeinsame-belastung-bei-16-mhz) weist die einzelnen Kosten der Planung aus. Heizung, Display, Kredit, Richtungsregel, exakte Arithmetik und Nachschubpolitik bleiben unverändert. Die Blocker für eine Freigabe gelten unabhängig von diesem Vergleich.

Die Messungen sind Softwareprüfungen. Kein Flashen, keine Geräte- oder Verteilungsfreigabe. Die Aufgaben bleiben beim gemeinsamen Integrator. Herkunft, Prüfsummen und Wiederholung stehen [am Ende dieses Berichts](#belege-und-wiederholung).

## Wann die Interruptgrenzen gelten

Der [Prüfer für sich überlagernde Aufrufe](https://github.com/Nibbels/Repetier-Firmware/blob/f170d22c88888537ecaef7626e336e4b255ba410/tools/task0032-arrival-cover.py) liest die exakten A73-Kontrollflussgraphen sowie die verknüpften Zyklus-, Masken- und Timerdaten. Das [Ergebnis](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904193561/job/153799329385) gilt für zusammenhängende Abschnitte regulärer Queue-Bewegung bei 16 MHz, wenn alle folgenden Voraussetzungen auch für die betrachtete Vorgeschichte gelten.

- Jeder das Fenster schneidende Timer1-Aufruf trifft im vollständigen Pfad mindestens eine geprüfte Marke. Das sind die Freigabe nach einem ausgeführten Queue-Slot, Queue-Planung, Start oder Ende des Energieprofils oder die geprüfte CMP-Fortsetzung. Die vier Freigaben nach einem Slot liegen bei `0x2df8a`, `0x16a26`, `0x2ef2a` und `0x31ad4` in Tabellenreihenfolge. Für Leerlauf, Aufwärmplätze, direkte Bewegungen und abgewiesene E- oder Z-Schritte ohne Marke ist diese Voraussetzung offen.
- Die Quell- und ABI-Annahmen der verknüpften Analyse gelten. Timer1 maskiert sich selbst. Die übrigen betrachteten Vektoren schachteln nicht. Timer0 läuft frei. Es gibt keinen fremden E-Herausgeber, Reset, Abbruch, Wechsel der Kalibrierung oder ausgefallene Heizfreigabe. Die E-Periode beträgt konstant 36 bis 254 Timer-Ticks. Ein anfänglicher Rest ist null oder liegt ebenfalls in 36 bis 254, ohne kurzen Rest einer früheren langen Periode.
- OVF und COMPB bleiben freigeschaltet. Zu Beginn gibt es kein älteres unbestätigtes OVF. COMPB läuft im Raster von 64 Timer-Ticks aus einer sauberen Anfangsphase oder aus bereits geprüften Vorgängern. Die Zähler von Tasten, ADC, Kompensation und Heizrahmen folgen durchgängig ihren normalen Übergängen. Kein Neustart des ADC oder fremdes Zurücksetzen eines Zählers. Diese Annahmen gelten auch über die vorangegangenen, überlappenden PWM-Aufrufe.

| Board | PWM ohne Vorgänger | Ein Vorgänger | Zwei Vorgänger | OVF bis Bestätigung |
|---|---:|---:|---:|---:|
| RF1000 | 3.878 | 3.165 | 1.070 | 14.114 |
| RF2000 | 3.985 | 3.832 | 1.815 | 14.997 |
| RF2000v2 | 3.985 | 3.832 | 1.815 | 14.997 |
| RF2000-X44 | 3.830 | 3.190 | 1.130 | 14.207 |

Alle Werte sind obere Grenzen in CPU-Takten. Für COMPB gelten strikt weniger als 4.032 Takte vom sichtbaren Flag bis zum Neusetzen, für OVF strikt weniger als 16.384 vom Überlauf bis zur Bestätigung. Kleinste Reserven sind 47 und 1.387 Takte. Das ist keine pauschale Reserve für neue Firmwarearbeit.

1. Pro Graphzustand speichert ein Bit den Besuch einer Marke. Rückwärtserreichbarkeit erhält nur Pfade zu einem echten RETI mit gesetztem Bit. Nach Anzahl offener Instruktionen werden Obergrenzen für innere Teilstücke, Endstücke, vollständige Aufrufe und Anfangsstücke gebildet. Jeder vollständige markierte Aufruf braucht mindestens acht solche Instruktionen. Mit anstehendem Interrupt begrenzen Eintritt, Unterbrechungen und die Pflichtinstruktion nach Rückkehr die gemeinsam verfügbaren offenen Stellen. Die Kombination maximiert die Arbeit über alle zulässigen Aufteilungen, ohne eine nominelle Timer1-Periode vorauszusetzen.
2. Zwischen zwei neu ausgewählten E-Diensten liegen nach STEP oder DIR mindestens 2.304 Takte oder nach Abschalten ein erneutes `startTimer`. Dessen Aufrufe werden auf demselben Graphen nach oben begrenzt. Vor einer hypothetischen ersten Überschreitung dürfen allein frühere Aufrufe neue Fortsetzungsstellen beigetragen haben. Im OVF-Fenster genügen damit höchstens vier Timer1-, elf COMPA- und sechs COMPB-Anteile einschließlich möglicher Überhänge.
3. Vor dem ersten verspäteten Neusetzen wird die Kette der vorherigen noch überlappenden PWM-Dienste rückwärts betrachtet. Nach zwei Vorgängern ist ein weiterer laufender COMPB zulässig. Die Spalten ziehen je 4.096 Takte für den Abstand der Rasterpunkte ab. Bis zu sechs COMPB enthalten höchstens je einen Heizrahmen, ADC-Abschluss und Kompensationswechsel mit Abständen 128, 32 und mindestens 62. Tastenarbeit folgt einer Rotation von 1100. Bei OVF sind zusätzlich die Sichtbarkeit des Flags und der Eintritt berücksichtigt.

RX und TX können beim Anstehen der höher priorisierten Flags noch laufen. Ihr anfänglicher Rest ist enthalten. Ein beliebiger RX-Zeitpunkt, ein fristgerechter UART-Zugriff unter sämtlichen übrigen Ankünften und die ganze Reaktion bis zum Abschalten eines Heizers folgen daraus nicht.

## Empfang nach einer Pause

Die [V2-Matrix](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352) enthält 15 verschiedene Präfixe mit eingeschalteter Heizung und veränderlicher geometrischer Extrusionskorrektur. Je 18 Byte pro G1, 127 Byte Kredit, 126 maximal offen. Das erste zusätzliche Byte darf ab dem frei gewordenen Kredit und dem nächsten erlaubten Sendebeginn bis zur letzten modellierten Auswahlstelle eintreffen. Das schließt Zeiten vor der letzten Quittung ein.

Für zwei aufeinanderfolgende Auswahlstellen p und q liegt die späteste erste Lesung relativ zum Empfang bei der frühesten erlaubten Fertigstellung c in (p,q]. Die Lesung endet bei q + 33. Bei Gleichzeitigkeit geht die Fertigstellung der Auswahl vor. Der Hardwarepuffer ist anfangs leer. Vor dieser Auswahl kann der neue Wert den Ablauf im Modell nicht beeinflussen. Die Maxima aus allen Lücken ab 80 Takten reichen, weil mindestens eine zulässige Wartezeit von 79 Takten erreicht wird. Zusätzliche Kontrollen prüfen Randpunkte sowie negative, verschwindende und positive Reserven auf künstlichen Lücken.

Insgesamt ergeben sich **100.346.700 mögliche Ankunftszeitpunkte des ersten Bytes**, davon 4.979.378 mögliche Sendestarts bis einschließlich letzter ACK-Ankunft. Je Präfix folgt eine vollständige Wiederholung mit einer zusätzlichen Zeile beim ungünstigsten ersten Byte. Diese 15 Wiederholungen umfassen 631 Befehle und 11.358 Byte. Bei RF2000v2 mit 64 Befehlen wurden beide Reihenfolgen eines gleichzeitigen TX-Zugriffs geprüft und nur einmal gezählt. Auf X44 mit 24 waren noch fünf ACK offen. Mindestreserve bis zur dritten Zeichenankunft 92 Takte bzw. 5,75 µs. Die Reserve der ganzen Zeile kann kleiner als die des ersten Bytes sein.

| Board und Lauf | G1 zuvor | Mögliche Zeitpunkte | Erstes Byte fertig bei Takt | Reserve erstes Byte | Reserve gesamte Folge | E-Spitze | E-Endsaldo |
|---|---:|---:|---:|---:|---:|---:|---:|
| [RF1000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559309) | 16 | 6.762.525 | 8.781.806 | 170 | 170 | 6 | 0 |
| [RF1000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559473) | 32 | 5.859.371 | 4.325.058 | 115 | 115 | 6 | 0 |
| [RF1000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800558964) | 64 | 7.470.879 | 11.665.054 | 226 | 226 | 6 | 0 |
| [RF2000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559127) | 16 | 6.743.609 | 6.291.431 | 154 | 154 | 6 | 0 |
| [RF2000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559315) | 32 | 5.841.509 | 5.898.111 | 150 | 150 | 6 | 0 |
| [RF2000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559149) | 48 | 6.607.982 | 9.568.151 | 206 | 204 | 7 | 0 |
| [RF2000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559411) | 64 | 7.434.238 | 8.388.608 | 178 | 178 | 6 | 0 |
| [RF2000-X44](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800558772) | 16 | 6.757.314 | 3.145.339 | 92 | 92 | 6 | 0 |
| [RF2000-X44](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800558967) | 24 | 6.242.654 | 2.621.274 | 150 | 150 | 6 | 0 |
| [RF2000-X44](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559284) | 32 | 5.848.345 | 6.422.282 | 210 | 210 | 5 | -1 |
| [RF2000-X44](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559190) | 64 | 7.452.577 | 7.864.314 | 149 | 149 | 6 | 0 |
| [RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559157) | 16 | 6.751.684 | 3.276.415 | 93 | 93 | 6 | 0 |
| [RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800558355) | 32 | 5.837.147 | 6.258.575 | 92 | 92 | 6 | -1 |
| [RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559085) | 64 | 7.434.830 | 5.898.018 | 150 | 150 | 5 | 0 |
| [RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800559543) | 96 | 7.302.036 | 12.582.912 | 210 | 210 | 6 | 0 |

Der [erste Lauf mit der erweiterten Suche](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49902920901) scheiterte auch an einer Annahme des Prüfprogramms. Nach vollständigem Leerlauf reserviert der Planer vier Aufwärmplätze vor dem Entwurf der neuen Bewegung. Der [Beobachter](https://github.com/Nibbels/Repetier-Firmware/blob/58f1f5e15b24615dc5bca1b5360e0cd67dbc4df7/tools/task0032-point5/warmup_observer.py) prüft nun Adresse, Reihenfolge, Freigabe und Rücknahme dieser Plätze ohne Änderungen am AVR-Zustand. Die zwei negativen E-Bilanzen sind ein eigener Befund. Der ursprüngliche Test auf Nullsaldo bleibt erhalten. Der [Diagnosetest](https://github.com/Nibbels/Repetier-Firmware/blob/58f1f5e15b24615dc5bca1b5360e0cd67dbc4df7/tools/task0032-point5/held_reverse.py) verlangt für genau diese beiden Zeitpunkte ausdrücklich den negativen Befund.

## Der letzte Rückschritt

Bei 32 + 1 G1 ergibt sich für RF2000v2 116 + 4 = 120 Schritte Soll und 121 ausgegebene Nettoschritte. Beim X44 stehen 115 + 4 = 119 gegen 120. Der letzte Abbau des Vorlaufs um eins fällt auf Takt 7.050.981 bzw. 7.216.002. Bis Takt 10.405.316 bzw. 10.402.169 bleiben der Vorlauf auf null, der Saldo auf −1 und COMPA abgeschaltet. Das entspricht rund 209,65 bzw. 199,14 ms nach der Veröffentlichung. Die Richtungsregel in [ExtrusionOutput.h](../../Repetier/ExtrusionOutput.h) erlaubt das bei aktiviertem Advance. Weder das reguläre Ende eines Queue-Segments noch die Entspannung im Leerlauf erzwingt die Ausgabe eines solchen Gegenimpulses.

Auf einer Kopie des vollständigen Endzustands wurde zusätzlich der [verlinkte explizite Abbau](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905373669) isoliert geprüft. Der erste Aufruf meldet ausstehende Bewegung. Drei COMPA-Dienste richten DIR aus, erzeugen einen einzigen Rückschritt und schalten ab. Ein zweiter Aufruf bestätigt null ohne weiteren Puls. DIR-Vorlauf mindestens 2.799 bzw. 2.801 Takte, STEP-HIGH jeweils 31 Takte. Nur COMPA lief auf der Kopie. Die Zeiten sind keine Obergrenze unter Last.

### Abschluss über das serielle Protokoll

Ein [zweiter Versuch](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49906735477) führt die beiden Originalfolgen bis 650 ms mit konkurrierenden Interrupts aus. Bei 500 ms startet eine nummerierte Binary-V2-Zeile 34 mit dem Wartebefehl M400. Zu diesem Zeitpunkt sind alle vorherigen Befehle quittiert und alle Queue-Segmente beendet. Beim Eintritt in die Befehlsausführung sind Saldo −1, Vorlauf null, Richtung positiv und COMPA abgeschaltet. Parser, FIFO, Befehlsausführung und [Wartepfad](../../Repetier/Commands.cpp) laufen im selben AVR-Modell. Der Beobachter erkennt die Timerfreigabe aus dem Vordergrund anhand der gesperrten Interrupts, des aktiven Abbaus, des Saldos und vier festgelegter Befehlsadressen in `startTimer`. Die Simulation übernimmt die Registerzugriffe und die Zeit unverändert.

| Beobachtung ab erstem Startbit in Takten | [RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49906735477/job/153808466806) | [RF2000-X44](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49906735477/job/153808467462) |
|---|---:|---:|
| Eintritt in die Ausführung | 10.204 | 11.214 |
| Einzige neue steigende E-Flanke, rückwärts | 13.821 | 14.982 |
| ACK im Hostmodell angekommen | 14.592 | 16.256 |
| Zweite Abfrage bestätigt leeren Saldo | 44.622 | 40.097 |
| Rückkehr aus dem Befehl | 45.898 | 40.339 |

In beiden Fällen liefen die Vektoren 17, 21, 22, 23 und 26 während der Ausführung, davon dreimal COMPA. DIR lag mindestens 2.799 bzw. 2.917 Takte vor der Flanke, STEP blieb 31 Takte hoch. Am Ende stimmen die Nettowerte 120 bzw. 119, Vorlauf und Rückstand sind null. Der Empfang des ACK lag in beiden Fällen nach dem Rückschritt und vor der abschließenden Leerprüfung. Aus dem ACK allein folgt somit keine abgeschlossene Befehlsausführung. Diese zwei Abläufe belegen den expliziten Abbau, ohne eine allgemeine Altersgrenze im Leerlauf zu liefern.

## E-Dienst bei beliebig langen Folgen von Warteschlangensegmenten

[Gemischte Extrusionsfolgen](Task0032-junction-search.md#gemischte-extrusionsfolgen) erweitern diese Rechnung auf wechselnde Vorzeichen und fortgeführte Planerreste unter zusätzlichen Bedingungen. Die Schranke betrifft die Anzahl offener Schritte. Das maximale Alter eines einzeln gehaltenen Gegenimpulses bleibt offen.

Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/58f1f5e15b24615dc5bca1b5360e0cd67dbc4df7/tools/task0032-point5/queue_e_bounds.py) liest das unveränderte Canonical-Archiv #2935. Er kombiniert die bedingte Antwortzeit von Timer0 COMPA mit einer Untergrenze der tatsächlich benötigten Timer1-Arbeit. Ein langsamerer Planer, eine spätere Bedienung von Timer1 oder eine Pause vergrößern die Zeit zwischen den Aufträgen. Die Rechnung braucht weder einen angenommenen mittleren Durchsatz noch ein festes Verhältnis der Interruptzahlen.

**Geltungsbereich.** Normalbetrieb ab leerem E-Saldo und Vorlauf null. Vollständige reguläre Segmente mit gültiger Geometrie, höchstens ein Primärschritt je Timer1-Aufruf, stabiles Werkzeug und feste Kalibrierung, keine Überlagerung mit Direktfahrten, Sperre, Abbruch oder Rücksetzung. Die Tabelle gilt nur bei festem E-Intervall von 36 Timer0-Ticks für RF1000, RF2000 und X44 bzw. 40 für RF2000v2. Eine laufende Wartezeit und das alte Vergleichsziel müssen aus derselben Konfiguration stammen, ohne Rest einer längeren früheren Kalibrierung. Die in `advance-service.json` geprüften Bedingungen müssen fortgelten, insbesondere die Interruptquellen, der gesperrte Wiedereintritt von Timer1, die sichtbare aktive E-Anforderung, gültige Speicherzugriffe und die Zuständigkeit für die Timerregister. Der Zeitansatz beginnt mit wirksamer Timeraktivierung nach der atomaren Veröffentlichung. Basis und gleichgerichteter Zusatz werden gemeinsam betrachtet. Alle Zeiten in CPU-Takten.

| Board | Mindestarbeit M je Slot einer Linie mit E | COMPA ab sichtbarem, aktiviertem Flag R | Block B pro Puls | Einmalig F | Ohne Advance, bis zu zwei Pulse |
|---|---:|---:|---:|---:|---:|
| RF1000 | 549 | 4.765 | 7.197 | 12.603 | 26.997 |
| RF2000 | 546 | 5.348 | 7.780 | 13.769 | 29.329 |
| RF2000v2 | 546 | 5.348 | 8.036 | 13.513 | 29.585 |
| RF2000-X44 | 546 | 4.912 | 7.344 | 12.897 | 27.585 |

**Ohne Advance.** Die Zulassung verlangt vor einem neuen E-Schritt einen leeren Saldo. Ein Schritt und der optionale gleichgerichtete Zusatz ergeben höchstens zwei. Bei Richtungswechsel ist auch ein einzelner Schritt sofort zulässig. Selbst bei voller vorheriger Wartezeit reichen nach Veröffentlichung höchstens 29.585 Takte (1,85 ms) für diese beiden Pulse. Das bleibt bei Wiederholungen und Richtungswechseln erhalten. Die nächste Bewegung kann auf den Abbau warten.

**Mit Advance.** Für jedes Segment sei d das Verhältnis der absoluten ganzzahligen E-Basisschritte zur Zahl der Primärschritte nach allen Faktoren und Rundungen. Unter den obigen Bedingungen genügen jeweils folgende Bereiche für beliebige Wechsel zwischen Linien, Richtungen, E-freien Wegen und Vorlaufwerten.

- d höchstens 1/16, wenn die ECMP-Quote in Einheiten von 2⁻²³ höchstens 419.431 beträgt (5 % nach oben auf das Raster gerundet) und der normalisierte Rest fortgeschrieben wird.
- d höchstens 1/30 auch bei der vollen ECMP-Spanne bis 100 % Zusatz.

Für den maximalen Vorlauf L in Schritten gilt in beiden Bereichen durchgehend `−L−5 ≤ pending−lead ≤ 5` und `|pending| ≤ L+5`. Der Schutz vor Überlauf kann dabei keine Wiederholung erzwingen, auch bei L = 16.383. Bei höchstens 23.000 Primärschritten/s im Profil und Q16-Verstärkung höchstens 64 ergibt die Aufrundung von 23.000 × 64 / 65.536 höchstens L = 23. Dann reicht der Saldo bis 28 Schritte und ein ausdrücklich angeforderter vollständiger Abbau im Stillstand bei durchgehend gesetztem Drain und ohne weitere Publikation dauert nach Aktivierung höchstens 238.521 Takte (14,91 ms). Diese hinreichenden Bereiche ändern weder den Planer noch die konfigurierten Grenzwerte. Sie liefern keine mechanische Toleranz.

**Herleitung der Ankünfte.** Der kürzeste Weg durch den vereinfachten Kontrollfluss des verknüpften Timer1-Codes bis RETI zählt den Aufruf von `performQueueMove` und den Sprung in `performMove<1>`. Das E-Bit im Bewegungsbyte erzwingt vor dem Abzug eines Primärschritts die E-Phasenbuchung. Alle anderen Verzweigungen bleiben frei. Eintritt und Unterbrechungen kosten in der Untergrenze null, fremde Funktionskörper werden weggelassen. In t Takten können deshalb höchstens 2 + t/M Slots aus E-haltigen Segmenten beitragen, einschließlich zweier Randstücke. Die Phase beginnt je Linie und Wiederholung bei null. Nach k Slots sind genau ⌈k × d⌉ Basisschritte veröffentlicht. Ganze Linien haben keinen Rundungsüberschuss, der Anfang des Fensters kann ihn nur verringern, das letzte Teilstück fügt weniger als einen hinzu. Mit d als Obergrenze aller beteiligten Linien folgt 1 + d × (2 + t/M). Zwischen zwei vollständig verbuchten Veröffentlichungen gilt für die vorzeichenbehafteten Zusatzschritte `Σ extra = Σ (Richtung × Quote) + Rest_am_Anfang − Rest_am_Ende`. Beide Restwerte liegen in [0,1). Deshalb bleibt der Rundungsfehler der Nettosumme auch bei Umkehr unter einem Schritt. Das ist keine Grenze für die Summe der Absolutbeträge aller Zusatzpulse. Für maximalen Anteil r ergibt sich damit die Schranke σ + a × t mit σ = (1 + r)(1 + 2d) + 1 und a = (1 + r)d/M. Bei voller Spanne gilt direkt das Doppelte der Basisschranke ohne zusätzlichen Rundungsschritt.

**Herleitung des Dienstes.** Solange der Saldo ein festes Vorzeichen und mindestens zwei Schritte Betrag hat, bleibt der Timer bedienbar. Höchstens eine neue Richtungsausrichtung ist nötig. Für I kalibrierte Timertakte, K = ⌈I/254⌉ und R einschließlich kompletter ISR gilt B = 64(I + 2K) + KR. Die zwei Takte je Teil decken Schutzabstand und Sichtbarkeit des Flags ab. Für die Richtung gilt D = 42 × 64 + R. Ein eventuell beibehaltenes altes Vergleichsziel, der längere von voriger Sperrzeit und Richtungswartezeit sowie eine neue Ausrichtung liefern F = R + 128 + max(0, D − B) + D + 1 einschließlich eines Randtaktes. Die neun Takte einer möglichen Freischaltung nach dem Flag stehen bereits vor dem Bezugspunkt der Veröffentlichung. Der n-te Puls ist bis F + nB bedient, solange dieselbe Anforderung bestehen bleibt. Im Intervall sind mindestens max(0, (t − F − B)/B) Pulse erledigt.

Unmittelbar vor Überschreiten der Zweischrittgrenze liegt der bisherige Saldo in der neuen Richtung bei höchstens eins. Die Änderungen des Vorlaufs addieren sich zur Differenz der Endwerte. Bei aB ≤ 1 übersteigt daher der Zuwachs aus Basis und ECMP abzüglich Dienst nie σ + a(F + B). Einschließlich des einen Anfangsschritts und Abrundung ergibt das hier höchstens fünf. Der Vorlauf zählt für den positiven Saldo an der Endgrenze, für den negativen Basisrest an der Anfangsgrenze. Bei Vorzeichenwechsel oder Rückkehr zu höchstens einem Schritt beginnt die Betrachtung neu.

**Grenzfall.** Der Hosttest übersetzt die gemeinsamen Originalquellen mit nachgebildeten Registern und Pulsausgabe. Er prüft sämtliche E-Präfixe bis 256 Primärschritte, 100.000 vorzeichenbehaftete ECMP-Übergänge sowie 96 Fälle mit Richtung, Leerlauf und explizitem Abbau. Bei aktivem Advance kann ein einzelner Schritt mit unbekannter oder entgegengesetzter Richtung nach Ablauf der Leerlaufwartezeit unverändert liegen bleiben. Ohne neue Anforderung oder expliziten Abbau gibt es für ihn keine endliche Altersgrenze. Eine garantierte Zeit für jedes einzelne E-Ereignis, dichtere Linien, die tatsächlichen Stop- und Wechselpfade und die mechanische Bewertung bleiben offen.

Die 1/16-Grenze bezieht sich auf Schritte. Im [V1-Folgefenster](Task0032-server-host.md#durchsatz-auf-den-vier-avr-bildern) ergeben 1/64 mm E bei 256 bzw. 280 Schritten/mm vier bis fünf Basisschritte auf 38 oder 39 Primärschritte. Das ist dichter als 1/16. Für diese Geometrie liegt allein die endliche Messung vor. Die Eingabeprüfung bleibt unverändert.

## Heizfreigabe und unabhängige Gegenprüfung

Die [Qualifikation](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352/job/153800557917) enthält zwei zusätzliche Prüfer für #2935. Der [lokale Befehlsnachweis](https://github.com/Nibbels/Repetier-Firmware/blob/58f1f5e15b24615dc5bca1b5360e0cd67dbc4df7/tools/task0032-point5/grant_paths.py) gleicht die besuchten Instruktionen mit den Bytes im ELF ab und verarbeitet die relativen Verzweigungen anhand der Maschinenbytes. Z3 4.13.3 prüft je Funktion zuerst die Erfüllbarkeit der Ausgangsbedingungen. Die Negation der Nachbedingungen ist für den Originalcode unerfüllbar. Bei den vorgesehenen Veränderungen wird sie erfüllbar.

Geprüft sind die lokalen Wege von `HAL::setHeaterDuty` sowie separat `checkHeaterLeases`, `leaseLive` und `watchdogProgressLive`. Dazu gehören die Adressen von Probe, Zustand und Leistung, Reservierung und Verbrauch, Probenalter bis 6.250 Ticks, Restzeit von 5 bis 12.500 Ticks, das Löschen des Vergleichsflags bei vorher inaktivem Kanal, Timer3-Kanal und Termin, Freigabemaske, Kennung, Sperre und Wiederherstellung. Die Prüfung trennt Funktionsresultate und gelesene Zeitpunkte. Sie setzt keinen bestimmten zeitlichen Abstand zwischen zwei Abfragen voraus.

Der [Aufruferprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/58f1f5e15b24615dc5bca1b5360e0cd67dbc4df7/tools/task0032-point5/grant_callers.py) verfolgt alle 42 direkten Aufrufe im Disassembly. In jedem Bild können drei lokale Probenplätze eine positive Leistung anfordern. Das sind Y+103 im Regler und Y+150 bzw. Y+147 bei Start und Schleife des Autotunings. Die anderen Stellen übergeben Leistung null ohne Probe. Die Ablaufprüfung verlangt Konstruktion, Leseversuch, höchstens eine Verwendung und Freigabe auf jedem lokal zurückkehrenden Pfad. Ein Leseversuch belegt keinen gültigen Messwert.

| Board | Geprüfte Instruktionen | Bedingungen | Aufrufstellen | Aufruferzustände | Abgewiesene Änderungen |
|---|---:|---:|---:|---:|---:|
| RF1000 | 262 | 158 | 10 | 6.648 | 10 + 4 |
| RF2000 | 288 | 163 | 11 | 6.656 | 10 + 4 |
| RF2000v2 | 288 | 163 | 11 | 6.656 | 10 + 4 |
| RF2000-X44 | 267 | 160 | 10 | 6.606 | 10 + 4 |

In Summe 644 lokale Bedingungen und 56 Negativkontrollen. Die Gegenprüfung der Zeitrechnung bestätigte separat die vier Marken nach den Queue-Slots, die Zählerbedingungen der PWM sowie die Vorzeichenrechnung mit dem normalisierten ECMP-Rest. Sie präzisiert die Bedingungen an die Vorgeschichte und an die E-Kalibrierung. Sie deckt keinen vollständigen unabhängigen P0-Audit ab.

**Der berechnete Freigabestatus bleibt falsch.** `a73-linked.json` meldet unter `p0SoftwareGate` gemeinsam `reviewedHostInventory=false`. Auf allen vier Boards stehen die folgenden Prüfungen auf `false`.

| Prüfung | Was der vorliegende Teilnachweis offenlässt |
|---|---|
| `exactReviewedSourceElfMmio` | Vollständige Quellen-, Register- und Zeigerzuordnung einschließlich fremder indirekter Schreibzugriffe |
| `crtAndSwitchTargets` | Bestätigung aller Einstiegspfade und Sprungziele für diese Bilder |
| `terminalOffDominance` | Vorrang des Abschaltens auf allen terminalen Wegen |
| `progressCheckToPublication` | Tatsächlicher Zeitablauf von der Fortschrittsprüfung bis zur Freigabe |
| `physicalGpioCutAndComposedResponse` | Durchgehende Reaktion bis zum Abschalten am Ausgang unter konkurrierenden Ereignissen |
| `conservativeStackAndSram` | Unabhängig bestätigte Grenzen bei tatsächlichen Lebensdauern, Aufrufrahmen und Schachtelung |
| `separateThroughputEvidence` | Historische Interruptmerkmale aus Timer1-Schleifen, PWM-Pfadklassen und UDRE-Kosten. Die repräsentative Verarbeitungslast wird separat unter H2 geprüft. |

Die lokalen Prüfer setzen gültige, nicht überlappende Speicherobjekte, das AVR-Aufrufprotokoll, korrekte Aufrufrahmen und zusammengehörige Registerlesungen voraus. Eine bedingte Stackreserve von 619 Byte ersetzt die fehlenden Prüfungen nicht. Die Vergleichslisten und Freigabebedingungen wurden nicht umgeschrieben.

## Belege und Wiederholung

Die [vorhandenen beiden Sicherungen](Task0032-joint-closeout.md#belege-zum-integrierten-stand) enthalten die exakten Push-Archive einschließlich aller verwendeten Binärdateien. Geprüft wurde der integrierte Stand [6c5ca6c2](https://github.com/Nibbels/Repetier-Firmware/commit/6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880) nach [#297](https://github.com/Nibbels/Repetier-Firmware/pull/297). Beide ZIP-Prüfsummen wurden für diese Auswertung erneut bestätigt. Für die neuen Prüfungen entstehen keine zusätzlichen Firmwarearchive. SHA-256 des jeweiligen Archivmitglieds unter `<Board>/build/Repetier.ino.elf` folgt hier.

| Board | Canonical #2935 | Native #1371 |
|---|---|---|
| RF1000 | `1a27136d073f91768b38bfb38da45b01352e66243b061a04dd127dd01cfe3fac` | `e5307252b0f267ff1081fd0b0eb7cbc74608a556ee36e249495fe7e385572e1b` |
| RF2000 | `bdf5da241855e3c753f9a85553d0c17367e41534e58f35578a6963ab1dc024ad` | `3134f77181b46fd3224275e5fe5cd02e4716b625a4191720836e6fab7443a72f` |
| RF2000v2 | `8bcb7a94f56a8be5c8ba8c3f3e43106ef2008ff26c8f2716055532a2167e1035` | `12f98695c59016cdf1bd90fb11647e7c2c49244f26803ce4787133e4b304994a` |
| RF2000-X44 | `26b49dcf964589a19848b8f070c5348be8ec7dde934676bc846ac25de0422085` | `4426648c46bf9bdfa736e5990a5c17a2306d2fdced885bd7069eb7657e1976ca` |

Die folgenden Versionen enthalten die vollständigen Aufrufe und Eingabeprüfungen. Nach Ablauf der Actions-Artefakte können dieselben beiden ZIP-Dateien aus der Sicherung verwendet werden. Die Diagnosequellen bleiben auf dem separaten Arbeitszweig. Der dortige Firmwarestand ist kein Integrationskandidat.

| Auswertung | Fixierte Arbeitsanweisung | Ergebnis |
|---|---|---|
| Archivvergleich, Verbraucher, P0, E-Dienst und V2 | [58f1f5e1](https://github.com/Nibbels/Repetier-Firmware/blob/58f1f5e15b24615dc5bca1b5360e0cd67dbc4df7/.github/workflows/task0032-point5.yml) | [16 Jobs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904535352), einschließlich zwei erwarteter negativer E-Endsalden |
| Timer1 und Timer0 | [f170d22c](https://github.com/Nibbels/Repetier-Firmware/blob/f170d22c88888537ecaef7626e336e4b255ba410/.github/workflows/task0032-arrival-cover.yml) | [1 Job](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49904193561), vier bedingte Nachweise |
| Repetier-Server 1.4.18 | [6f314737](https://github.com/Nibbels/Repetier-Firmware/blob/6f314737099d686e5d90033d2a92c1067188949a/.github/workflows/task0032-server-probe.yml) | [3 Jobs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905193408), einschließlich separater Gegenprobe mit alter Zeile |
| V1-Daten auf den AVR-Bildern | [29416ab6](https://github.com/Nibbels/Repetier-Firmware/blob/29416ab659e4785ecbf4eb5e7d0ae326757bf8a0/.github/workflows/task0032-v1-bridge.yml) | [12 Jobs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302), Zielrate verfehlt |
| Isolierter E-Abbau | [7abf7ac3](https://github.com/Nibbels/Repetier-Firmware/blob/7abf7ac3bafb701e28ce307b0eff193707a0cdfe/.github/workflows/task0032-drain-probe.yml) | [2 Jobs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905373669), beide Rückschritte bestätigt |
| Serieller Wartebefehl unter Last | [a4c6a91c](https://github.com/Nibbels/Repetier-Firmware/blob/a4c6a91cd7d7d9c87293e980dac1543b4d2d15a2/.github/workflows/task0032-m400-probe.yml) | [2 Jobs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49906735477), beide Befehle vollständig ausgeführt |
