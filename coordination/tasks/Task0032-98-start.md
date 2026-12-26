# Task0032 · Standardstart, Heizungsabschaltung und UART bei 98 mm/s

**Nachtrag zum Druckerversuch.** [Die gemeinsame Zeitprüfung](Task0032-joint-solo.md) weist auf #2992 einen UART-Überlauf nach einer Z-Korrektur im AVR-Modell nach. Den Hardwareversuch mit diesem Stand zurückstellen. Die folgenden Einzelprüfungen gelten weiterhin für ihre jeweiligen Eingaben.

26. Dezember 2026 · RF2000 mit einem Vulcano-Hotend. Alle Messungen in diesem Protokoll stammen aus der Softwareprüfung. Kein Gerät wurde angeschlossen, ausgelesen, beschrieben oder freigegeben.

## Entscheidung für den ersten Kaltversuch

**Das bisherige Paket aus [#2989](Task0032-98-kaltstart.md) ist überholt.** Für diesen Drucker ist das unveränderte Standardprogramm für einen Extruder vorgesehen. Die Kennung im Build ist weiterhin RF2000-X44. RF2000 ohne Zusatz enthält zwei Extruder. Das gleiche Einzelprogramm unterstützt X19 On und X44 Auto über die gespeicherte Portwahl. Der Name des Builds stellt den Lüfter nicht ein.

Der erste beaufsichtigte Versuch beschränkt sich auf Start, Anzeige, Identität und Messwerte. Vorher Rückkehr zum bisherigen Programm klären, interne Einstellungen und externe Bettgitter getrennt sichern. Die Versionsmarkierungen im externen Speicher können bereits vor der Bedienung des Dialogs gelöscht werden. Der Bootloader liest diesen Speicher nicht aus. Ein regulärer EEPROM-Dump aus dem [Upload-Modell](Task0032-98-kaltstart.md#upload-und-sicherung) deckte trotz 4.096 gemeldeter Bytes nur 2.048 Adressen ab.

Vor Ort bleiben Board, Bootloader, Belegung X4 und freies X8, tatsächlicher Sensor und Kühlung zu prüfen. Automatische Verbindungen und Startskripte auslassen. Zunächst den Dialog offenlassen und Anzeige und Log sichern. Für die spätere Verbindung mit Repetier-Server gelten 250.000 Baud und 8N1. Alte Druckaufträge, automatischen Wiederanlauf und Import alter EEPROM-Daten ausschließen. Kein Heiz-, Bewegungs- oder Druckversuch aus diesem Befund ableitbar.

## Ursache und Korrektur

Vor dem Öffnen der seriellen Schnittstelle rief die Firmware für X, Y und Z dieselben Abschaltfunktionen auf wie zur Laufzeit. Dadurch versuchte sie dreimal, die Position auszugeben. Der CPU-Test reproduziert den gefüllten Sendepuffer und den abgebrochenen Warteversuch. Im Modell mit gesetztem UDRE schreibt der Interrupt das erste Zeichen X nach UDR0, obwohl TXEN noch gelöscht ist. Ob dieses Zeichen außen sichtbar war, bleibt unbekannt.

[8eff05ff](https://github.com/Nibbels/Repetier-Firmware/commit/8eff05ff2050c7f2bb8e1dc75b0db773b80b7dee) setzt nach erfolgreicher Boarderkennung den inaktiven Pegel vor der Ausgangsrichtung. Die normalen Abschaltfunktionen bleiben erhalten. Im RF1000-Link landet ein Tabellenziel als Wort 0x95A8 im Flash. Die Erkennung von Watchdog-Resetbefehlen akzeptiert die numerische LTO-Kennung der geprüften Scan-Funktion nur mit den bestehenden Tabellen-, Sprung- und Bereichsprüfungen. Drei wirkliche WDR-Befehle bleiben je Programm.

[Arduino #2990](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51992091972) und [Native #1426](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51992091947) scheiterten. Das Arduino-Archiv nennt genau einen fehlgeschlagenen Hosttest. Von den 16 gebundenen Nachschubeingaben hatte sich ausschließlich Printer.cpp im Startabschnitt geändert. [e568b077](https://github.com/Nibbels/Repetier-Firmware/commit/e568b077bf2cb074f99b9366b9c4666b38f9122e) erneuert nur diese Quellbindung. 21.504 Teilfenster, 21.504 Prüfungen des terminalen Präfixes und drei Gegenproben liefen durch. Die strenge Nachrechnung des fehlerhaften Archivs lässt alle vier Einzelprogramme bestehen und weist das Gesamtarchiv wegen des Hostfehlers ab. Dieser Lauf ist keine Abnahme.

## Prüfung des Programmstarts

Die [reproduzierbaren Prüfungen](https://github.com/Nibbels/Repetier-Firmware/blob/ad0d3e1d9cb615c6c861ae7d8769ed5ad48e7a9f/research/task0032-ports/README.md#standard-startup-and-timer-replays) laufen getrennt vom Firmwarezweig. Das Upload-Modell verbindet Arduino CLI und AVRDUDE mit einem simulierten Mega-Bootloader über ein virtuelles Terminal. 969 Seiten, 248.064 rückgelesene Bytes, 247.948 verifizierte Programmbytes. Eine verfälschte Rücklesung bei 0x20000 und eine falsche Signatur führten zu Fehlern. Das ist kein USB-Versuch.

Beim Start aus dem simulierten Bootloader-Timeout gab es vor der Initialisierung keinen Sendeauftrag, keinen UDR-Schreibzugriff und keinen abgebrochenen Sendeversuch. Ein altes fehlerhaftes Empfangsbyte wurde verworfen, die frühe M115-Abfrage im Modell beantwortet. Auch die Ablehnung eines falschen Boards blieb erhalten. Diese Prüfung enthält keine Zeitgarantie für einen echten Bootloader.

Der zusätzliche Vergleich aller vier Anwendungen verwendet zuerst leeres EEPROM und dann die geschriebenen Daten. In der Reihenfolge der Tabelle unten wurden 330, 337, 337 und 331 Bytes programmiert, beim zweiten Start jeweils null. Keine Schrittflanke. Am ersten Eintritt in die Befehlsbearbeitung stimmen die 43 verglichenen Zustandsfelder, EEPROM-Inhalt, Busfolge und Ausgabe überein. An der früheren Übergabe zur seriellen Initialisierung entfällt vor der ersten Beobachtung eine alte Markierung in senseOffsetControl. Beim Einzelprofil prüft ein inkompatibles Speichermuster zusätzlich 342 Programmiervorgänge und die Änderung der beiden externen Versionskennungen bei 0x4000 und 0x7600. Der Bestätigungsdialog bleibt bei Wiederholung ohne Bestätigung offen.

### Menü und persistente Lüfterwahl

Der gesonderte Menülauf bedient im Modell die echten Tasteneingänge und prüft die vom Displaytreiber gesendeten Zeilen. Er sendet keine Hostbefehle. Ein bereits gehaltenes OK bestätigt den Wiederherstellungsdialog nicht. Nach Loslassen und erneutem Drücken verbleibt die offene Bettgrenze mit Maske 0x800. Unter Configuration → Ports wechselt die Anzeige von X44 Off zu X44 Auto. Sechs EEPROM-Programmiervorgänge für die Bestätigung und 15 für den Port ergeben zusammen mit dem ersten Start 352. Der Vergleich prüft alle 21 Blöcke und die Gesamtprüfsumme. Beim Neustart bleibt Auto ohne erneutes Schreiben erhalten.

Bei gespeichertem Auto setzt die Firmware den X44-Ausgang zunächst aktiv und nach gültiger kalter Auswertung inaktiv. Bei Sollwerten null schalteten die simulierten Messwerte für Hotend und Bett jeweils einzeln den Ausgang zwischen etwa 49,98 und 50,22 °C um. Eine gerundete Anzeige von 50 °C entscheidet daher nicht über den erwarteten Lüfterzustand. Beim ersten Start mit Werkseinstellungen ist X44 noch aus. Aus dem Modell folgen weder die eingebaute Kennlinie noch die richtige Drehrichtung oder Kühlwirkung.

Die vertiefte Prüfung hält die sechs und 15 abgeschlossenen Byteprogrammierungen einzeln fest. Für jeden Zwischenstand startet die CPU neu. Alle 19 unvollständigen Zustände sperren die Freigabe und belassen X44 auf Off. Auch vorübergehend wurde im Modell kein aktiver X44-Ausgang beobachtet. Die drei Kontrollen decken den Zustand vor der Bestätigung, die abgeschlossene Bestätigung mit X44 Off und die abgeschlossene Speicherung mit X44 Auto ab.

| Abbruch nach Byte | Warnmaske beim Neustart |
|---|---|
| Bestätigung 1 bis 5 | 0x3FFFFF |
| Port 1, 5 oder 14 | 0x3FFFFF |
| Port 2 bis 4 | 0x801 |
| Port 6 bis 13 | 0x80801 |

Nach dem Abbruch nach Byte 3 der Portwahl wurde der Menüweg erneut vollständig ausgeführt. Alle 4.096 EEPROM-Bytes stimmen anschließend mit dem ununterbrochenen Weg überein.

Die Zwischenstände beziehen sich auf abgeschlossene Bytes. Eine unterbrochene Programmierung innerhalb eines Bytes oder ein weiterer Stromausfall während der Reparatur ist damit am verknüpften AVR-Programm nicht geprüft.

## Vier verknüpfte Programme

[35798809](https://github.com/Nibbels/Repetier-Firmware/commit/357988099d0d52480b8ea785bb44b8549069eb46) bindet die P0-Prüfungen an diese Programme. Der Vergleich je Board umfasst 200 Sketch-Dateien. Gegenüber #2989 änderte sich jeweils nur Printer.cpp. Auf RF1000 und RF2000 Single verweist der Konstruktor nun direkt auf die Funktion. Beide Dual-Programme verwenden weiterhin einen Sprung im unteren Flash. Die Einbettung der drei Abschaltfunktionen reduziert die betrachteten Stackzustände jeweils um 45. Die maximalen Stackwerte bleiben gleich.

| Board | Flash in Byte | Statisches SRAM | Rest nach Stackmodell | Direkte Registerschreibstellen | Indirekte Speicherstellen | Heizpins aus ab Compare | Prüfung bis Freigabe |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 246.266 | 5.592 | 735 | 1.254 | 4.764 | 22.156 | 661 |
| RF2000 | 253.258 | 5.730 | 577 | 1.329 | 4.890 | 23.001 | 829 |
| RF2000v2 | 253.218 | 5.750 | 557 | 1.329 | 4.890 | 23.001 | 829 |
| RF2000-X44 | 247.948 | 5.594 | 720 | 1.300 | 4.778 | 22.357 | 719 |

SRAM in Byte, beide Zeiten in CPU-Takten unter den [P0-Annahmen](Task0032-p0-ownership.md) einschließlich der angesetzten EEPROM-Kosten. Der Prüfer verlangt die vier exakten Abschaltzeiten. Die zusätzlichen Obergrenzen von 22.509, 23.329, 23.329 und 22.740 Takten bleiben unverändert. Die drei zusätzlichen direkten Stellen pro Board gehören zu den inaktiven Startpegeln. Die 19.322 indirekten Schreibstellen behalten ihre Zielklassen. Die 115 überprüften Systemregister-Schreibvorgänge pro Board behalten Funktion, Register, Opcode und Kontext. Davon verschieben sich 36 innerhalb von main um zwei Byte. Die Prüfer setzen keine neue Verkürzung der Lebensdauer von Objekten voraus.

### Reproduzierbare Eingaben

Der erste korrigierte Teststand [e568b077bf2cb074f99b9366b9c4666b38f9122e](https://github.com/Nibbels/Repetier-Firmware/commit/e568b077bf2cb074f99b9366b9c4666b38f9122e) bestand [Arduino #2991](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51992726752/job/160754471694), [Native #1427](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51992726697/job/160754471620) und [Simulation #1947](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51992726826). Die eingebettete Erstanalyse kennt den neuen Link noch nicht. Die erneute strenge Rechnung mit 35798809 besteht. Die Wiederholungen für beide Nachschubgrenzen und die späten Zählerstände liefen auf #2991. Das Eingabearchiv 17931980887 hat SHA-256 `6fca8071b43694db55175d81c48f4bbadfe5ceffe9ba5808a2ebd9c3e9cef01c`, das Native-Archiv 17931668247 `4a089f881cfbc80092ec5e64f110a17bfb1cc362de5523f9b2242296ea1a94dd`.

Für die weitere Reproduktion dient der Eingabestand [357988099d0d52480b8ea785bb44b8549069eb46](https://github.com/Nibbels/Repetier-Firmware/commit/357988099d0d52480b8ea785bb44b8549069eb46) mit den sechs aktualisierten P0-Prüfdateien. [Simulation #1948](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51994454318) und beide Standardläufe bestanden. Jede der 16 ELF- und HEX-Dateien beider Bauwege stimmt mit ihrem jeweiligen Gegenstück aus #2991 und #1427 überein. Zwischen Arduino und Native sind die Binärdateien verschieden. Der Paarvergleich ordnet alle 431, 585, 626 und 567 abweichenden Bytes zu und prüft je 177 Sprungstummel und 13 Sprungtabellen. Sechs Gegenproben. Kein Austausch der Programme innerhalb einer Prüfkette.

| Lauf | Artefakt | Byte | SHA-256 |
|---|---|---:|---|
| [Arduino #2992](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51994454350/job/160759969144) | [17931989564](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51994454350/artifacts/17931989564) | 91.891.344 | `12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1` |
| [Native #1428](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51994454359/job/160759972447) | [17932347233](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51994454359/artifacts/17932347233) | 31.459.577 | `0a97598fa875a67efc37e2c09705f12e353e5896802e69d273bfe9d26873bcc9` |

Nur dieses Paar wird als Referenz für den beaufsichtigten Kaltstart, die P0-Wiederholung und den Vergleich der beiden Bauwege aufbewahrt. CRC, Größe und SHA-256 der Downloads geprüft. Die privaten Transfers haben jeweils das vollständige Archiv zurückgelesen und Bytezahl und SHA-256 bestätigt.

- [Arduino-Transfer 52000531922](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/52000531922/job/160779481899) nach `Repetier-Firmware-Archive/new-evidence/Task0032/arduino-2992-35798809-artifact-17931989564.zip`
- [Native-Transfer 52000606721](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/52000606721/job/160779734870) nach `Repetier-Firmware-Archive/new-evidence/Task0032/native-1428-35798809-artifact-17932347233.zip`

Die Auswahl für das Einzelprofil ist ausschließlich `RF2000-X44/build/Repetier.ino.hex` aus #2992. Beim Verpacken in `standardimage.hex` werden keine Bytes verändert. Die übrigen Einträge dienen dem Vergleich. Die Prüfsummen beziehen sich auf die Dateien im ZIP.

| Board | Bauweg | ELF SHA-256 | HEX SHA-256 |
|---|---|---|---|
| RF1000 | Arduino | `821fbb5c93d4940484d095363a4124713cf6b18bfa2d27f41d9c964a7cf3c62f` | `d120dbfa0a3a943ce0bd4be0ce868ae5d53f2792ad5f0e5b65923b6c5648aa5e` |
| RF1000 | Native | `ba3c142fa76e482869c5665ead1762a94e6a3be240b479ea0471aa5840ce62bf` | `3949566319510e91e0652f5765b8aac99fa5ecbe640c6536994eb6dfa346a5f4` |
| RF2000 | Arduino | `e4c793b4055b6e24f3b3af9cf012547b771d9fdb52fb8ba5bc4ff59b442c3716` | `18e3a977e896f513318e3e1feec75262c85d2173a2327198f0c5bb469cde8144` |
| RF2000 | Native | `6c560e954c646bf6ecac767a9e8d102ebb28a6e6e907b0263f6118887e327e79` | `a7e5d401f9304c2f0349175510d67ef252e6bf0228c19f610a5ee48b5225515b` |
| RF2000v2 | Arduino | `fb7727140eadcf7c35f153dbf06dcdb723cd8877e931d4eb552b792254331dc9` | `fe56053c0ebb3ee6460cfde17836bfc0122dd59d7c091f29a01cbb086c07c976` |
| RF2000v2 | Native | `fb8c0c84893f3759af6b5ad5cd1f6091ec3d45f46e3c90eef25df51478716a0a` | `80ba53c57f31bdcd9c6a051ae0de35dc3246b7278398b847d5582c2a4e03e3d6` |
| RF2000-X44 | Arduino | `5a61a5cf499e61e3be886b259613d2255e41f6de6c5faec9df590e7309bd25d8` | `da1ef8d75b2d1b3fb86fcf92a5d836dfefcccf460691ba13aa9a35b8554177e1` |
| RF2000-X44 | Native | `c064e0a62b8c33f9a2ea29c819b7c6fdb03afe70e0e49b797f2d71761233baf1` | `447efe731b9500f87fedb5c27488a785fceb5044daab910503c3d1e839997019` |

Der vollständige [P0-Prüfer](../../tools/task0034/global-a73-evidence.py) läuft aus dem getesteten Checkout mit den drei Argumenten Arduino-Archiv, SHA-256 und vollständigem Commit, gefolgt von `--linked --require-p0-proof`. Die Wiederholung bestätigt alle 48 Bedingungen und weist 364 verfälschte Fälle ab. Gegenüber dem eingebetteten Bericht ändert sich nur die Prüfsumme des geprüften Gesamtarchivs. Die [nachträgliche LTO-Verknüpfung](../../tools/task0034/review-lto-stores.py) mit Archiv, SHA-256 und dem geprüften AVR-Werkzeugverzeichnis ergibt alle vier Programme bytegleich.

Der [unabhängige IRQ-Durchlauf](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-h3-irq.py) erhält nacheinander Arduino-ZIP, Firmware-Checkout, Commit, SHA-256 und Boardkennung. Je zehn Gegenproben. Gegen #2989 bleiben 130 bedingte Schleifenbudgets und 16 PWM-Klassen pro Board gleich. Beim Einzelprofil ergeben sich für die betrachtete Einzelgruppe 12.849 Takte Timer1-Körper, 5.211 Takte gesperrte Annahme und 1.379 Takte längste eigene Lücke. Die Schleifenannahmen sind keine unbedingte Laufzeitgarantie. Die vier Grenzen für COMPA liegen bei 4.096, 4.673, 4.673 und 4.225 Takten. Die 25 Ausschlussstellen und beide Gleichheitsarme der ADC-Prüfung verschieben sich im Einzelprofil jeweils um 0x1650E. Die Prüfung umfasst dieselben relativen Befehle und Ziele.

## Wann kann Timer3 mit dem Empfang zusammenfallen?

Die [früheren 19 Verluste](Task0032-98-kaltstart.md#timer3-und-uart-bei-98-mms) sind Gegenbeispiele unter gezielt vorgegebenen Zuständen. Für die Einordnung sind das Flag zum Zeitpunkt seiner Entstehung, seine spätere Bedienung, die Heizphase und die Zeit seit der letzten Z-Flanke getrennt zu betrachten.

Der neue Prüfer liest die Startbefehle und die Zählerfortschreibung aus dem Einzelprogramm. Timer0 läuft bereits mit Teiler 64. Timer3 startet nach dem Nullsetzen mit Teiler 256. Die Rechnung verwendet einen gemeinsamen Vorteiler und die Rückkehrregel nach einem Interrupt gemäß [ATmega2560, 2549Q](https://ww1.microchip.com/downloads/en/devicedoc/atmel-2549-8-bit-avr-microcontroller-atmega640-1280-1281-2560-2561_datasheet.pdf). Ohne Zusatzzeit liegen Löschen des Compare-B-Flags, Freigabe und SREG-Rückgabe bei 16, 21 und 22 Takten nach Start von Timer3. Der Prüfer durchläuft alle 65.536 Paare aus Vorteilerphase und Timer0-Stand einschließlich beider Reihenfolgen bei Gleichstand. Das erste nutzbare Compare-B-Flag liegt in diesem Modell zwischen Takt 16 und 16.400.

Zwischen SREG-Rückgabe und erneutem CLI sind höchstens neun Interruptannahmen möglich, wenn nur Timer0-Überlauf und USART0 RX bzw. UDRE zugelassen sind. Die gesonderte Pfadrechnung findet einschließlich RETI 77, 74 und 76 Takte. Das ergibt mit fünf Takten Eintritt und drei für den Vektorsprung höchstens 765 zusätzliche Takte. Die Rechnung setzt normalen aktiven Prozessorbetrieb, intakten Stack, reguläre Rückkehr ohne Verschachtelung und die geprüfte Interruptauswahl voraus.

Am Ziel OCR0B gleich null kann die Tastenabfrage bei regulärer Fortschreibung beider Zähler nicht anstehen. Innerhalb von 1.304 Takten um einen frisch entstandenen Timer3-Überlauf ist die alte Heizphase bei diesem Ziel 254, wenn kein vollständiger Timer0-Umlauf ausgelassen wurde. Der Prüfer zeigt dies für bis zu 2.544 Zusatztakte vor der Flaglöschung und prüft das erste Gegenbeispiel bei 2.545. Bei L nachträglich verpassten vollständigen Umläufen ist der alte Wert (254 − 8L) modulo 256. Für 126 wären mindestens 16 solche Umläufe nötig. Ein lange anstehendes Überlaufflag und abweichende Interruptfolgen fallen nicht unter diese Rechnung.

### Z-Alter auf dem früheren X19-Pfad

Der Vorlauf aus #2988 enthält 12.705 Timer1-Aufrufe, 9.606 X-Schritte und 30 physische Z-Korrekturen trotz reiner X/E-Befehle. Die letzte Z-Zeitmarke liegt bei 12.425.685, die Sättigung bei 29.207.721. Vor dem Schnitt bei 43.253.658 ist das Alter gesättigt. Seit Takt 26.406.849 ergeben 4.659 Perioden 16.843.888 Takte. Damit würde selbst der ungünstige Ausgangswert −65.535 zur Sättigung führen.

Für die synthetischen Verlängerungen um 24 bzw. 27 Takte wären die Zeitmarken 27.522.098 bzw. 26.473.523 erforderlich. Im zweiten Fall überlappt das mögliche Fenster nur einen Timer1-Aufruf ohne Z-Schritt. Diese Kombinationen sind damit in diesem konkreten Vorlauf ausgeschlossen. In einem isolierten Timer1-Lauf mit TOP 3000, 871 Takten Anfangsverzögerung und einer Z-Korrektur ist die Verlängerung um 27 Takte dagegen reproduzierbar.

### Zwei unmittelbar folgende Pakete

Die sechs Vergleichsreihen auf #2988 verfolgen beide Portbelegungen jeweils bis zum ersten Überlauf, bis zum früheren späten Empfangsfenster und mit bereits zu Beginn versetztem Timer3. Die neuen Reihen prüfen den ersten gemeinsamen Überlauf am korrigierten Programm. Jedes Fenster verwendet 27 Startlagen innerhalb eines 640-Takt-Bytes und zwei lückenlose Pakete mit je 22 Bytes. Gemessen wird bis zum vollständigen Registerlesen. Die anschließende Verarbeitung der zwei Befehle ist hier nicht enthalten.

| Port | Alter Heizwert | Kein Tastendruck | Pause | OK und Zurück | Alle Eingänge aktiv |
|---|---:|---:|---:|---:|---:|
| X19 | 254 | 785 / 833 | 785 / 843 | 785 / 844 | 785 / 843 |
| X44 | 254 | 920 / 667 | 920 / 600 | 920 / 600 | 920 / 601 |
| X19 | 202 | 1.123 / 588 | 1.168 / 633 | 1.176 / 631 | 1.188 / 636 |
| X44 | 202 | 1.162 / 599 | 1.207 / 643 | 1.215 / 644 | 1.227 / 643 |

Je Feld das größte Bytealter im ersten und im zweiten Paket in Takten. Alle 7.128 früheren und 19.008 neuen Byteprüfungen verlangen vollständige Reihenfolge, richtige Nutzdaten, Status null und Alter unter 1.280. Die drei Eingangsimpulse dauern jeweils drei PWM-Intervalle. Sie prüfen den Abfrageaufwand vor dem Entprellen. Ein wirklicher Pausenablauf ist damit nicht ausgeführt. Die letzte Spalte ist synthetisch. Die beiden Zeilen mit alter Phase 202 beginnen mit dem künstlichen Startwert 204 und sind Belastungstests. Die verbleibenden 53 Takte sind kein allgemeiner Mindestabstand.

Separat durchläuft der Tastenblock 34.834 Fälle mit allen 2.048 elektrischen Kombinationen, wechselnden Vorzuständen, fünf Zuständen der manuellen Fahrt ohne laufende Direktbewegung sowie Entprellgrenzen am Millisekundenüberlauf.

### Späte Empfangsfenster mit zusammenpassenden Zählerständen

Im zusätzlichen Versuch wird das frühere Timer3-Startregister von 27.648 (X19) bzw. 33.792 (X44) in 1.728 bzw. 2.112 vorangehende PWM-Aufrufe umgerechnet. Das ergibt Heizphase 128 zu Beginn des vorbereiteten Zustands und 254 im interessierenden Aufruf. Der Prüfer setzt Kühlerphase, 62/63-Kompensation und beide Periodenzähler entsprechend, prüft die Position in der ADC-Folge und lässt alle Interrupts ab dem Start vorwärts laufen. Die Zeitvorgaben des Hosts bleiben gleich. Der vorausgesetzte letzte PWM-Aufruf ist bereits verarbeitet. Der Schnitt liegt im idealisierten Zeitraster noch 64 Takte vor seinem Flag. Das Verfahren prüft deshalb die Wirkung passender Zählerstände, keine lückenlose Vorgeschichte vom Einschalten.

| Port und Folge | Bestätigungen beim Abzweig | Alte Z-Uhr | COMPB-Dauer | ADC-Hochbyte | Timer3-Flag gelöscht | Messwert veröffentlicht | Ende COMPB | Höchstes Bytealter |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| X19 N271 / N272 | 256 | 16.777.215 | 597 | 347–400 | 495–548 | 664–717 | 777–830 | 719 / 657 |
| X44 N238 / N239 | 222 | 12.531.778 | 594 | 418–500 | 566–648 | 735–817 | 845–927 | 921 / 584 |

Ereigniszeiten in Takten ab dem frühesten angebotenen ersten Byte. Das Bytealter bezieht sich jeweils auf die eigene vollständige Ankunft. Die 2.376 Einzelprüfungen in diesen beiden Reihen lassen 561 bzw. 359 Takte bis zur Lesefrist. Das ADC-Hochbyte ist erheblich früher verfügbar als der an die Temperaturverwaltung übergebene Messwert. Die Prüfung kontrolliert die Reihenfolge bis zur tatsächlichen Veröffentlichung und die dann verbleibende Zeit beider Schutzzeitgeber.

Bei X44 sind 223 Pakete gelesen, 227 gebucht und 222 bestätigt. Damit sind noch 110 Bytes belastet. Die frühere Erwartung von 223 Bestätigungen wäre für diese Variante falsch. Bei X19 sind alle 256 vorherigen Pakete bestätigt. Der zusätzliche Befehl N271 erreicht hier bereits den Planer, bevor das letzte Byte von N272 gelesen ist. Seine Sollgeometrie wird deshalb im Prüfer mitgeführt. Die Erweiterung auf 258 Rahmen bewahrt alle 256 vorherigen Eingaben und prüft für N271 und N272 zusätzlich 30 bzw. 31 X-Schritte sowie 4 bzw. 3 E-Schritte als Sollwerte.

### Vollständiger Nachschub bis zum Stillstand

Bei identischen V2-Befehlen und 98 mm/s Sollgeschwindigkeit liegen zwischen den beiden absichtlich verschobenen Folgelieferungen nur 500 Takte. Das ist keine Angabe der dauerhaft erreichten Geschwindigkeit. Im früheren Fall wird der neue Eintrag noch 2.918 Takte (X19) bzw. 2.192 Takte (X44) vor dem Austrag des Vorgängers sichtbar. Im späteren Fall liegen 5.361 bzw. 4.508 Takte ohne Eintrag zwischen Austrag und Veröffentlichung. Schon ausgelöste Bremsvorgänge bleiben wirksam. Die Bestätigung an den Host belegt weder die Veröffentlichung noch eine kontinuierliche Fahrt. In allen vier vollständigen Verläufen stimmen nominelle und tatsächlich im Modell ausgegebene E-Schritte mit 896 überein. Vorlauf und Rückstand sind am Schluss null.

Der erneute Übergabetest auf dem endgültigen Quellstand enthält 113.408 Fälle über alle vier Profile einschließlich des letzten umgekehrten E-Schritts. Die Achsenbewegung ist dabei vorgegeben. Die Prüfungen ergänzen den [älteren Übergabetest](Task0032-98-uart.md#werkzeug-kalibrierung-und-letzter-rückschritt).

### Was für 0032 noch offen ist

Die engeren Beobachtungen schließen die früheren Fehlerzustände nur unter den jeweils genannten Voraussetzungen aus. Bei beliebigem Alter seit der letzten Z-Flanke, länger anstehenden Flags, Tastenwechseln an weiteren Stellen, konkurrierendem E-Dienst und veränderter Hosthistorie fehlt weiterhin ein gemeinsamer Zeitnachweis. Auch der engste bisher hinreichende Leerlauffall mit beiden Ticks, stabilen Tasten und erledigter Z-Korrektur lässt nur einen Takt bis zur strengen Grenze. Für die Fortsetzung die neuen Stände von COMPB, ADC und Timer3 zusammen mit dem Verlauf von Z und den an den Host zurückgegebenen Bestätigungen verwenden. Die 27 Startlagen nicht auf alle möglichen Empfangszeiten übertragen. E-Ankunft und -Dienst, Gruppierung, Bremsung, Geschwindigkeitsbereich und Gesamtprüfung gemäß [H1 bis H4](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) bleiben offen.
