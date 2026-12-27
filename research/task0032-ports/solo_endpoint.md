# M400 nach der letzten Z-Korrektur im RF2000-X44

Der Vergleich beginnt im Mega2560-Bootloader und geht über die echte Initialisierung, die Wiederherstellung der Einstellungen und die Referenzfahrt bis zu zwei Fahrten mit M400. Die Endschalter reagieren auf die gezählten Motorimpulse. Nach der Referenzfahrt führt der Prüfer die Z-Position aus den steigenden Flanken selbst nach. Bei Eintritt in M114 und im anschließenden Leerlauf müssen Motor, nominales Z, Ziel und angewandte Korrektur zusammenpassen. Die nominale Positionsmeldung allein kann den Fehler nicht erkennen.

## Eingaben und Wiederholung

Die sechs Fälle heißen `mesh`, `level`, `delayed`, `blank`, `corrupt` und `stuck`. Bei `level` bleibt die erste Zelle in X flach. Bei `delayed` wird nach jeder Wiederherstellung des I-Bits noch ein Befehl ausgeführt. Alle Fälle schützen die drei aufeinanderfolgenden Schreibzugriffe auf den Stackpointer und SREG. Der Test mit ausstehendem TX prüft alle 204 Stellen viermal, einschließlich einer absichtlich zu frühen Freigabe.

