# RF2000 Solo · Start nach Transportabbruch bei Heizbetrieb

Diese Regression benutzt die normale Arduino-Anwendung #2994 für RF2000-X44. Sie verbindet die [N169-Abbruchprobe](joint_trip.py) mit dem [Startmodell](joint_three_start.py) über die 8.192 Bytes SRAM. Die Anwendung, der Mega2560-Bootloader und die serielle Gegenstelle laufen im Modell. Es gab keinen Flash und keine Verbindung zum Drucker oder Server.

## Nachstellen

Es gelten [die Eingaben der bisherigen Zeitprüfung](three-opening.md#nachrechnung-auf-den-beiden-vollständigen-archiven). Zusätzlich wird der Pfad zum Originalarchiv #2994 als `CI2994` benötigt. Die vorbereitete Kopie unter `DIR/input` lässt sich gemeinsam mit den [Paketprüfungen](solo-reach.md#erreichbarkeit-langer-empfangslücken) nutzen. Für eine neue Kopie muss das Zielverzeichnis noch frei sein. Die Skripte laufen aus diesem Verzeichnis mit aktiven Python-Assertions, NumPy, einem System mit `fork`, g++, AVR-Binutils und dem bisherigen Bootloader-HEX. Den SRAM-Abzug lokal in einem neuen Arbeitsverzeichnis belassen.

```bash
python3 joint_dated.py prepare "$CI2994" 3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4 "$DIR/input"
python3 -u solo_trip_capture.py "$FW" "$OBS" "$NEW" "$SHA" "$DIR/input" "$CI2994" "$DIR/motion.bin"
python3 solo_trip_capture.py "$DIR/motion.bin"
python3 -u solo_trip_restart.py "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$DIR/input" "$CI2994" "$DIR/motion.bin"
```

Der lokale Lauf prüfte die bereitgestellten Quellkopien über ihre Git-Blob-IDs anstelle des Git-Status eines vollständigen Checkouts. Der Vergleich mit #2992 dient der Zuordnung der Beobachtungspunkte. Die ausgeführten Anwendungsbytes stammen aus #2994.

## Abbruch und Restdaten

Am vierten Byte von N169 wird einmal das DOR-Statusbit im UART-Modell gesetzt. Das Kontrollpaket verwendet dieselben Bytes und Zeiten ohne Störmeldung. In beiden Fällen wurden alle 22 Bytes gelesen. Die Störmeldung simuliert die Fehlerbehandlung und ist kein beobachteter Byteverlust. Ab dem Lesen des markierten Bytes kommen vor Beginn des Stopps noch 23 X-, zwei Z- und zwei E-Schritte. Die Register für Hotend und Bett werden abgeschaltet, die Bewegungsqueue verworfen und die offene E-Vorsteuerung zurückgenommen. Die [Aufzeichnung](solo_trip_capture.py) endet unmittelbar an der Rückkehr zur Fehlerbehandlung bei Programmadresse `0x21c4c`, Takt 17.354.799.

| Zustand beim Schnitt | Wert |
|---|---|
| Transportfehler und Endzustand | 8 und 3 |
| Schreibposition und Leseposition im 256-Byte-Ring | 63 und 228 |
| Ungelesen | 91 Bytes, vier vollständige G1 von N165 bis N168 sowie drei Bytes von N169 |
| Heizmarker im erhaltenen SRAM | `0xd39a6c51` |
| SHA256 des SRAM-Abzugs | `5a5681a35501fe73f8975006fb0a371b86a2c33b41a636a307e5a4ac3a6ef86c` |

Die Prüfung liest über das Ringende hinweg, rekonstruiert die erwarteten Felder aus den Zeilennummern und berechnet beide Prüfsummenbytes separat. Elf Änderungen an Zeigern, Nutzdaten, Prüfsummen, Paketanfang und Status werden erkannt.

## Erster Start mit erhaltenem Heizmarker

[Der Startversuch](solo_trip_restart.py) setzt die Peripherie neu auf. Das Bootloader-Modell beginnt mit PORF und übergibt MCUSR gleich null. Dabei bleibt der Heizmarker erhalten. Das ist der Sonderfall einer verlorenen Resetursache bei überlebendem RAM. Die Firmware unterscheidet ihn von einem nachgewiesenen Watchdog-Reset.

Die Takte zählen ab Anwendungseinstieg, ohne Bootloaderlaufzeit. Der Startcode löscht den alten UART-Fehler bei 2.345 und die alte Transportsperre bei 9.215. Bei 10.341.970 setzt die Anwendung eine neue thermische Sperre. Vor der ersten Befehlsschleife bei 10.342.626 sind RX-Ring, Befehlsrahmen und Queue geleert. Der thermische Erstbefund lautet System, Ursache 11. Der Heizmarker ist verbraucht.

Ab 400.000 Takten nach Beginn der ersten Schleife treffen `M115`, `G1 X1`, `M104 S160` und `M105` mit je LF ein. Alle 26 Bytes werden gelesen. Bis zum Prüfende bei 29.842.764 werden vier `ok 0` und dreimal `Error: THERMAL EMERGENCY` ausgegeben. Die Meldungen enthalten in dieser Reihenfolge

```text
RequestStop:
// action:cancel
Error: THERMAL EMERGENCY
Thermal first SYSTEM HEATING INTERRUPTED
```

Kein Aufruf von `Commands::executeGCode`, keine Versionsantwort, keine Achsen- oder E-Schrittflanke, keine Heizfreigabe und kein hoher Heizerausgang. Die Auswertung trennt die Bestätigung des Empfangs von der Befehlsausführung. Sie endet während der Diagnoseausgabe. Eine Reaktion von Repetier-Server wurde nicht simuliert.

## Folgestart nach der Sperre

Ein zweiter, separat ausgelöster Modellstart übernimmt wieder alle 8.192 Bytes SRAM vom Prüfende, einschließlich der thermischen Sperre und des inzwischen gelöschten Heizmarkers. SHA256 des zweiten Abzugs ist `d046c38c08e95f15601d7d16ce91cbb06d74b3b83721402515640661262ecdd7`. Über denselben Bootloader erhält die Firmware anschließend dieselben vier **neuen** Eingaben wie die Vergleichsrechnung mit leerem SRAM. Die zuvor blockierten Eingaben werden nicht erneut gesendet.

| Beobachtung | Vergleich mit leerem SRAM und Folgestart, Takte ab Anwendungseinstieg |
|---|---:|
| Erste Befehlsschleife | 10.945.527 |
| Ausführung M115 | 10.963.487 |
| Ausführung M104 S160 | 11.360.327 |
| Ausführung M105 | 14.556.167 |
| Ausführung M104 S0 | 27.132.625 |
| X4 im Modell hoch und wieder niedrig | 12.443.259 und 27.134.842 |
| X44 im Modell hoch und wieder niedrig | 10.325.783 und 11.963.557 |
| Ende der Gegenüberstellung | 27.510.210 |

Der Prüfer vergleicht beim Schleifeneintritt Register, Stackzeiger und belegten Stackbereich, Status, Ausgabe und Speicher bis zum Ende von BSS. Weitere Vergleiche umfassen alle 28 RX-Lesungen, die Zeitreihen der beobachteten Vektoren, Befehlsausführung, Temperaturveröffentlichungen, Heizfreigaben, beide Ausgänge, EEPROM und die vollständige serielle Ausgabe. Unbelegter RAM kann sich unterscheiden. Das Kommando M115 erzeugt genau eine Versionsantwort.

**Gültigkeitsbereich.** Die funktionale Menüprobe liefert die gespeicherte X44-Auto-Einstellung. Die PID-Kennzeichnung des Test-EEPROM ist synthetisch, die ADC-Eingänge sind fest vorgegeben. Die Neustarts übernehmen aus dem Vorgänger ausschließlich SRAM. Die Peripherie beginnt jeweils neu, es gibt keine weiteren Bytes von USB oder einem Server und keinen physischen Motor- oder Heizbetrieb. Es wurde weder ein Spannungsverlauf noch eine Watchdog-Auslösung oder die tatsächliche Bootloader-Version eines Druckers nachgebildet. Der zweite Start ist eine eigene Testeingabe, keine automatische Wiederaufnahme. Eine vorherige Prüfung der realen Fehlerursache oder eine Hardwareabnahme lässt sich daraus nicht ableiten.
