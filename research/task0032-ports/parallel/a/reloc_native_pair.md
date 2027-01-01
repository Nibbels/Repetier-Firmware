# RF2000-X44 Solo, Paar #3006 / #1442

Stand [f37aed6b](https://github.com/Nibbels/Repetier-Firmware/commit/f37aed6bc53913fe7100cc0869e352e302e53b6a).
Der archivierte P0-Bericht in #3006 war negativ. Der gesonderte
strenge Bericht für genau dieses Archiv besteht 48 Entscheidungen
und 470 Gegenproben. Das ändert die ursprüngliche CI nicht.

## Start und Gegenlinks

Je 248.392 geladene Bytes, 115 direkte und 62 hohe Funktionsziele.
Der Konstruktor bei 0xbb48 ist direkt erreichbar. Die
[vier Gegenlinks](reloc_coreless.md) wurden mit den Originalobjekten
wiederholt. Der Lauf mit 51 nativen Objekten und der mit den
51 gemeinsamen Arduino-Objekten ergaben beide das native Ladebild.
Die 52 Arduino-Objekte mit leerem Archiv ergeben das Arduino-Bild.
Gegenüber dem Arduino-Bild ändern sich bei den beiden 51er-Links
426 / 0 / 93 Bytes in Trampolinen, Konstruktorplatz und Tabellen,
beim 52er-Link ohne Archiv 428 / 0 / 87. Die aufgelösten Ziele
bleiben erhalten.

Die beiden Programme bestätigen die [Resetmatrix](reloc_reset.md).
Je 16 Ursachen verbleiben im Bootmonitor, die 16 mit WDRF erreichen
nach 23.514 Befehlen den gleichen erwarteten Zustand aller
5.602 Bytes. Je 11 Start-, vier Initialisierungs- und elf
Markergegenproben wurden verworfen. Die drei seriellen WDRF-Verläufe
auf beiden Bildern erreichten alle vorab festgelegten Zeitpunkte.
Für `enable`, `check` und `loop` wurden je 127 Bytes vollständig
verarbeitet. Die maximalen Lesealter betragen 116, 288 und 374
Takte, die höchsten Ringbelegungen 127, 122 und 122 Bytes.

## Speicher und Heizpfade

Die 18 PROGMEM-Abschnitte enden bei 0x5090. Die Flashabstände
betragen 256 und 5.560 Bytes. Der native Stack benötigt im geprüften
Modell bei 8.788 Kontextzuständen und sechs geschützten Aufrufstellen
1.734 Bytes im Vordergrund und 144 für IRQs. Es bleiben 712 Bytes.
Die Layoutprüfung erkennt alle acht Änderungen.

Die [native Neuberechnung](reloc_native.md) bestätigt 681
Vordergrundkontexte, 1.300 direkte MMIO-Schreibstellen, 4.794 indirekte
Speicherungen und 115 Systemregisterstellen. Unter den
[Bedingungen der Heizrechnung](native_heater.md) gelten 719 Takte
bis zur Freigabe, 176 bis zur letzten steigenden Heizflanke und
41 bis zur Watchdog-Flanke bei einer Schutzfrist von 1.024 Takten.
Die bedingte Grenze vom Timer3-Vergleich bis zu beiden niedrigen
Heizausgängen beträgt 22.357 Takte. Hier gehen 1.394 Takte für die
Timer1-Sperre ein. Die 24 eigenen Takte im Notstoppzweig umfassen
keine mögliche Unterbrechung vor CLI. Sechs Heizgegenproben
wurden zurückgewiesen. Keine Aussage über die allgemeine RX-Frist,
keine physische Abnahme.

## Nachvollziehen

Aus dem Verzeichnis `parallel/a` mit der Umgebung der
[Startprüfung](reloc_native.md). `STRICT` ist der unveränderte
JSON-Bericht, `REVIEW` enthält die dafür geprüften 45 Skripte und
`TREE` ist der saubere Stand des getesteten Commits. Die zusätzlichen WDRF-Fahrten
laufen separat in PyPy. Alle Archivpins gelten in der angegebenen
Reihenfolge.

```bash
pair=(--pair f37aed6bc53913fe7100cc0869e352e302e53b6a \
  5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb \
  ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73)
python3 -B reloc_native.py "$TREE" "$Z/3006.zip" "$Z/1442.zip" "$AVR_BIN" "${pair[@]}" \
  778c9f017bef75c77f0e5935638ba929330cecd1277cb5753bf6cf9ec9da58bd \
  f5e59badb4e0e5ccb3771d02f85241cc7bd448986520b9e847f652e8450dc0b0 \
  --strict "$STRICT" "$REVIEW" --counterlinks
pypy3 -B reloc_reset.py "$BASE357" "$Z/2992.zip" "$Z/1436.zip" "$AVR_BIN/avr-objdump" \
  "$Z/3000.zip" "${pair[@]}" "$Z/3006.zip" "$Z/1442.zip"
```

SHA-256 der vollständigen Ausgaben mit LF, in dieser Reihenfolge

- `3985df886986d5cb7ab4a0312f794c6a4a3a324b900b8b4687d9dab073ce0420`
- `8b3d410d7e22622b0995db0d923bedfd3169982174fc84aaf33fdde7908f583f`

## Folgepaar #3007 / #1443

Auf [64cd6eef](https://github.com/Nibbels/Repetier-Firmware/commit/64cd6eefc3847c3d96bcda732c37d0db136f45ec)
bestätigt der in #3007 eingebettete P0-Bericht alle 48 Prüfungen und
470 Gegenproben. Beide Ladebilder stimmen mit ihren jeweiligen Vorgängern
überein. Alle vier Gegenlinks, Speichergrenzen, Heizpfade und beide
Resetmatrizen wurden erneut geprüft. Es bleiben 712 Bytes SRAM und die
bedingten Grenzen von 22.357 und 719 Takten. Die sechs seriellen
WDRF-Verläufe stammen weiterhin aus #3006 / #1442.

Mit `TREE` auf diesem Folgestand ergibt sich für die vollständige Ausgabe
mit LF der SHA-256 `aa4271e475b592fc9ccd423a4b60249197f2ac5e3c4e3848b30d70819518161f`.

```bash
python3 -B -u reloc_native.py "$TREE" "$Z/3007.zip" "$Z/1443.zip" "$AVR_BIN" \
  --pair 64cd6eefc3847c3d96bcda732c37d0db136f45ec \
  78a96fe7ba4edc5f2908aedf3a4604f1ad2c786110e41f0b335129613b82c16c \
  256ec42e4d358db4c5e7ee6a87befb66596ba690b268efa5d7d87ff9ac78aabb \
  778c9f017bef75c77f0e5935638ba929330cecd1277cb5753bf6cf9ec9da58bd \
  30f12250d0d24816540b1932c1830d5269a736553758c4c9a5f2165702e26cac \
  --counterlinks --reset "$BASE357" "$Z/2992.zip" "$Z/1436.zip" "$Z/3000.zip"
```
