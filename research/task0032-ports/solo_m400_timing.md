# RF2000-X44 · Timer und UART nach der M400-Korrektur

[Arduino #2995](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52119778279) verwendet `1b16d0320fe91624862b47eaf07987b5c74c0f00`. Die Ergebnisse gelten für das Standardprofil des Solo. Alle Zeiten sind CPU-Takte. Die Rechnung prüft einzelne Pfadklassen und erteilt keine Freigabe.

[solo_m400_timing.py](solo_m400_timing.py) mit Python ab 3.11, aktiven Assertions und NetworkX 3.4.2 ausführen. Die drei Argumente sind der saubere Firmware-Checkout, der saubere [Beobachter](three-opening.md) auf `0e71ea8a15103c89ce9c47b9260db9541e0947a2` und das vollständige Arduino-Archiv. Das Skript kontrolliert ZIP, ELF, HEX und die Zuordnung der Zeitberichte. Die bisherigen Aufrufe für #2994 behalten ihre eigenen Identitäten.

| Eingabe | SHA-256 |
|---|---|
| Arduino #2995 | `c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61` |
| RF2000-X44 ELF | `f23bc4cd807bdd71ec176ef26a41aae71dc4a449c4dba89d358bc26c28a57f7b` |
| RF2000-X44 HEX | `20daeb0b74b0e431ee7d3003e095a37a9f29a55b68ad650d572967f8d2d4d16d` |

Timer1 beginnt bei `0xe5ba`, seine erste Öffnung liegt bei `0xe7a0`. Der Überlaufvektor liegt separat bei `0xa69e`. Die Analyse liest Verzweigungen und Aufrufe aus dem neuen Programm. Die vier Vordergrundkurven werden auf 105.866 Zuständen von `short_one` neu ausgewertet.

Die Nachrechnung der beiden Timer1-Endpfade vom ersten TCNT1-Lesen bis RETI ergibt höchstens 115 Takte. Für RX und TX stimmen jeweils vier Pfade mit dem Transportbericht überein. Bei acht Takten für Eintritt und Vektorsprung lesen alle RX-Pfade nach 33 Takten und enden spätestens nach 82. TX endet spätestens nach 84. Die Zeitrechnung verwendet weiterhin 33 bis UDR und die gröberen Gesamtpreise von 86 für RX und 90 für TX aus dem Interruptgraphen, der beim Gesamtpreis zehn Takte Eintritt ansetzt.

## Timer0 und Wiederholungen in Timer1

Für die [Intervallrechnung](intervals.py) bleibt der Extruderabstand I fest. Die Vorgänger sind korrekt bedient und die Besitzverhältnisse bleiben unverändert. Externer Neustart, Übernahme eines unpassenden Restintervalls, Fehler, Abbruch und Kalibrierungswechsel sind ausgeschlossen. Beide angeschnittenen Timer1-Aufrufe zählen mit. Bei dauerhaft wartendem niederprioren Dienst kostet ein vollständiger neuer schneller Wiederholungsversuch mindestens vier eingeschobene Dienste.

| Obergrenze | I = 18 bis 254 | I ab 255 |
|---|---:|---:|
| COMPB bis OCR0B, strikt unter 4.032 | 3.817 | 3.543 |
| Überlauf bis Bestätigung, klassifizierte Wartepfade | 11.922 | 10.338 |
| Mit Wiederholung bei belegtem E-Platz | 13.739 | 11.405 |
| Mit Wiederholung an der physischen Z-Grenze | 13.809 | 11.103 |
| Maximum der geprüften Überlauffälle, strikt unter 16.384 | 13.809 | 11.405 |

Für COMPA vom sichtbaren freigegebenen Vergleich bis zum Ende gelten 4.225 einschließlich EEPROM-Kosten. Der zusätzliche Übergang zur Freigabe eines übernommenen Ziels gehört zu einer getrennten Rechnung. Die Z-Grenze beschreibt die Interruptbedienung. Der letzte physische Schritt vor der Bestätigung von M400 wird im Bewegungstest kontrolliert.

## Empfang im Vordergrund

Bei 250.000 Baud und mindestens 640 Takten pro Byte gelten die [Bedingungen für ADC, Tasten und Z](three-opening.md) und die [genauere Bewertung von short_one](solo-reach.md). Kein älteres Byte, durchgehend wartender Empfang, kein laufender Interrupt zu Beginn, kein TX. Höchstens ein neuer Timer1 auf dem geprüften aktiven X/E-Pfad oder dem Leerlaufpfad einschließlich Z. COMPA frühestens nach der ersten RX-Auswahl. COMPB kostet bis 588 mit ADC-Veröffentlichung, freien Tasten und beiden Tick-Aktualisierungen, ohne Kompensation, Timer3-Synchronisierung oder Heizrahmenbeginn bei X24 gleich null.

| Eintritt | Lesungen ab Abschluss des ersten Bytes | Letzte RX-Rückkehr |
|---|---|---:|
| Heizfreigabe | 1.277, 1.881, 2.394, 2.482 | 2.535 |
| short_one, bisherige Bewertung | 1.279, 1.881, 2.394, 2.482 | 2.535 |
| short_one, Verzweigungen einzeln bewertet | 1.212, 1.815, 2.328, 2.417 | 2.470 |

Die engere Bewertung verlangt weiterhin alle Ausschlüsse über die vollständige Transaktion und höchstens eine Synchronisierung je gesperrtem Schnappschuss. Der erste Lesezugriff muss strikt vor 1.280 liegen. Bei I = 36 mit vollständigem autonomem Abstand kann ein zweiter COMPA bei später erster Auswahl frühestens bei 3.110 beginnen. Für die vorherigen COMPB- und Überlaufflags gelten höchstens 1.560 und 13.848 Takte Alter bei ordnungsgemäß fortgesetztem Raster ohne verlorene Ereignisse.

## Erstes Byte im laufenden Timer1

[solo_returns.py](solo_returns.py) berechnet für alle 38.254 Zustände des Timer1-Graphen sieben aufeinanderfolgende Auswahlzeiten. Im unbeschränkten Kontrollfluss bleiben 116 Schleifenkomponenten für die gesamte Timer1-Laufzeit offen. Für die einzelnen Auswahlen genügt der azyklische gesperrte Teilgraph. Bei ununterbrochen wartendem RX kann der laufende Timer1 nur nach einem eingeschobenen Dienst eine weitere offene Stelle passieren. Der angeschnittene oder nach RETI fortgesetzte Befehl zählt vollständig. Die Analyse verfolgt gesperrte Abschnitte, auch nach SEI und SREG-Schreiben, über alle Nachfolger bis zu einer möglichen Auswahl. Für jede weitere Auswahl wird ein weiterer vollständiger Befehl mit seinem anschließenden gesperrten Abschnitt angesetzt. Nach dem äußeren RETI sind höchstens sechs Vordergrundtakte je Auswahl und ein neuer Timer1 wie oben zulässig. Die Rechnung verwendet je Adresse und Auswahl das Maximum aller zugehörigen Aufrufkontexte.

Beim Abschluss des ersten Bytes läuft entweder ein in Timer1 eingeschachtelter TX- oder Timer0-Dienst oder ein Timer1-Befehl ab der ersten Anweisung des Handlers. Die Eintrittszeit vor diesem ersten Befehl ist ausgeklammert. Die 4.070 möglichen Rückkehradressen sind die Vereinigung der Zustände mit gesetztem I, einschließlich konservativ mitgezählter Verzögerungsstellen. Alle 7.516 Befehlsadressen kommen für einen bereits laufenden Timer1-Befehl in Betracht. Die Zahlen sind keine Häufigkeiten.

| Laufender Dienst | COMPB | Adressen mit ausreichender Schranke | Späteste erste Lesung | Späteste RX-Rückkehr |
|---|---:|---:|---:|---:|
| TX in Timer1 | 793 | 3.710 von 4.070 | 1.279 | 2.455 |
| Timer0 in Timer1 | 793 | 3.891 von 4.070 | 1.264 | 2.415 |
| Timer1 direkt | 793 | 3.474 von 7.516 | 1.279 | 2.416 |
| TX in Timer1 | 588 | 3.880 von 4.070 | 1.275 | 2.156 |
| Timer0 in Timer1 | 588 | 3.930 von 4.070 | 1.267 | 2.064 |
| Timer1 direkt | 588 | 4.146 von 7.516 | 1.278 | 2.155 |

Die 793 erlauben zusätzlich Kompensation und eine Synchronisierung beim ersten Timer3-Test ohne Wiederholung. Die [übrigen Filter von solo_pair](solo_pair.py) gelten weiter. Bis zum Ende der Empfangsfolge höchstens je ein COMPA, COMPB und Überlauf einschließlich laufender Dienste. Alle drei dürfen vor der ersten Lesung liegen. COMPA kostet bis 262, der Überlauf bis 87, ein bereits laufender TX bis 90, kein weiterer TX. Ein schon laufender Timer0-Dienst zählt vollständig und belegt nach seiner eigenen Rückkehr keinen weiteren Auswahlplatz. Bei I = 36 und den obigen Rasterbedingungen endet jede erfolgreiche Rechnung vor 2.470. Für bereits laufenden COMPA wird auch der vor Byteabschluss verstrichene Anteil mitgerechnet.

Die Gegenrechnung ordnet vier RX und drei Timer0-Dienste auf 210 Arten an, bei laufendem Timer0 mit einem solchen Dienst an erster Stelle. Sie nutzt dieselben oberen Auswahlzeiten. Jeder RX benötigt 33 Takte bis zum Lesen und 86 bis RETI. Ein Gleichstand beim Lesen scheitert, bei der Rückkehr verlängert er die Folge. Die beiden früher untersuchten TX-Stellen entsprechen jetzt `0x2ccf6` und `0x2cac0`. An der ersten genügt 793, bei 794 scheitert die Abschätzung bereits vor der ersten Lesung. Die Zuordnung ist statisch. Neue Ankünfte an diesen Stellen werden damit nicht behauptet.

Für jede Klasse gibt das Skript den SHA-256 der sortierten bestandenen Byteadressen aus, je vier Bytes in Little Endian. Offen bleiben die anderen Adressen, der Nachweis der Startbedingungen an jeder realen Ankunft und die Verkettung nach Empfangslücken. Ein offener Fall belegt keinen Verlust. `releaseProof=False`.

## Empfang während der M400-Testfahrten

[solo_route_windows.py](solo_route_windows.py) liest je eine Ausgabedatei der sieben [Routen](solo_route_check.py) als Positionsargumente in beliebiger Reihenfolge und wiederholt deren Prüfungen. Die sechs Fahrten mit je 62 und die beheizte mit 85 Bytes ergeben 457 Lesungen in 456 Folgen. Bei 279 ersten Byteabschlüssen lief keiner der aufgezeichneten Interrupts. Weitere 137 lagen in Timer1 allein, 26 in COMPB, zwei im Überlauf und fünf im TX. In Timer1 eingeschachtelt waren viermal COMPB und dreimal der Überlauf.

Von den 3.100 TX-Diensten lagen 293 innerhalb eines laufenden Timer1. Keiner der 457 Byteabschlüsse fiel in diese 293 Abschnitte, auch bei Gleichheit mit Start oder Ende. Der [Sonderfall eines Byteabschlusses bei TX innerhalb von Timer1](solo_tx_phase.md) trat in den sieben Fahrten daher nicht auf. Welche Phasen bei anderen Fahrten möglich sind, bleibt offen.

Nur bei `level` warteten zwei Bytes zusammen. Beim fünften Byte ab Takt 114.637.861 entfallen 430 Takte auf den alten Timer1, 333 auf COMPB, zwei auf die übrige Zeit bis zur Auswahl und 33 auf RX bis zum Lesen. Das nächste Byte war bereits nach 640 Takten fertig. Seine Lesung kostete ab diesem Abschluss 124 Takte COMPB-Rest, 82 für den ersten RX-Dienst, drei weitere Takte bis zur Auswahl und 33 bis zum Lesen. Bei der Lesung waren die Bytes 798 und 242 Takte alt. Vor dem siebten Byte war der zweite Dienst beendet. Die beobachteten Laufzeiten verwenden die Modellspur. Die obige statische Rechnung behält ihre höheren Dienstpreise.
