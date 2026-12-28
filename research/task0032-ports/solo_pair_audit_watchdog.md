# Solo X44 · Nach Watchdog bis zur ersten Befehlsverarbeitung

**Das Programm sperrt die Befehlsausführung, bevor es das erste Byte aus dem Empfangsring entnimmt.** Das gilt in allen sechs Modellläufen von [Arduino #2997 und Native #1433](solo_build_print.md) bei `22defc36`. Beim frühesten Sendebeginn liegen alle 127 Bytes bereits vor dem Lesen des Heizmarkers im Ring. 21 Antworten `ok 0` bestätigen den Empfang. Keine der 21 Zeilen erreicht `Commands::executeGCode`.

## Vom Reset zur Diagnose

Der [Prüfer](solo_pair_audit_watchdog.py) setzt WDRF und WDE, füllt das SRAM mit 0xa5 und setzt darin den Live-Marker einer früheren Heizung. Der archivierte STK500v2 übergibt nach 138 Befehlen über den [Recovery-Einstieg](solo_pair_audit.md) an das jeweilige Programm. Die Anwendung übernimmt die Register und den Speicher. Bei main bestätigt der Prüfer den separat ermittelten SHA-256 der 5.594 statischen Bytes.

Die erste Meldung lautet `Info:Unknown Reset`, weil der Bootloader MCUSR bereits gelöscht hat. Die [spätere Entscheidung](solo_pair_audit_marker.md) erkennt den Recovery-Marker 0xd39a6c52. Die Firmware setzt die Systemursache 9, schreibt den thermischen Endzustand 4 und löscht den Marker. Nach `RequestStop:` und `// action:cancel` folgen `Error: WATCHDOG RESET` und `Thermal first SYSTEM WATCHDOG RESET`. Bei der [früheren Probe mit erhaltenem Live-Marker](solo-restart.md) meldete die Anwendung Ursache 11 für eine unterbrochene Heizung.

## Drei Zeitpunkte für dieselben 127 Bytes

Die 21 Zeilen enthalten 17 Bewegungsbefehle `G1 X1`, einen Heizbefehl `M104 S160`, einmal `M115` und zweimal `M105`. Alle Zeilen enden mit LF. Zwischen zwei abgeschlossenen Bytes liegen 640 Takte bei nominell 250.000 Baud. Die Tabelle zählt CPU-Takte ab dem Anwendungseinstieg mit 16 MHz. Die Anwendung gibt UART bei Takt 8.752.796 frei. „Im Ring“ bezeichnet die Anzahl ungelesener Bytes bei Eintritt in die erste Befehlsschleife, „UDR“ die längste Verzögerung vom Byteende zur Registerlesung.

| Sendebeginn | Marker gelesen | Stopp | Erste Schleife | Erste Entnahme | Im Ring | Spitze | UDR |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ab UART-Freigabe | 10.348.880 | 10.352.085 | 10.352.741 | 10.392.552 | 127 | 127 | 88 |
| Erstes Byte fertig bei 10.338.000 | 10.338.943 | 10.342.305 | 10.343.043 | 10.383.904 | 8 | 122 | 356 |
| Ab erster Schleife | 10.338.705 | 10.341.577 | 10.342.313 | 10.383.596 | 0 | 122 | 340 |

Beide Bilder stimmen je Zeile bei allen geprüften Schleifen-, IRQ- und RX-Zeiten, den ADC-Veröffentlichungen, X44-Flanken, der seriellen Ausgabe und den statischen Abschlussbytes überein. Alle 127 Bytes werden in Reihenfolge gelesen. Es erscheinen 18 einzelne Meldungen `Error: THERMAL EMERGENCY` und keine Versionsantwort. Es gibt keinen Schreibzugriff, der die Portbits für X4, X8, X10 oder die fünf Schrittleitungen setzt. X44 schaltet einmal ein und aus. Die EEPROM-Bank bleibt unverändert.

## Wiederholung und Grenzen

Die [Eingaben der Druckprobe](solo_build_print.md) liefern den Werkzeugpfad und die sauberen Quellstände BUILD bei `22defc36` und REF bei `35798809`. ZIP2992 bezeichnet das Referenzarchiv für die Beobachtungspunkte. Der Bootloader stammt direkt aus #1433. Geprüft mit PyPy 3.11, aktiven Assertions, g++ und AVR-Binutils.

```sh
python3 -B "$R/solo_pair_audit_watchdog.py" "$BUILD" "$REF" "$ZIP2992" "$OBJDUMP" 2997.zip 1433.zip
```

Die funktionale Menüprobe liefert X44 Auto für ein synthetisches Test-EEPROM. ADC-Eingänge und Timerphase sind fest. Jeder Lauf endet mindestens 19,5 Millionen Takte nach Beginn der ersten Schleife während der Diagnose. Die Prüfung umfasst drei Sendelagen und eine gesetzte Resetursache. Watchdog-Auslösung, weitere Hostreaktionen, USB-Brücke und elektrische Ausgänge am Gerät bleiben ungeprüft. `releaseProof=False`.
