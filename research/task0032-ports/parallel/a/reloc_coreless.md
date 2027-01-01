# RF2000-X44 Solo · Gegenlinks ohne Arduino-Core

Der [Prüfer](reloc_coreless.py) führt die Gegenlinks aus
[solo_coreless](../../solo_coreless.md) auf den festgelegten
Speicheraufteilungen aus. Die vier Links am Referenzpaar
#3000/#1436 wurden auch mit dem unveränderten Prüfer wiederholt.
Für den Schichtstand liegt hier erst das lokale Arduino-Pilotprogramm
mit ELF-SHA-256
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`
vor. Ein offizielles neues Paar bleibt separat zu prüfen.

| Prüfung | #3000 / #1436 | #3004 / #1440 | Lokaler Pilot |
|---|---:|---:|---:|
| Geladene Bytes | 247 996 | 247 894 | 248 392 |
| Statisches SRAM einschließlich .noinit | 5 594 | 5 594 | 5 602 |
| Direkte / hohe Ziele | 103 / 74 | 103 / 74 | 115 / 62 |
| Aufgelöstes Konstruktorziel | 0x3b2ec | 0x3b286 | 0xbb48 |
| Tabellenverteiler | 0x3c2fa | 0x3c294 | 0xcb56 |
| Erstes Cookie-Byte im SRAM | 0x17d6 | 0x17d6 | 0x17de |
| 51 Arduino-Objekte ohne generiertes .ino-Objekt | 421 / 1 / 108 | 438 / 1 / 110 | 426 / 0 / 93 |
| 52 Arduino-Objekte ohne Archiv | 422 / 2 / 102 | 431 / 1 / 105 | 428 / 0 / 87 |
| Archiviertes P0-Software-Gate | erfüllt | **nicht erfüllt** | kein CI-Bericht |

Die letzten beiden Zahlenfolgen zählen die gegenüber dem ursprünglichen
Arduino-Bild veränderten Bytes in den Trampolinen, im Konstruktorplatz
und in den Sprungtabellen. Der Resetvektor springt weiterhin zur CRT
bei 0x5094. Im Pilotprogramm verweist der Konstruktorplatz bei 0x5092
direkt auf die Funktion. Die 57 Vektoren, die 177 Trampolinziele,
das aufgelöste Konstruktorziel und alle 269 Einträge in 13 Tabellen
stimmen innerhalb jedes Vergleichs überein. Jede andere Änderung im
Ladebild führt zum Abbruch. Die 19 Einzelmutationen je Bild betreffen
auch den Wiederanlauf und die initialisierten Daten.

Mit allen 52 Arduino-Objekten und einem durch `avr-ar t` als leer
bestätigten Archiv an der Stelle von `core.a` ergibt sich das jeweilige
Arduino-Ladebild bytegenau. Der Pilot liefert dafür SHA-256
`1e0b6de4cf69f4c028d10ef47883ef71317cffd197490682c9f46abf96ad4c4b`.
Die 51 gemeinsamen Arduino-Objekte ergeben im Piloten SHA-256
`a8e1a2be74207d951ebc2d957d69bbe5bd6b495e7c202ec30818d738c60b50b3`.
Erst am offiziellen Paar müssen sowohl dieser Gegenlink mit dessen
eigenen Objekten als auch der vierte Link mit 51 nativen Objekten
das dortige native Ladebild exakt liefern. Alle Gegenlinks verlangen
dieselben 75 ausgewählten Archivmitglieder und den ATmega2560-CRT.
Die CMake-Berichte werden verglichen. Ein eigener CMake-Bau liegt
außerhalb dieses Prüfers.

## Herkunft und Wiederholung

Linux, CPython ab 3.11 mit aktiven Assertions, NetworkX 3.4.2,
Git und das vertrauenswürdige AVR-GCC-Paket
7.3.0-atmel3.6.1-arduino7. Die Aufrufe erfolgen aus `parallel/a`.
Für den Paarlauf sind der saubere Checkout des getesteten Commits
und die unveränderten Originalarchive mit unabhängig bestätigten
SHA-256 in der Reihenfolge Arduino und Native erforderlich.
`AVR_BIN` ist der absolute bin-Ordner.

```sh
python3 -B reloc_coreless.py "$C48" 3000.zip 1436.zip "$AVR_BIN"
python3 -B reloc_coreless.py "$C48" 3000.zip 1436.zip "$AVR_BIN" --pilot "$SOURCE" "$X44_DIR"
python3 -B reloc_coreless.py "$CHECKOUT" "$ARDUINO" "$NATIVE" "$AVR_BIN" --pair "$REV" "$SHA_A" "$SHA_N"
```

Der Pilot bindet die 200 Quellen, die Sketch-Kopien, die 52 lokalen
Objekte, das Linkerskript, die Linker-Map, ELF, HEX und die Reihenfolge
der Objekte. Lokale Pfade können insbesondere die Objekt- und
Map-Prüfsummen ändern. Der Piloteingang ist auf diesen einen belegten
Dateisatz begrenzt. Die Archive #3000/#1436 liefern die unabhängige
Referenz für Werkzeuge und Bibliotheken. Deren P0-Befund gilt nur
für den damaligen Stand.

Am offiziellen Paar werden auch die 45 Prüferskripte, 28 Werkzeugdateien,
alle 220 nativen Abhängigkeiten, fünf Bibliotheks- und CRT-Dateien
sowie die nativen Objektprüfsummen abgeglichen. Der Prüfer liest die
drei ELF-Programmheader, vergleicht alle Ladebytes und erzeugt HEX,
Symbole und Maschinenzeilen erneut. Die 13 erwarteten Tabellen
müssen die ursprüngliche Wortprüfung und die Prüfung der zugehörigen
Indexgrenzen bestehen. Ein abweichender Quell-, Werkzeug- oder
Programmstand verlangt eine neue Zuordnung.

Ein fehlendes P0-Software-Gate verhindert den erfolgreichen Paarabschluss.
#3004/#1440 dient bei den im Programm festgelegten `ADS`-Pins als
Gegenprobe. Der Prüfer meldet den offenen P0-Befund bereits vor den
Links und endet nach der Diagnose mit Fehlerstatus. Vertauschte
Archive, ein anderer Checkout oder deaktivierte Assertions scheitern
bereits vor dem Link. Der Bericht erteilt keine Gerätefreigabe.