Die Skripte laufen ausschließlich im Modell. Die [Referenzeingaben](three-opening.md#direkter-test-des-arduino-programms-vom-27-dezember) FW, NEW und SHA gehören zu #2992. Das Profil für die interne Bank und der Vergleich der Symbolpositionen brauchen diese Referenz. Die ausgeführten Befehle kommen aus dem jeweils geprüften Programm. BOOT ist der [unveränderte Mega2560-Bootloader](README.md#standard-startup-and-timer-replays). OBJDUMP gehört zu Arduino AVR GCC 7.3.0. R ist das Verzeichnis dieses Dokuments. Ein neues Ausgabeverzeichnis außerhalb der Quellbäume verwenden. Assertions müssen aktiv sein. Die Kaltfahrten wurden mit PyPy 3.11 wiederholt. Beim alten Stand lieferten CPython 3.12 und PyPy dieselbe vollständige JSON-Datei.

### Gegenprobe auf #2994

`PRIOR` ist das unveränderte Arduino-Archiv #2994. Der alte Fehler ist ein erwartetes Ergebnis ausschließlich im Kontrollmodus. Der normale Prüfer muss diese Spur ablehnen.

```sh
set -eu
python3 -B "$R/joint_dated.py" prepare "$PRIOR" 3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4 "$out/old"
python3 -B "$R/solo_route.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/old" "$PRIOR" mesh "$out/old.json"
python3 -B "$R/solo_route_check.py" --control "$out/old.json"
python3 -B "$R/solo_route_stack.py" "$PRIOR"
```

Der erste Aufruf zur Positionsmeldung beginnt bei Takt 134.076.446. Das nominale Z liegt bei 256 Schritten. Der Motor steht auf 249. Der letzte Schritt in Richtung Bett erfolgt bei 134.253.356, somit 176.910 Takte zu spät. Die Gegenprobe liest die acht steigenden Schrittflanken in Richtung Bett aus der Schrittfolge und findet die letzte erst nach der Meldung.

### M400 auf dem neuen Stand

Die [neue Fahrt](solo_endpoint.py) verwendet denselben [Beobachter](solo_route.py). Der [getrennte Prüfer](solo_route_check.py) rekonstruiert Schalter, Position und Zeitpunkte der Befehle, ordnet alle empfangenen Bytes genau einer Registerlesung zu und prüft das Raster von PWM, ADC-Veröffentlichungen und Überläufen. Er verwirft zusätzlich zwölf Veränderungen der Messspur. Temperatur, Kraftsensor, EEPROM, Schalter und Zeitverhalten der Peripherie sind Modellannahmen. Die Motorposition ist die Anzahl der angeforderten Schritte. Schlupf und elektrische Eigenschaften sind nicht modelliert.

`CURRENT` steht für [1b16d032](https://github.com/Nibbels/Repetier-Firmware/tree/1b16d0320fe91624862b47eaf07987b5c74c0f00), `ARDUINO` für das Originalarchiv #2995 und `NATIVE` für #1431. Die Prüfsummen stehen im [Archivprüfer](solo_endpoint_audit.py). Die Skripte für Zeit und Bewegung nutzen den [Beobachter](three-opening.md) `OBS`. Die Zeitrechnung und die Replays jeweils in einem eigenen Prozess starten. Für den C28-Lauf braucht man einen C11-Compiler. Kein zusätzliches Werkzeugverzeichnis aus einem älteren Checkout in PYTHONPATH eintragen.

```sh
set -eu
audit="$R/solo_endpoint_audit.py"
python3 -B "$audit" prepare "$ARDUINO" "$out/app"
python3 -B "$audit" pair "$CURRENT" "$ARDUINO" "$NATIVE"
python3 -B "$audit" host "$CURRENT" "$ARDUINO"
python3 -B "$audit" math "$CURRENT" "$OBS" "$ARDUINO" "$out/math.json"
for mode in mesh level delayed blank corrupt stuck heated
do
    python3 -B "$R/solo_endpoint.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$mode" "$out/$mode.json"
    python3 -B "$R/solo_route_check.py" "$out/$mode.json"
done
python3 -B "$R/solo_query_sweep.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$out/sweep.json"
python3 -B "$R/solo_query_check.py" "$out/heated.json" "$out/sweep.json"
```

Der lokale Vorlauf und #2995 haben unterschiedliche ELF-Prüfsummen. Mit dem zugehörigen AVR-Objcopy nach `--strip-debug` ergibt sich in beiden Fällen SHA-256 `22d03aeec04210cacc39a4429d4487f5912e1623898a2eef874ca05ce14fdc88`. Die [Eingabeprüfung](solo_endpoint_inputs.py) unterscheidet die beiden ELF-Dateien. Anwendung in HEX, Maschinenbefehle ab dem Beginn der Textsektion, Symbole, simuliertes Flash und das Timer1-Pfadbudget stimmen überein. Für die kalten Vorläufe wird nur die geprüfte Timer1-Öffnung aus dem lokalen Interruptbericht benutzt. Die statische COMPB-Schranke stammt aus der CI mit aktivierter Konstantenverfolgung. Ohne diese Verfolgung bleibt im lokalen Bericht ein Pfad offen.

| Fall | RX-Bytes | Größtes Alter beim Lesen | Überlauf bis Quittung maximal | Letzter Z-Schritt vor erstem M114 |
|---|---:|---:|---:|---:|
| mesh | 62 | 585 | 791 | 15.918 |
| level | 62 | 798 | 766 | 17.373.066 |
| delayed | 62 | 572 | 729 | 12.345 |
| blank | 62 | 369 | 748 | keine Fahrt |
| corrupt | 62 | 417 | 789 | keine Fahrt |
| stuck | 62 | 456 | 710 | Referenzfahrt abgebrochen |
| heated | 85 | 585 | 812 | 21.610 |

Zeiten in CPU-Takten bei 16 MHz. Die kalte Fahrt fordert 40 mm/s an, die beheizte 98 mm/s. Bei der flachen Zelle bleibt der Motor auf Z = 256. Beim veränderlichen Profil liegt er bei X = 35 mm bereits auf 248, nach der Rückfahrt auf 256. Bei leerem oder beschädigtem Mesh und beim festgehaltenen X-Schalter blockiert die Firmware alle drei G1.

### Temperaturabfrage während der letzten Korrektur

Der ADC liefert konstante simulierte Temperaturen. 14 Freigaben, ein Timer3-Umlauf bei eingeschaltetem X4 und 2.527 Takte vom Eintritt in M104 S0 bis zum Abschalten sind beobachtet. Im Referenzfall ist das erste Byte von M105 640 Takte nach der letzten X-Flanke fertig. Für die [640 Varianten](solo_query_sweep.py) wird derselbe Zustand nach dieser Flanke übernommen. Nur der Empfang der fünf M105-Bytes wird verschoben. Die erste Fertigstellung liegt zwischen 126.499.946 und 126.500.585. Die Zweige enden am ersten M114. Die spätere Verarbeitung der Anfrage, Rückfahrt und Abschaltung sind nur Teil des vollständigen Kontrolllaufs.

Die Wiederholung mit der offiziellen ELF-Datei und dem CI-Interruptbericht lieferte dieselbe vollständige JSON-Datei wie der lokale Vorlauf. Alle 3.200 Lesungen erfolgten spätestens nach 736 Takten. In 319 Fällen war das erste Byte vor der tatsächlichen Z-Flanke fertig. Die Flanke lag in allen Varianten mindestens 21.524 Takte vor M114. Der [zweite Prüfer](solo_query_check.py) gleicht die unveränderte vollständige Fahrt ab, prüft alle Zeiten, die fortlaufenden Phasen und die sortierte Messfolge und verwirft sechs Gegenproben. Das ist eine vollständige Verschiebung um eine Byteperiode an dieser einen Stelle, keine Schranke für beliebige Telegramme.

### Archivvergleich und Zahlenbereiche

Die erneute Prüfung aller 204 Stellen mit Stackpointerwechseln liefert 816 Fälle. Die 530 unterschiedlichen Bytes der beiden Anwendungen entfallen auf 421 Bytes in Trampolinen, ein Byte im Konstruktorverweis und 108 Bytes in Sprungtabellen. Alle Ziele stimmen nach Auflösung überein. Der Produktionsvergleich der Z-Uhr prüft 67.502.076 Rechenfälle und 5.918 verknüpfte Paare zur Flankenfreigabe. Die Prüfungen für Mesh-Codec und Bremsweg laufen gegen denselben Quellstand.

C27 umfasst 65.536 Divisoren. C28 prüft 8.188 direkte AVR-Fälle und alle 2³¹ nichtnegativen Eingaben als Hostübersetzung mit 3.842 Vergleichen an Bereichsgrenzen. Pro Richtung ergeben die [Rampen](joint_arithmetic.py) 8.884 Plätze, 572.167 Takte für die Periode und 1.517.929 für die Wurzel. Die teuersten Kombinationen kosten 956 bzw. 944 Takte. Das sind Hilfsfunktionen ohne Konkurrenz durch die Interrupts. Aus den Einzelpreisen folgt keine Zulassung für einen Timer1-Takt oder eine Gruppengröße.
