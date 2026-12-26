# Task0032 · RF2000 mit einem Hotend

## Ein Programm für beide Drucker am 26. Dezember 2026

**Umgesetzt auf [9e6e2d97](https://github.com/Nibbels/Repetier-Firmware/commit/9e6e2d97873ee6af36b05377f2df4c624b55a80f).** Das vierte Standardziel behält die Namen `RF2000-X44` und `RF2000_X44` für Build und Werkzeugkette. Es ist jetzt der gemeinsame RF2000 mit einem Hotend ohne fest belegten PWM-Kühler. Der reguläre RF2000 und v2 bleiben mit zwei Hotends in der Prüfung.

| Drucker | Einmalig unter Configuration > Ports | Bei Werkseinstellungen |
|---|---|---|
| Luftgekühlt, Kühlkörperlüfter an X44 | X44 Auto | X44 steht auf Off |
| Wassergekühlt, Pumpe an X19 | X19 On für Dauerlauf im Betrieb | X19 steht auf Off |
| Beide | X45 Auto für den Gehäuselüfter | X45 steht auf Auto |

Kein Umstecken nötig. X19 Auto wäre ein bedarfsabhängiger Betrieb. **Die alte Zuordnung und die alten Flags entfallen.** Beim gezielten Reset setzt die Firmware alle vier Ausgänge auf LOW. Erst die Initialisierung stellt eine gültige Auswahl wieder her. Ein Firmwaretest kann die Pumpenversorgung beim Einschalten und Reset sowie die tatsächliche Kühlleistung nicht bestätigen. Korrekte Belegung, Rücklesung nach Kaltstart, Kalibrierung, gültiges BedMesh und die physische Kühlfunktion bleiben vor einer thermischen Erprobung zu prüfen. Keine Hardwarefreigabe.

Der [gemeinsame Heizlasttest](Task0032-point5.md#dauerlast-und-wiederanlauf) vergleicht 100, 99, 98 und 90 mm/s bei 0,20 mm Segmentlänge sowie 45 mm/s bei 0,0625 mm. Wir behalten 99 und 45 mm/s als Prüfpunkte.

Die [Portvorgabe](#verbindliche-portvorgabe-vom-22-dezember-2026) gilt auch für das RF2000v2-Board. Die [neue EEPROM-Zone](../../docs/eeprom-zones.md#saved-port-modes) an 0x0AE0–0x0AFF ersetzt den stillgelegten Slot 19 vollständig. Die vier Modi und die separate RGB-Einstellung liegen an 0x0AE3–0x0AE7. M206 prüft Feld, Modus und Rolle. Es ändert genau den adressierten Ausgang. Insbesondere bleibt X39 bei einer Bearbeitung anderer Felder unverändert. Die [G-Codes](../../docs/gcodes.md#retired-x45-controls) M3300 P1 und P2 speichern ausdrücklich Aus oder Ein, auch wenn vorher Auto gewählt war. M3301 schaltet X39 nur für die Sitzung. M355 betrifft ausschließlich das separate Licht an X43.

**Prüfumfang.** [Menü](../../tests/ui-workflows.py), [Portkombinationen](../../tests/task0014-accessory-output.py), [Rollen](../../tests/cu004-accessory-role-contract.py), [Kühlbedarf](../../tests/x45-measured-control.py) und [EEPROM](../../tests/eeprom-storage.py) prüfen auch Fremdzugriffe, Grenzen und Fehlerpriorität. Die [beiden zusätzlichen AVR-Fälle](../../tools/task0032/mesh_powered.py) beginnen mit der wiederhergestellten Auswahl und prüfen die tatsächlichen Portschreibzugriffe bei positivem Heizstrom im Modell. Je 200 RX-Bytes wurden verlustfrei gelesen. X19 On blieb durchgängig aktiv. X44 Auto und X45 Auto stiegen jeweils genau einmal. X39 blieb aus. Die [Langläufe und Wiederanläufe](Task0032-point5.md#gemeinsames-programm-am-26-dezember-2026) sowie der [P0-Abgleich](Task0032-p0-ownership.md) ergänzen die getrennten Host- und Menüprüfungen.

**I²C-Grenzfall.** Der [Fehlerbeobachter](../../tools/task0032/mesh_fault_linked.py) prüft den ACK zum Beginn von SLA+W, wie das verwendete EEPROM-Modell. Beim späteren Rahmenfehler unter Last beginnt START bei Takt 1.718.967, der Speicher ist bei 1.719.030 bereit und das Adressbyte beginnt bei 1.719.234. Ein ACK ist hier konsistent. Die [Gegenproben](../../tests/task0032-mesh-host-credit.py) weisen unter anderem ein ACK einen Takt zu früh sowie ein NACK bei bereits erreichtem Bereitschaftszeitpunkt ab. Der frühere Fall verlangt weiter einen ausstehenden Schreibvorgang. Die Erkennungsphase des physischen Bausteins bleibt eine Modellannahme.

**DMS und Empfang.** In [#2987](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51919115218/job/160521900715) war die Eingabe vor dem Beginn der ersten Messung vollständig verarbeitet. Beim Single mit 63 Byte Sendefenster lag das letzte Lesen bei Takt 1.937.133, der Messbeginn bei 1.947.749. Beim v2 mit 127 Byte waren es 1.938.416 und 1.947.397. Diese beiden Fälle weisen allein keine Überlappung nach.

Der [gekoppelte Test](../../tools/task0032/mesh_live_linked.py) behält jeweils alle 20 Befehle und wiederholt den Lauf mit vier weiteren Befehlen. Er prüft identische Daten und Zeitstempel auf der Leitung für die ersten 200 Bytes, die tatsächlichen ACKs, unveränderte Profile und mindestens ein zusätzliches Byte im ersten Messfenster. Beide Läufe starten bei 85 ms mit demselben Sendefenster und 1 ms Mindestabstand. In beiden Problemfällen lagen alle 40 zusätzlichen Lesevorgänge im Messfenster. Der getrennte Test mit Sendepause bis 100 ms bleibt unverändert. [Gegenproben](../../tests/task0032-mesh-host-credit.py) erzwingen beide Durchläufe und verwerfen veränderte Präfixe oder erfundene Lesevorgänge.

### Stromausfall beim Speichern

Der zusätzliche [Speichertest](https://github.com/Nibbels/Repetier-Firmware/blob/19d59e7a2935e2463474551195a918671887de58/research/task0032-ports/eeprom.cpp) führt die Produktionsfunktionen für Speichern, Integritätsprüfung, Wiederanlauf und Reparatur am Host aus. Die benachbarten Blöcke tragen definierte Testdaten. Die vollständigen Werksdaten, das Menü, die GPIO-Ausgänge und das Einschalten nach Profilwechsel haben eigene Prüfungen. Die Zahlen zählen aufgezählte Fehlerzustände und erlauben keine Aussage über deren Wahrscheinlichkeit.

Jede Zeile enthält einen eigenen Lauf. Das Testfeld für die Bettgrenze ist entweder gesperrt oder mit 85 °C bestätigt. Pro Ausgangszustand wird jeweils genau ein Feld auf jeden anderen zulässigen Wert gesetzt, einschließlich der separaten Lichtauswahl. Der Test untersucht je physischem Schreibschritt alle 256 möglichen Bytewerte nach Unterbrechung und zusätzlich das misslungene Schreiben mit Rücklesefehler.

| Profil | Bettgrenze | Anfangszustände | Änderungen | Unterbrechungen | Schreibfehler | Vorherige Bettfreigabe nach Reparatur gesperrt |
|---|---|---:|---:|---:|---:|---:|
| RF1000 | gesperrt | 6 | 18 | 69.120 | 270 | entfällt |
| RF1000 | 85 °C | 6 | 18 | 78.336 | 306 | 27.594 |
| Je RF2000 Single, Dual und v2 | gesperrt | 162 | 1.458 | 5.598.720 | 21.870 | entfällt |
| Je RF2000 Single, Dual und v2 | 85 °C | 162 | 1.458 | 6.345.216 | 24.786 | 2.235.114 |

Alle 35.979.264 Unterbrechungen und 140.544 simulierten Schreibfehler bestehen. Vor einer Reparatur ist ein zugelassener Datensatz immer genau der vorherige oder der gewünschte. Bei unsicherem Portblock setzt die Reparatur dessen Werkseinstellungen mit Warnung. Keine Lese- oder Schreiboperation greift auf die ausgemusterten Slots 19 und 22 zu. Eine identische erneute Auswahl schreibt kein Byte. Bei einem nicht mehr eingrenzbaren Schreibabbruch kann die Reparatur auch die Bettgrenze widerrufen. Eine noch gültige Freigabe behält exakt den bestätigten Wert. Ein vorher gesperrtes Bett bleibt gesperrt.

Der Wechsel von der alten Profilkennung `0x0e11` auf `0x0e10` verwirft selbst einen strukturell gültigen Datensatz. Die [Wiederherstellung](../../Repetier/EepromZoneRecovery.h) führt dann zur Neuinitialisierung mit gesperrtem Bett und Werkseinstellungen. Ein gleichzeitiger weiterer Stromausfall während der Reparatur war nicht Teil dieser zusätzlichen Aufzählung.

## Messgrundlage vor der Umstellung

Die folgenden Angaben zu zwei getrennten Programmen, Licht an X19 und festem PWM-Kühler beschreiben die frühere Vergleichsbasis.

Die bisherigen Messungen vergleichen Solo mit einem eigenen PWM-Kühlerprofil RF2000-X44. Der reguläre RF2000 der Viererprüfung hat zwei Hotends. Seine 93 Takte aus der [bisherigen Messung](Task0032-irq-pacing.md) gehören zu einem anderen Programm.

Für Solo bleibt die 0,20-mm-Folge bei 100 mm/s Soll die Referenz. Bei den sehr kurzen Segmenten von 0,0625 mm nehmen wir 45 mm/s als konservativen Prüfpunkt. Die schnelleren Vorgaben bleiben als Belastungsfälle erhalten. Keine Änderung der Firmware, der EEPROM-Werte oder der vier regulären Buildziele. Keine Hardwarefreigabe.

### Bisherige Ausgangsbelegung

| RF2000-Ausgang | Solo | X44-Profil |
|---|---|---|
| X19 · PA3 | Schaltbares Gehäuselicht | Schaltbares Gehäuselicht |
| X42 · PC4 | Schaltbares Zubehör | Schaltbares Zubehör |
| X44 · PC5 | Schaltbares Zubehör | Kühler von T0 mit eigener PWM |
| X45 · PF4 | Gehäuselüfter mit Aus, Auto und Ein | Gleiche Logik |
| Gezielter Firmware-Reset vor dem Neustart | X19, X42, X44 und X45 auf LOW | X19, X42 und X45 auf LOW, X44 auf HIGH |

Die [Kühlerregelung](../../Repetier/HotendCoolers.cpp) berücksichtigt Soll- und Isttemperatur des Hotends sowie Autotune. Bei fehlender frischer Messung fordert sie volle Leistung an. [X45 in Auto](../../Repetier/CaseFan.cpp) berücksichtigt die Messwerte aller aktiven Heizer einschließlich Bett. Ab 50 °C oder bei fehlender frischer Messung läuft der Lüfter. Eine aktive thermische Störung hat Vorrang vor der Moduswahl. Die [Ausgangszuordnung](../../Repetier/RF.cpp) und der [gezielte Reset](../../Repetier/HAL.cpp) wurden auch an den gelinkten Programmen geprüft. Ein gespeichertes „Ein“ garantiert keine ununterbrochene Versorgung über einen Reset. Die Tabelle beschreibt die Schreibzugriffe vor dem Reset. Sie bestimmt weder die Pinpegel während des Neustarts noch das Verhalten bei einem normalen Druckende.

Im warmen Solo-Modell wurde jeweils ein Ausgang auf „Ein“ gesetzt. Die anderen behielten ihre Voreinstellung, X42 und X44 aus, X45 automatisch. Der jeweils gewählte Ausgang blieb im gesamten warmen Simulationsfenster HIGH. Der Test setzt den bereits übernommenen Zustand voraus. Die [Übernahme gespeicherter Werte](../../Repetier/EepromZoneLive.cpp) und die Initialisierung werden getrennt betrachtet. X42 und X44 ergaben jeweils denselben vollständigen Auswertungsdatensatz wie der Grundlauf. Bei X45 auf „Ein“ ändern sich auch mit **derselben ELF-Datei** die Messwerte. Die engste UART-Stelle wandert von Befehl 34 auf 199, die Reserve von 301 auf 452 Takte. Das belegt den Einfluss des Betriebszustands. Der Versuch mit X45 auf „Ein“ bildet keine reale Pumpe ab.

### Wasserkühlung am Solo

**Gerätetest des Eigentümers am 22. Dezember 2026.** Die Pumpe läuft am vorhandenen Drucker dauerhaft an X19. Eine Änderung der Verkabelung ist bisher nicht bestätigt. Der [RF2000-Schaltplan, Blatt 6](https://asset.conrad.com/media10/add/160267/c1/-/en/001395717CD01/schema-electrique-1395717-renkforce-rf2000-imprimante-3d-appareil-pret-a-lemploi-banc-dimpression-chauffant.pdf) zeigt drei geschaltete Ausgänge. Ein statischer Pegel benötigt im Solo-Profil keinen zusätzlichen PWM-Kanal.

**Verhalten des bisherigen Solo-Programms.** Der [Lichtausgang X19](../../Repetier/Lighting.cpp) startet mit LOW. Danach gilt der gespeicherte Lichtzustand, ab Werk aus. Menü, Zurück-Taste auf den normalen Infoseiten und Lichtbefehle können den Zustand ändern. Beim thermischen Alarm setzt die rot blinkende Anzeige X19 in beiden Phasen auf LOW. Das bestätigt auch der lokale [Lichttest](../../tests/rgb-lighting.py) mit einem RF2000-Extruder und einer ergänzten Prüfung direkt nach dem Wechsel von Weiß zum Alarm.

**Welche Anschlüsse sind belegt?** Der [RF2000-Verdrahtungsplan, Seite 65](https://asset.conrad.com/media10/add/160267/c1/-/nl/001395718ML03/manual-1395718-renkforce-rf2000-3d-printer-assembly-kit.pdf#page=65) nennt X43 für die RGB-Beleuchtung und X45 für den Gehäuselüfter. Der optionale separate Treiberlüfter (`FAN_BOARD_PIN`) ist in beiden Profilen deaktiviert. X44 ist beim Solo schaltbar und im Vergleichsprofil für den Hotend-Kühler reserviert. Die [Gehäuselüftersteuerung](../../Repetier/CaseFan.cpp) hält X45 bei thermischem Fehler aktiv. Der [lokale Test](../../tests/case-fan.py) mit zwei Heizkreisen bestand alle 243 Kombinationen einschließlich Start, Fehler und Reset.

**Pumpe im bisherigen Solo-Profil.** Der gewünschte Dauerlauf setzt X19 auf „Ein“ voraus. Es wurde kein Umstecken bestätigt. Im damaligen Programm blieb X19 mit dem Licht gekoppelt. Beim gezielten Reset setzt die Firmware alle vier Solo-Ausgänge auf LOW. Das Speichern einer Einstellung garantiert keine unterbrechungsfreie Versorgung. Vor dem Heizversuch sind Start, Bedienung, Fehler und Neustart am vorgesehenen Aufbau zu prüfen.

## Verbindliche Portvorgabe vom 22. Dezember 2026

**Stand der Umsetzung.** Die folgenden Vorgaben ersetzen den früheren Vorschlag. Der [bisherige Programmstand](https://github.com/Nibbels/Repetier-Firmware/tree/39d421d1a339f933005e336a731c10b254d53052/Repetier) bleibt für die Messwerte oben maßgeblich. Die gemeinsame Portsteuerung ist seit [9e6e2d97](#ein-programm-für-beide-drucker-am-26-dezember-2026) integriert.

| Modell | Ausgang und Menüname | Modi | Werkseinstellung | EEPROM |
|---|---|---|---|---|
| RF1000 und RF2000 | X19 | Aus / Auto / Ein | Aus | Ja |
| RF2000 | X42, X44 | Aus / Auto / Ein | Aus | Ja, einzeln |
| RF2000 | X45, serienmäßiger Gehäuselüfter | Aus / Auto / Ein | Auto | Ja |
| RF2000 | X39, Anzeige „230V“ | Aus / Ein | Aus bei jedem Start | Nein |

Die RF2000-Zuordnung gilt auch für das gemeinsame v2-Boardprofil. Die Werkseinstellung „Aus“ für die freien Zubehörports ist umgesetzt. Die [Serienbeleuchtung des RF1000](https://asset.conrad.com/media10/add/160267/c1/-/de/001007508ML06/bedienungsanleitung-1007508-renkforce-rf1000-3d-drucker.pdf#page=111) an X26 und X27 und die RGB-Beleuchtung des RF2000 an X43 bleiben außerhalb der Portliste. Lichtmenü, Taste, Lichtbefehl und Alarm dürfen X19 auf keinem Board mehr schalten. Nur bei expliziten Sonderbelegungen sperrt ein fest zugewiesener Hotend-Kühler den betreffenden Port für Menü, Host und generische GPIO-Zugriffe. Im gemeinsamen Einzelprofil sind X19 und X44 beide frei. Für die Steckdose bleibt der vorhandene [Schaltbefehl M3301](../../Repetier/GCodeThermal.cpp) erhalten. Das [Menü](../../Repetier/UiActions.cpp) und der Host speichern dessen Zustand nicht.

**Auto bei gültigen Messungen.** Mindestens ein aktiver Heizkreis einschließlich Bett hat eine Isttemperatur **über 50 °C**, oder mindestens ein Schrittmotortreiber ist eingeschaltet. Haltestrom zählt. Bei genau 50 °C und ausgeschalteten Treibern bleibt der Ausgang aus, sofern kein anderer Heizkreis heißer ist. Der Sollwert und die bloße Aufnahme einer Bewegung in die Queue reichen nicht. Den Bedarf einmal im vorhandenen Temperaturdienst ermitteln. Die [Treiberfreigaben](../../Repetier/MotorWake.h) einschließlich der Aufwachphase konsistent lesen. Der globale Abschaltstatus kann sich schon vor dem tatsächlichen Einschalten ändern. Keine zusätzliche periodische Interruptquelle.

**Schutz und Speicherung.** Die bestehende Kühlanforderung bei fehlenden frischen Messwerten in Auto und die Fehlerpriorität des X45-Lüfters erhalten. Ein Fehler allein darf unbeteiligtes Zubehör im Modus „Aus“ nicht einschalten. **Keinerlei Übernahme alter Portwerte.** Keine Übersetzung alter Flags, kein Lesen oder Schreiben des bisherigen Licht-/FET-Blocks als Portspeicher. Auch das RGB-Flag umziehen. Das alte Lichtbit darf niemals die Pumpe einschalten.

## Umsetzungsplan und Abweisungen

Ursprünglicher Prüfplan vom 22. Dezember. [Umsetzung und Grenzen](#ein-programm-für-beide-drucker-am-26-dezember-2026) stehen oben.

1. **Ein Build für beide Geräte.** RF2000 mit einem Extruder ohne feste Kühlervorgabe bauen. Den vierten Prüfplatz auf dieses Einzelprofil umstellen, einschließlich Arduino, CMake, Simulator und der Prüfungen für PWM und Reset. Die bisherige Bezeichnung RF2000-X44 ist höchstens ein vorläufiger CI-Schlüssel. RF1000, RF2000 Dual und v2 als Regressionen behalten. Die früheren X44-Binärdateien dienen nur als Vergleich.
2. **Neue EEPROM-Belegung.** Im Entwurf liegt ein eigener CRC-Block in Slot 23 ab `0x0AE0`. Ab `0x0AE3` folgen X19, X42, X44, X45 und RGB einzeln. Für die Ports gilt 0 = Aus, 1 = Ein, 2 = Auto. Slot 19 bei `0x0A60–0x0A7F` bleibt unberührt, Slot 22 bleibt stillgelegt. Werkswerte, Speichern, Kaltstart, Rücksetzen, Stromausfall und Wiederherstellung prüfen. Bei abweichender Profilkennung des alten X44-Builds auch vollständige Neuinitialisierung, Kalibrierung, Mesh und Heizfreigabe prüfen. Keine alten Pumpen- oder Lüftereinstellungen voraussetzen.
3. **Fehleingaben abweisen.** Menü- und Hosttests auf beiden Zielkonfigurationen wiederholen. Alte Adressen, ungültige Modi, fremde oder reservierte Ports und verbotene M206-Schreibzugriffe ohne Nebenwirkung abweisen. M205 und M206 mit dem neuen Feldverzeichnis abgleichen. X39 bleibt bei jedem Start aus. Kein Auto und kein EEPROM-Bit für 230V. M3301 weiter testen. X19 muss bei Lichtwechsel, Lichttaste und Alarm unabhängig bleiben.
4. **Kühlung und Reset prüfen.** Alle Portkombinationen im selben Programm prüfen, einschließlich gleichzeitiger Auto-Ausgänge, 50-Grad-Grenze, fehlender Messung, Haltestrom, letztem abgeschalteten Treiber und thermischem Fehler. Keine neuen PWM-Kanäle oder Interrupts. Den Resetpegel im gelinkten Programm prüfen. Gespeichertes Ein garantiert keinen Dauerstrom während Reset oder Start. Vor einem späteren Heizversuch müssen Pumpe bzw. Lüfter am richtigen Ausgang tatsächlich laufen.
5. **Nachweis vor Abschluss.** Lokale Replays und alle drei CI-Workflows auf dem gleichen Funktionscommit prüfen. Flash, SRAM, Stack, Abschaltung und Zeitnachweise einschließlich Bewegung, Advance, UART und Nebenaufgaben mit dem neuen Einzelprogramm und beiden Einstellungen wiederholen. Danach die offenen Hostfehlerfälle aus [Task0032](Task0032.md) weiterführen. Keine pauschale Geschwindigkeitsreserve als Sicherheitsnachweis. Spitzenoptimierung später.

**Verworfen** sind getrennte Firmwaretypen für Wasser und Luft, X44 als fest belegter PWM-Ausgang im gemeinsamen Profil, X19 als Licht, Wiederverwendung des alten EEPROM-Blocks und eine automatische Übernahme alter Flags. Weder ein zusätzlicher Portwechsel noch eine Änderung der Serienbeleuchtung ist erforderlich.

**Gesicherter Entwurf vom 22. Dezember.** [28a37a70](https://github.com/Nibbels/Repetier-Firmware/commit/28a37a70881872ef0b1e0e53ec4e0757050a2681) auf `task0032-ports-checkpoint-20261222` enthält genau die 44 geänderten Dateien auf Basis von `58d034a5`. Der Folgestand `4ef0ec55` wurde mit dem Integrationszweig abgeglichen und zusammen mit dem Menütest in die neue Fassung übernommen. Der temporäre Zweig ist überholt.

**Lokale Ergebnisse am Entwurf.** Alle 15 gestarteten lokalen Testskripte bestanden am Entwurf, darunter [49 Rollenprofile](https://github.com/Nibbels/Repetier-Firmware/blob/28a37a70881872ef0b1e0e53ec4e0757050a2681/tests/cu004-accessory-role-contract.py), [EEPROM-Speichertests](https://github.com/Nibbels/Repetier-Firmware/blob/28a37a70881872ef0b1e0e53ec4e0757050a2681/tests/eeprom-storage.py) und [3.888 bzw. 69.984 Prüfungen des Kühlbedarfs](https://github.com/Nibbels/Repetier-Firmware/blob/28a37a70881872ef0b1e0e53ec4e0757050a2681/tests/case-fan.py) mit einem bzw. zwei Hotends. Im Build-Werkzeug [task0003-baseline.py](../../tools/task0003-baseline.py) ist die feste X44-Zuweisung noch zu entfernen. Die gekoppelten Nachweise in tools/task0034 und die Einzelprofil-Replays in tools/task0032 mitführen. Die vollständige Portintegration, AVR-Prüfung und Hardwarefreigabe stehen aus. Kein Flashen dieses Zwischenstands.

## Vorschub und Empfang

Gleiche [Heizlast und Geometrie](Task0032-speed-reserve.md#vorschub-und-tatsächlicher-ablauf) mit Binary V2 bei 250.000 Baud, 127 Byte Hostkredit und maximal fünf vollen Befehlen gleichzeitig. Jeder Lauf umfasst 256 Befehle mit je 22 Byte. X-Tempo, Streuung der Geschwindigkeit über acht Befehle und längster Abstand zwischen X-Anstiegen gelten für N17–269. Die UART-Reserve ist das Minimum im ganzen Lauf vom abgeschlossenen Lesen bis zum Ende des übernächsten Zeichens. 16 Takte entsprechen 1 µs.

| Profil und Segment | Soll mm/s | X gemessen mm/s | Streuung | Längster Abstand µs | UART Takte | Befehl | E netto / rückwärts |
|---|---:|---:|---:|---:|---:|---:|---:|
| Solo 0,20 mm | 100 | 31,86 | 4,30 % | 413,69 | 301 | 34 | 896 / 7 |
| Solo 0,20 mm | 90 | 30,45 | 7,69 % | 418,81 | 334 | 76 | 896 / 7 |
| Solo 0,11 mm | 100 | 21,64 | 5,86 % | 721,69 | 455 | 13 | 493 / 6 |
| Solo 0,0625 mm | 75 | 14,26 | 5,59 % | 1.032,94 | 410 | 145 | 280 / 5 |
| Solo 0,0625 mm | 45 | 14,53 | 6,31 % | 1.067,75 | 444 | 189 | 280 / 5 |
| Solo 0,20 mm mit X45 auf Ein | 100 | 32,03 | 4,00 % | 435,63 | 452 | 199 | 896 / 7 |
| X44 0,20 mm | 100 | 31,79 | 3,83 % | 413,75 | 307 | 64 | 896 / 8 |

**Neun Konfigurationen, zehn vollständige Abläufe.** Insgesamt 56.320 gelesene Byte und 2.560 bestätigte Befehle. Die Warteschlange erreicht in jedem Lauf 40 Plätze. Die errechnete Obergrenze für die Belegung des Empfangsrings liegt bei 110 Byte. Kein vorzeitiger Leerlauf, keine X-Flanke vor der angeforderten Periode oder über der vorgesehenen Obergrenze im Fenster N16–270. In allen zehn Abläufen stimmen die Zahl der X-Anstiege der 255 Folgeaufträge und die Nettoextrusion aller 256 Aufträge mit den jeweiligen Plansummen überein. Der beobachtete E-Saldo liegt zwischen −2 und +2 Schritten. Die größte beobachtete Verzögerung bis zum Lesen beträgt 979 Takte, bis zur Bestätigung des Timer0-Überlaufs 1.212 und bis zur PWM-Neuprogrammierung 762.

Bei 90 mm/s fallen bei Takt 26.661.568 ein TX-Schreibzugriff und ein Sendeende zusammen. Das Modell hat **beide Reihenfolgen** vollständig durchlaufen. Die Reihenfolge der Befehle und Flanken bleibt erhalten. Je ein Sende- und Bestätigungszeitpunkt, 26 X-Flanken und ein E-Puls verschieben sich. Die Tabellenwerte stimmen bei der angegebenen Rundung überein. Mit 90 statt 100 mm/s Soll steigen die UART-Reserve um 33 Takte und die Streuung um 3,39 Prozentpunkte. Ein globaler Abschlag von zehn Prozent ist damit für diesen Zweck nicht begründet.

Der [Ansatz mit zehn Prozent langfristiger E-Dienstreserve](Task0032-speed-reserve.md#zehn-prozent-beim-extruderdienst) ergibt für Solo bei 36 Timer-Ticks und dem Zuschlag für direkte EEPROM-Zugriffe eine bedingte Antwort von 4.225 Takten und 6.657 Takte pro Pulsblock. Bei rund 5 % Zusatzbedarf sind es 7.767, bei 100 % Zusatzbedarf 14.794 Takte je Basisanforderung. Die entsprechenden Werte bei X44 sind 4.253, 6.685, 7.800 und 14.856.

Bei maximalem Zusatzbedarf liegen die geplanten Spitzen für Solo bei 0,20 und 0,11 mm mit 7.607 und 4.322 unter den hinreichenden Grenzen von 8.963 und 8.429 Primärschritten/s. Für 0,0625 mm liegt die Grenze bei 7.912. Mit 45 mm/s sinkt die geplante Spitze von 11.428 auf 6.858. Der niedrigere Sollwert verbessert die Empfangsreserve und die mittlere Geschwindigkeit in dieser Folge, die Streuung und der längste X-Abstand nehmen zu. Die Rechnung ist an die Geometrie und die Dienstannahmen gebunden. Sie liefert keine pauschale CPU- oder UART-Reserve.

## Warum der leichtere Build an einem einzelnen Befehl knapper sein kann

Im Abschnitt N79–206 bei 0,20 mm und 100 mm/s braucht PWM pro Aufruf im Mittel 307,58 Takte bei Solo und 319,62 bei X44. Das entspricht 7,51 bzw. 7,80 % des jeweiligen Zeitfensters. Trotzdem liegen die engsten Empfangsfenster an verschiedenen Stellen. Im Solo-Minimum entfallen 554 Takte auf PWM, 312 auf Timer1, 80 auf den Timer0-Überlauf und 33 auf den Empfang bis zum Lesen. Bei X44 sind es 412, 338, 43 und 33, dazu 145 für den E-Dienst und zwei für den Vordergrund. Von 1.280 Takten bleiben 301 und 307.

In jedem Versuch wurde **ein** Befehl ab der verfügbaren Sendefreigabe um 0 bis 639 Takte verzögert. Die vorherige Ausführung blieb erhalten, der Byteabstand betrug weiter 640 Takte. Befehl 34 und 64 erfassen die jeweiligen Minima im Grundlauf, 92 den früheren Dual-Vergleich. Pro Feld stehen die Reserve ohne Verzögerung, das Minimum und die zugehörige Verzögerung in Takten.

| Befehl ab 1 | Solo · Start / Min. / Verzögerung | X44 · Start / Min. / Verzögerung |
|---|---:|---:|
| 34 | 301 / 296 / 517 | 850 / 648 / 582 |
| 64 | 1.087 / 903 / 109 | 307 / 260 / 595 |
| 92 | 790 / 729 / 141 | 684 / 334 / 128 |

Alle 3.840 Teilversuche lasen je 22 Byte ohne Verlust. Für die ersten 20 Byte liegen beide Folgezeichen noch im selben Befehl. Die kleinsten dort gemessenen Reserven waren 18,50 µs und 16,25 µs. Die Simulation endet nach dem 22. Lesezugriff. Andere Befehle, überlagerte Phasenverschiebungen und spätere Auswirkungen bleiben offen.

## Gelinkter Code, Abschaltung und Speicher

| Prüfung | Solo | X44 |
|---|---:|---:|
| Flash / statischer SRAM in Byte | 247.826 / 5.588 | 247.912 / 5.590 |
| Bedingter Vordergrund-Stack / verschachtelte Interrupts / Rest in Byte | 1.684 / 144 / 776 | 1.684 / 144 / 774 |
| Zustände im separaten Stackdurchlauf der Interrupts | 23.648 | 23.663 |
| PWM-Körper im azyklischen Graphen / RX einschließlich Eintritt in Takten | 1.557 / 82 | 1.585 / 82 |
| Fortschrittsprüfung bis Freigabe / WDI-Flanke / letztem positiven PWM-Zugriff in Takten | 719 / 41 / 176 | 719 / 41 / 176 |
| Timer3-Vergleich bis letztem LOW bei anstehendem Vergleich ohne EEPROM-Wartezeit in Takten | 15.320 | 15.348 |
| Separate grobe Antwort mit Zuschlag an fünf direkten EEPROM-Stellen in Takten | 22.357 | 22.413 |

Der [Vergleich der Interrupts](https://github.com/Nibbels/Repetier-Firmware/blob/c6b8241ca1568cbe255ce7fa5b48daadf087ce70/tools/task0032-single-irq.py) verfolgt beide Zweige, Aufrufe und Fortsetzungen. Timer1 umfasst 7.515 zugeordnete Instruktionsstellen, RX 48. Die Befehlsstruktur stimmt für die geprüften Vektoren außer PWM überein. Absolute LDS/STS-Zugriffe mit verschobenen Adressen werden anhand von ELF-Objektname, Größe und Offset verglichen. 22 geänderte LDI/SUBI-Konstanten bei Timer1 und eine bei RX bleiben als Wertunterschiede ausgewiesen. Gleiche Struktur garantiert keine gleichen Laufzeitpfade. Drei absichtliche RX-Änderungen sowie je 48 Stack-Mutationen werden erkannt.

Im [PWM-Schutzpfad](https://github.com/Nibbels/Repetier-Firmware/blob/c6b8241ca1568cbe255ce7fa5b48daadf087ce70/tools/task0032-single-cut.py) erreicht Solo den Nullzweig direkt mit BREQ. X44 verwendet BRNE und RJMP. Für beide Varianten sind die Heizerausgänge PB4 und PE2 geprüft. Ist der Ablauf der Heizfreigabe schon sichtbar, ergeben sich ab erster ISR-Instruktion 79 Takte bei Timer1, 50 bei COMPA, 85 bei COMPB und 49 bei beiden Timer3-Vektoren bis zum letzten LOW. Der terminale Heizpfad benötigt 24 Takte. Je Bild wurden 41 Änderungen der Abschaltung, neun beim Schutz vor Wiederfreigabe und fünf an den direkten EEPROM-Zugriffen verworfen. Die Wiederfreigabeprüfung betrifft die beiden lokalen Sperren bei fortbestehendem Fehler, intaktem Stack und korrekten Speicherzielen.

Die [Voraussetzungen für Antwort und Stack](Task0032-irq-pacing.md#abschaltung-und-speicher) bleiben bestehen. Die Zeitwerte in der Tabelle sind **bedingt**. Der azyklische Graph kann nicht gemeinsam erreichbare Zweige kombinieren. Die Rechnung mit EEPROM-Zuschlag ist von der Rechnung mit anstehendem Vergleich getrennt. Weder der freie Stack noch die Antwort bis zum letzten abgeschalteten Ausgang sind damit allgemein nachgewiesen.

## Herkunft und Wiederholung

[Quellstand 78c4bc44](https://github.com/Nibbels/Repetier-Firmware/commit/78c4bc44597ed8ea0174f674d6e748c8dc36bdff), Baum `Repetier` `00dea210577717792a7f58148a0b890bec3867f5`. Beide Varianten verwenden `DEVICE_TYPE_RF2000` und `NUM_EXTRUDER=1`. Nur X44 setzt `EXT0_EXTRUDER_COOLER_PIN=X44_PIN`. Arduino CLI 1.2.2, Arduino AVR 1.8.6, AVR-GCC 7.3.0-atmel3.6.1-arduino7, UTC mit `SOURCE_DATE_EPOCH=1797850005`, LTO 16. Die beiden X44-HEX stimmen mit den [hinterlegten Referenzen](Task0032-irq-pacing.md#prüfstände-und-gesicherte-eingaben) für ihren jeweiligen Buildweg überein.

| SHA-256 | Solo | X44 |
|---|---|---|
| Arduino HEX | `ff001f4b9ea2e490db22a12c7c3e4033aab67c386c131a6968ccc1b939f27bfb` | `8a77ca2af80027d465eb34d38b87af4ffa337050e070653420d49e9f80e6b347` |
| Natives HEX | `715f8f9e5efe6b3499558cfe2fde47967e1509f0452ae17f2cd9691acf27052a` | `44354385ae4ec7640efcf2e622318a042259b99a371a4e7d5bcf77dd24b93591` |
| Lokales Arduino ELF für die Simulationen | `37c5690b8c03af9ac333de0f4ea834597a686c00132e8bc4e01b5b058e509f71` | `d7e4f05155b99bbaa0d4c4e8dc2dbb8011dbe74710968961396a814b9b0657c6` |

Die ergänzende [GitHub-Prüfung #4](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50880934484/job/157052077136) auf [c6b8241c](https://github.com/Nibbels/Repetier-Firmware/commit/c6b8241ca1568cbe255ce7fa5b48daadf087ce70) bestand. Je Profil und Buildweg wurden 36 Recovery-Fälle geprüft. Im Arduino-Build liefen je 1.024 kalte PWM-Durchläufe, 28 Anforderungen sowie die Prüfungen für Start, Ausgänge, Reset, Abschaltung, Stack und Befehl 34. Die Hosttests decken unter anderem 243 X45-Kombinationen für zwei Heizkreise, 2.187 für drei und sieben Kühlerbelegungen ab. Beim Vergleich von Arduino und nativem Build ließen sich alle 629 bzw. 602 abweichenden Bytes über Sprungstubs und Verweise mit gleichen Zielen erklären. Je Bild wurden 13 Sprungtabellen geprüft. Alle sechs Negativkontrollen des Binärvergleichs griffen.

Die Sonderprüfung erzeugt kein freigegebenes Firmwarepaket. Ihr temporäres Arduino-Prüfarchiv hatte SHA-256 `b231f8112628ad81ded62d50bd025cb5ec5a4477dcb7b890772d5c8c438239aa`. Die lokalen vollständigen Fahrten und die weiteren Phasenversuche verwenden die unten genannte separate ZIP-Datei mit denselben Anwendungs-HEX. Das reproduzierbare Diagnosepaar wurde nicht zusätzlich archiviert. Die reguläre [Viererprüfung #2980/#1416/#1936](Task0032-irq-pacing.md#ci-und-binärvergleich-auf-2980) bleibt die unveränderte Entwicklungsreferenz. Dieser Dokumentationsstand beansprucht keinen Neubau der vier Standardziele.

Die [Prüfprogramme](https://github.com/Nibbels/Repetier-Firmware/tree/c6b8241ca1568cbe255ce7fa5b48daadf087ce70/tools) liegen im separaten Task-Zweig. Der [Workflow](https://github.com/Nibbels/Repetier-Firmware/blob/c6b8241ca1568cbe255ce7fa5b48daadf087ce70/.github/workflows/task0032-single.yml) bindet das [Simulationsmodell](https://github.com/Nibbels/Repetier-Firmware/tree/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools) fest ein. In der lokalen Ergänzung verwendet `task0032-single-replay.py` dieselben Eingaben wie die CI. Der letzte Parameter 0 steht für den ganzen Lauf. Die fünf Solo-Kombinationen sind `v2-100` mit 6000 und 5400, `v2-20k` mit 6000 und `v2-75` mit 4500 und 2700. Für X44 wurde `v2-100` mit 6000 wiederholt. Segmente, Empfangsdaten, Rechenzeiten und alle gemeinsamen Bewegungsfelder stimmen mit dem früheren Lauf auf #2979 überein. Beide Bilder verwenden bei dieser Kombination auch 34, 64 und 92 als letzten Parameter. `task0032-single-latches.py` erhält Modell, Arbeitsverzeichnis des Buildpaars und je einen Portnamen. `task0032-single-check.py` prüft die Protokolle mit dem ZIP des Buildpaars und dem Modell. Lokales ZIP `9c5598e0ebb011b97b1640ff69c38533891c55b0e37db947175cf0f5dc6e1f79`. Die ersten Versuche mit fehlendem Importpfad oder fehlender Solo-Zuordnung in der ELF-Liste zählen nicht. Nach Korrektur der Auswertung wurden die betroffenen Abläufe vollständig wiederholt.

## Wiederanlauf und offene Arbeiten

Der [Pausentest mit 18-Byte-Befehlen](Task0032-stack-resume.md) prüft 19 vollständige Fälle, 28 TX-Verläufe und 1.920 Teilversuche. Bei einem festen Vorlauf von 32 Befehlen fällt der Abstand zum dritten Zeichen im kleinsten beobachteten Solo-Fall auf 21 Takte. Die [sechs zusätzlichen Wiederanläufe mit geringerem Vorschub](Task0032-stack-resume.md#einfluss-kleiner-tempoabstriche) zeigen, wie sich das ungünstigste Zeitfenster verschiebt. Für den [durchgehenden 0,20-mm-Lauf](Task0032-stack-resume.md#kontinuierlicher-nachschub-mit-020-mm-segmenten) nehmen wir 99 mm/s zusätzlich zu 100 mm/s als Prüfpunkt auf. Bei einer einzigen offenen E-Einheit gegen die aktive Richtung ist eine Sendepause zulässig.

[Zwei Befehle ohne Sendelücke](Task0032-response-debt.md#zwei-befehle-ohne-sendelücke) ergänzen 5.760 Teilversuche auf beiden Profilen. Beim Solo beträgt der kleinste Abstand am ersten Byte bei 10 / 9,9 / 9,8 / 9,0 mm/s jeweils 21 / 109 / 214 / 109 Takte. Das erste Byte bleibt kritischer als der Übergang zum zweiten Befehl. Die größte beobachtete Zahl offener Extruderschritte steigt bei 9,8 mm/s auf sieben. Für die untersuchte 8er-Folge gilt unter den [Voraussetzungen der Dienstrechnung](Task0032-response-debt.md#voraussetzungen-und-herleitung) ein Betrag von höchstens 20 Schritten. Diese rechnerische Obergrenze ist keine Vorgabe für die Druckqualität.

## Registerzugriffe und Heizfreigabe

Die [reguläre Viererprüfung](Task0032-p0-ownership.md) bestätigt 48 von 48 P0-Bedingungen. Der [ergänzende Vergleich](Task0032-p0-ownership.md#solo-und-x44) prüft die tatsächlichen Schreibziele und Freigabepfade von Solo und X44 jeweils am eigenen Programm. In beiden Fällen liegen zwischen Fortschrittstest und positiver Heizfreigabe höchstens 719 von 1.024 Takten. Die 305 Takte Rest betreffen die Heizung. Für die serielle Übertragung und den Bewegungsablauf gelten eigene Zeitgrenzen.

Die früheren Einzelprogramme sind abgelöst. Für das gemeinsame Standardziel gelten [die aktuelle P0-Prüfung](Task0032-p0-ownership.md) und die [gemeinsamen Abschlussbedingungen](Task0032.md#h-completion-gate--all-open-until-exact-image-closure). Es gibt keine Freigabe für einen Heizversuch.
