# X44 · Neustart mit dem erweiterten Schichtzustand

Der [Prüfer](reloc_reset.py) untersucht den lokalen Piloten mit
ELF-SHA-256 `9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`.
Er verwendet den STK500v2-Bootloader und die Werkzeugbindung aus
#1436. Die [Timer1-Tore](reloc_sites.py) stammen im Pilotmodus als
Strukturvergleich aus #3000. Der Lauf hat keinen CI-Status.

## Erwarteter Zustand bei main

Ausgangspunkt ist der [geprüfte WDRF-Rückweg](reset_pair.md) von
#3000. Der Prüfer berechnet dessen 5.594 Bytes neu und bildet daraus
den erwarteten Inhalt des Piloten. Zu den Änderungen gehören

- acht zusätzliche Nullbytes am Ende von `Printer::layers`,
- die vertauschten Anfangsbytes für Kühler und COMPB-Zähler,
- fünf unbenannte Datenbytes vor den RGB-Konstanten und
- vier versetzte Zeiger auf die Temperaturregler, den Speicher der
  Diagnosehistorie und deren Empfänger.

Die [Layoutprüfung](reloc_sites.py) gleicht alle 202 SRAM-Symbole
und die initialen Daten ab. Ursache und Cookie liegen bei 0x17dd
und 0x17de. Die 688 Datenbytes erfordern acht zusätzliche Durchläufe
der Kopierschleife zu je fünf Befehlen. Der Konstruktor bei 0xbb48
ist direkt erreichbar, wodurch ein Sprung entfällt. Das ergibt
23.514 Befehle bis main bei 0x59f2.

Bei 16 Ursachen bleibt das Programm im Bootmonitor, bei den 16 mit
WDRF stimmen alle 5.602 Bytes mit dem berechneten Zustand überein.
SHA-256 `5af3dc1f91311e627456ff7654085ed8235a40e4e9072aeddb592f0d54ae63df`.
Der Prüfer verwirft elf Änderungen am Neustart, vier in den
Initialisierern und elf an der Markerentscheidung. Der Markerbeleg
umfasst alle 32-Bit-Werte für jede der 32 Ursachen.

## Empfang nach WDRF

Für die [drei Eingaben](../../solo_pair_audit_watchdog.py) gelten
die bisherigen Prüfungen von Heizung, Schritten, Sperrzustand,
EEPROM, Ausgabe und vollständig verarbeiteten 127 Empfangsbytes.
Die folgenden Zeitpunkte in CPU-Takten wurden vor dem Kontrolllauf
als Sollwerte festgehalten. Sie sind an diesen Piloten gebunden.

| Eingabe | Markerprüfung | Sperre | Schleife | Erste Ringentnahme | Bytes bei Schleife | Ringspitze | Max. Lesealter |
|---|---:|---:|---:|---:|---:|---:|---:|
| enable | 10.349.154 | 10.352.359 | 10.353.015 | 10.392.826 | 127 | 127 | 116 |
| check | 10.339.102 | 10.342.464 | 10.343.433 | 10.384.068 | 9 | 122 | 288 |
| loop | 10.338.864 | 10.341.736 | 10.342.472 | 10.383.639 | 0 | 122 | 374 |

## Wiederholen

Ab `research/task0032-ports/parallel/a` mit PyPy 3.11, aktiven
Assertions, NetworkX 3.4.2 und den Eingaben des [Paarlaufs](reset_pair.md).
`BASE` ist der unveränderte Checkout 35798809. `W` enthält die Archive,
`DUMP` das ausführbare avr-objdump mit den benachbarten Werkzeugen.
`PILOT` bezeichnet das lokale Verzeichnis RF2000-X44.

Die fünf gemeinsamen Parameter sind in der Reihenfolge Arbeitsbaum, #2992, #1436, Werkzeug und #3000 anzugeben. Es folgt `--pilot` mit dem Verzeichnis oder `--pair` mit Commit, beiden SHA-256 und beiden Archiven in derselben Reihenfolge, jeweils Arduino vor Native.

`--reset-only` als letztes Argument begrenzt die Prüfung auf Reset
und Marker. Der Paarmodus verlangt den getesteten Commit, externe
SHA-256 beider Archive, die passende Arduino-Bindung im Native-Archiv,
identische Symbole und den identischen Bootloader. Beim vollständigen
Lauf kommen der IRQ-Bericht des Paares und der Vergleich aller drei
Verläufe auf beiden Bildern hinzu. Ein anderer Startzustand oder
geänderte Zeiten erfordern erneute Prüfung. Keine Aussage über
beliebige Empfangslagen oder das Verhalten am Gerät.
