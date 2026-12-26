# Task0032 · RF2000 Single vor dem ersten Kaltstart

**Historischer Vergleich.** Dieses Paket wurde nach der Korrektur der seriellen Startfolge durch den [neu geprüften Standardstand](Task0032-98-start.md) abgelöst. #2989 nicht mehr für den Geräteversuch verwenden.

Stand der damaligen Prüfung am 26. Dezember 2026. Der Eigentümer hat für den ersten Versuch den luftgekühlten RF2000 mit einem Vulcano-Hotend, Lüfter an X44 und späterem Betrieb über Repetier-Server gewählt. Alle bisherigen Versuche liefen ohne Drucker. Es gab keinen Flashvorgang am Gerät und keine Änderung der Produktionsfirmware. Der Entwicklungsstand enthält sämtliche Heiz- und Bewegungsfunktionen. Der geplante Kaltstart umfasst nur Identifikation, Anzeige, Messwerte und Prüfung der Startmeldungen. Eine Freigabe für Betrieb oder Veröffentlichung bleibt offen.

## Welches Programm wurde geprüft?

Aus [Arduino #2989](Task0032-ack-phase.md#integrationsnachweis-vom-26-dezember-2026) zu [9b6cb964](https://github.com/Nibbels/Repetier-Firmware/commit/9b6cb964735b47afbda15afed25a17e8fe996e81) stammt das unveränderte `RF2000-X44/build/Repetier.ino.hex`. Das [gemeinsame Einzelprofil](Task0032-rf2000-single.md#ein-programm-für-beide-drucker-am-26-dezember-2026) ist an der Maschinenkennung RF2000 und einem Extruder erkennbar. Der historische Name X44 bedeutet keine automatische Lüfterkonfiguration.

| Inhalt | SHA-256 |
| --- | --- |
| HEX-Datei, 697.495 Bytes | `019d8209c40f0d118cc66a8f6a85e8781f331b3efb776eb8a3e89dbe84df7205` |
| Programmbytes, 247.972 Bytes | `f0efb2f497c0a19fbc03a83c1652ea6a1df6825e977bc1665eda3df942ae5a30` |
| ELF | `4d9df1aa1ee7299bbb3ae03a7d720a0e7e2b521ce3cb51d8ba35f0f36a251cdb` |

Die Anwendung reicht von Byte 0 bis einschließlich 0x3C8A3. Bis zur Bootloadergrenze 0x3E000 verbleiben 5.980 Bytes. Die erneute ELF/HEX-Prüfung mit dem Projektprüfer bestätigt den 30-Byte-Watchdog-Einstieg an 0x20000, 256 Bytes Padding und das SRAM-Kennzeichen an 0x17D6. Die 36 Wiederanlauffälle verwenden den hinterlegten Mega-Bootloader. Welcher Bootloader auf dem realen Gerät sitzt, ist noch unbekannt. Für die Vergleichbarkeit ist das fertig gelinkte Abbild maßgeblich.

## Upload und Sicherung

[Prüfer und Eingaben](https://github.com/Nibbels/Repetier-Firmware/blob/f83f2f7315c6dd6250b5718c31f55c34587da25f/research/task0032-ports/README.md#cold-start-and-upload-model) im Diagnosezweig. Arduino CLI 1.2.2 übergab das fertige Abbild über Arduino AVR Boards 1.8.6 an AVRDUDE 6.3.0-arduino17. Der einzige Anschluss war ein neu erzeugtes Pseudoterminal unter Linux. Die Gegenstelle modelliert die STK500v2-Anfragen mit der Adressarithmetik des Referenz-Bootloaders. Sie führt weder dessen Maschinencode noch die Anwendung aus.

| Versuch | Ergebnis |
| --- | --- |
| Mega 2560, 115.200 Baud, Rücklesen aktiv | 969 Seiten geschrieben, 248.064 Bytes gelesen, 247.972 verifiziert. Bootloaderbereich unverändert. |
| Ein gekipptes Bit beim Rücklesen von 0x20000 | Vergleich an genau dieser Adresse fehlgeschlagen |
| Abweichende Signatur 0x1E9802 | Abbruch vor dem ersten Schreiben |
| Separates Auslesen mit AVRDUDE | 262.144 Flashbytes angefordert, abschließende FF entfernt. Das 4.096-Byte-EEPROM-Abbild enthält nur 2.048 verschiedene Adressen. |

Beim letzten Versuch fordert AVRDUDE das EEPROM in Acht-Byte-Blöcken an. Der modellierte Bootloader verdoppelt beim Laden die Adresse auch für EEPROM und zählt beim Lesen byteweise weiter. Für Ausgabebyte i ergibt sich die Adresse `(2 * (i & ~7) + i % 8) & 4095`. Beide Dateihälften sind identisch, der Prozess meldet Erfolg. Eine passende Dateilänge genügt damit als Sicherungsnachweis nicht.

Der privat bereitgestellte Leser vergleicht zwei vollständige Flash-Lesungen, prüft die ersten 7.454 Bytes des Bootloaders gegen die Referenz und liest das interne EEPROM einmal fortlaufend und einmal rückwärts in 128-Byte-Blöcken mit Wortadressen. Der simulierte Test erkannte Übertragungsfehler, falsche Signatur, abweichenden Bootloader, Verbindungsabbruch, geänderten Flash und falsche EEPROM-Adressierung. Der Test nutzte JavaScript mit nachgebildeter Browser- und Geräteschnittstelle. USB, Reset und ein tatsächliches Wiederherstellen sind ungeprüft. Eine USB-Verbindung kann das Gerät neu starten.

**Vor dem ersten Start** gehören die bisherige Anwendung, das interne EEPROM und die separate Maschinenkonfiguration einschließlich der Bettgitter gesichert. Der Mega-Bootloader erreicht den externen I²C-Speicher nicht. Keine Übernahme eines alten EEPROM-Abbilds in das neue Format. Bei unbekannter Belegung, unklarer Rückkehrmöglichkeit oder abweichender Prüfung bleibt der Hardwareversuch ausgesetzt.

## Start aus Byte null

Der Interpreter führt den verknüpften AVR-Code ab dem Anwendungsvektor einschließlich Laufzeitinitialisierung und Einstellungsprüfung aus. Je vier Fälle mit [#2988](Task0032-p0-ownership.md#gemeinsames-einzelprofil-am-26-dezember-2026) und #2989 ergaben dieselben Resultate.

| Voraussetzung | Beobachtung |
| --- | --- |
| Keine Antwort an I²C-Adresse 0x51 | Meldung „Wrong Firmware“, keine internen Schreibvorgänge. Eine Antwort allein belegt keine Platinenrevision. |
| Interner Speicher leer | 331 Programmiervorgänge im Bereich 0x0800 bis 0x0BFF, Bestätigung ausstehend |
| Erneuter Start mit diesen Daten | Null weitere Schreibvorgänge, Bestätigung weiterhin ausstehend |
| Inkompatibles synthetisches Muster, externe Versionskennungen | 342 interne Programmiervorgänge. An 0x50 wurden die Format-10-Kennungen bei 0x4000 und 0x7600 vor der Bedienung genullt. Die ältere Kennung 9 bei 0x4600 blieb erhalten. |

Der Dialog „EEPROM recovery / Verify defaults / OK to confirm“ kommt **nach** den Änderungen. Die Prüfung kontrolliert die vier Textzeiger für das 20×4-Display und die ausstehende Ausgangsfreigabe. Die Identitätsantwort meldet Repetier 2.04.00, RF2000 und einen Extruder. Nach 391 vorgegebenen PWM-Diensten melden Hotend und Bett bei synthetischen ADC-Werten 23 °C, beide Sollwerte und Heizleistungen null. Ein frühes „ok 0“ bestätigt noch keine vollständige Antwort. Eine direkt wiederholte Temperaturabfrage liefert keine neue Zeile. Endschalterabfrage, Heizanforderungen und Bewegung werden ohne Bestätigung zurückgewiesen. Beim Einstellungsbericht fehlt das Z-Offset-Profil.

Die beobachteten PORT-Bits für Schritte, Treiberfreigaben, Heizer, Steckdose, X19, X42 und X44 blieben niedrig. X45 wurde zunächst gesetzt und danach gelöscht. Vor der seriellen Initialisierung stauten sich Positionsmeldungen bei simuliert inaktivem Sender. Nach der Initialisierung war das Fehlerkennzeichen gelöscht und die Abfragen funktionierten. Den tatsächlichen TX-Zustand beim Übergang vom Bootloader noch prüfen.

Diese Funktionsprüfung setzt freigegebene Tasten, künstliche Zeit und ausgewählte Interrupts, unmittelbare Speicher- und Busantworten sowie feste Messwerte voraus. Timer1-Betrieb, Watchdog-Ablauf, physischer Reset, reale Schaltpegel, Leistungsteil und Mechanik sind damit offen.

## Grenzen des ersten Versuchs

Ein Hotend an X4 und unbenutztes X8 sind vor Ort zu bestätigen. Unbeabsichtigtes Aufheizen unabhängig von der Software ausschließen. Repetier-Server und weitere serielle Clients während der Vorbereitung getrennt halten. Für die Anwendung gelten 250.000 Baud und 8N1. Alte Aufträge, Wiederaufnahme und Verbindungsskripte vor einer späteren Verbindung ausschließen. Bei Neustartschleife, unerwarteter Bewegung, Erwärmung oder Fehlern abbrechen. Die Anzeige vor einer Bestätigung festhalten.

X19 und X44 stehen ab Werk auf Off, X45 auf Auto. Für den gewählten Umbau ist nach Prüfung der Einstellungen X44 Auto vorgesehen. Den tatsächlichen Sensor des Vulcano mit der hinterlegten Kennlinie 3 abgleichen. Messwerte bei Raumtemperatur allein bestätigen sie nicht. Kühlung, Heizregelung, Sicherheitsgrenzen, Kalibrierung, Bettgrenze und Mesh bleiben gesonderte Aufgaben.

## Timer3 und UART bei 98 mm/s

Der [neue Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/f83f2f7315c6dd6250b5718c31f55c34587da25f/research/task0032-ports/README.md#timer3-arrival-at-the-hot-receive-windows) untersucht die [beiden zusätzlichen Fenster](Task0032-98-uart.md) am identischen Einzelprofil aus #2988. Alle Werte sind CPU-Takte ab dem ersten abgeschlossenen Byte bei unverzögertem Eingang. Der lokale Versuch versetzt Timer3 und zugehörige Zeitmarken am Beginn der Interruptsperre. Messalter und Restlaufzeit der Heizfreigabe bleiben erhalten. Die Werte in jeder Zelle folgen der Reihenfolge der Überlaufzeitpunkte.

| Port und Überlauf | Alter Heiz-PWM-Zähler 74 | Zähler 126 | Zähler 254 |
| --- | --- | --- | --- |
| X44 ohne Überlauf im Fenster | 1.223 | 1.154 | 1.156 |
| X44 bei +145 / +401 | 1.330 / 1.330 | 1.261 / 1.261 | 1.263 / 1.263 |
| X19 ohne Überlauf im Fenster | 1.238 | 1.169 | 1.171 |
| X19 bei +102 / +358 / +614, Z gesättigt | 1.347 / 1.345 / 1.345 | 1.278 / 1.276 / 1.276 | 1.280 / 1.278 / 1.278 |

Der bisherige heiße Test startet den Heiz-PWM-Zähler bei 204. Beim untersuchten Compare-B-Aufruf steht er vorher auf 74 und die Tastenabfrage läuft mit. Die Firmware startet mit OCR0B gleich 64 und Heizphase null, danach steigen beide pro Aufruf um 64 bzw. 2. Bei Zielwert null ist das Tastenbit nach diesem Fortschritt gelöscht. Frühere ausstehende Flags oder andere Aufrufe bleiben möglich. In der Variante 126 entfallen 69 Takte. Bei 254 kostet der Vergleich mit dem gespeicherten Tastgrad 254 zwei Takte mehr. Die Erreichbarkeit des gesamten übrigen Zustands folgt daraus nicht.

Das dritte Byte ist nach 1.280 Takten komplett. Gleichheit genügt der strengen Lesefrist nicht. Das Modell verwirft es ab 1.304 Takten einschließlich, wenn der vierte Start erkannt wird. Bei X19 verlängern die angenommenen Z-Alter 0xEFFFFF und 0xFFFFFE den Pfad um 24 bzw. 27 Takte. Damit ergeben sich bei alter Phase 254 und Überlauf +102 erste Lesungen bei 1.304 und 1.307. Der Verlust wird am vierten Byte mit Statusbit 8 sichtbar.

Von 86 lokalen Varianten einschließlich gezielter Grenzfälle verloren 15 von 66 bei X19 und 4 von 20 bei X44 das dritte Byte. Es verbleiben 583 gelesene Bytes. Vier Kontrollen mit verändertem Timer3-Startwert bereits **ab Beginn des beheizten Vorlaufs** änderten die vorangehende Ausführung. Alle vier lasen bei +33 und verarbeiteten je sieben Bytes ohne Verlust. Sechs Läufe, 90 Fälle, 611 Lesungen. Diese Versuche enden nach den ersten sieben Frames. Sie liefern weder eine statistische Fehlerquote noch einen ab Reset reproduzierten Verlust.

**Fortsetzung** für 0032. Den gemeinsamen Vorlauf von PWM, ADC, Timer3, Z-Alter und Sender einschließlich Bestätigungen ab Initialisierung herstellen oder die kritische Überlappung ausschließen. Danach den vollständigen Empfang einschließlich Folgepaket, echte Tastenwechsel und konkurrierende Interrupts prüfen. H1 bis H4 bleiben offen.
