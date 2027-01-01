# Erkennen unveränderter Programme und Eingaben der Bewegungsprüfungen

[Vergleich](reloc_pair.py) unter Python ab 3.11 mit aktiven Assertions.
Pro Aufruf ein vollständiges Archivpaar und dessen unabhängig
erfasste Revision und ZIP-Prüfsummen. Der erste Lauf liefert den
Vergleichswert. Der folgende Aufruf verlangt mit `--expect` genau
diesen Wert. Jede tatsächliche P0-Entscheidung gehört weiter zum
geprüften Stand. Für die Gleichheit der Ausführungen zählen folgende
Gruppen.

* Alle vier Zielvarianten getrennt nach Arduino und Native.
  Jeweils vollständiges ELF einschließlich Debug-Informationen,
  Anwendungs-HEX, EEPROM, Recovery-Text, Linkerskript, Symbole,
  Verifikation, alle Befehlszeilen mit Adresse und Maschinenbytes,
  Abschnitts- und Verbrauchsangaben aus der Bauübersicht. Dazu bei
  Arduino beide Bootladerdateien und 200 Sketch-Quellen je Variante.
  Bei Native die gelesenen Abhängigkeiten samt Prüfsumme.
* Ergebnisse von 0039 zum Bauvergleich und zu Timer0, einschließlich
  der Bedingungen und Gegenproben. Jeder native Bericht verweist
  auf das jeweilige Arduino-Archiv.
* 22 JSON-Berichte zu 0032. Die große Schuldenprüfung wird
  fortlaufend bis zur Revision und Metadatentabelle gehasht.
  Damit gehen auch alle Zeitfolgen ein. Außerdem 18 Protokolle
  und alle 174 Quelldateien des Mesh-Prüfpakets. Dessen innere
  Prüfsummen werden gegen die enthaltenen Dateien geprüft.
* Getrennt geprüft werden die wechselnden Revisionsangaben, die
  Verweise auf Listing, Map, native Eingabeprüfung und Archiv sowie
  der Hash des inneren Quellpakets. Die verstrichene Host-Laufzeit
  und die Reihenfolge der parallelen Logzeilen zur E-Schuld tragen
  keine Firmwarezeit. Die Reihenfolge der Ereignisse in den
  Messdaten bleibt erhalten.

Die Map und die Auswertung der nativen Eingaben bleiben Teil der
[separaten Bauprüfung](reloc_native.md). Das Verfahren erlaubt allein
keine Aussage über die Gleichwertigkeit eines neuen Compilers oder
eines geänderten P0-Prüfers.

Kontrollpaar #3005 und #1441 zu 25b4c05f.
Vergleichswert `132cf6f74971e614f62a72660ec8b44a7de8f2a50e002399648d1c65c853bd16`.
Bei #3004 und #1440 stimmen die acht Programmdateien mit dem
Kontrollpaar überein. Das frühere Paar scheitert trotzdem wie
vorgesehen. Im Arduino-Archiv fehlen der vollständige E-Bericht
und das gemeinsame Zeitfenster.

## f37aed6b und 64cd6eef

[Die sieben Prüferänderungen](https://github.com/Nibbels/Repetier-Firmware/compare/f37aed6bc53913fe7100cc0869e352e302e53b6a...64cd6eefc3847c3d96bcda732c37d0db136f45ec)
lassen die 200 Sketchquellen, alle acht ELF und Anwendungs-HEX
sowie die oben erfassten Prüfeingaben und Ergebnisse unverändert.
Auf beiden Paaren lautet der Vergleichswert
`08b14d0f6281feae32302f77e31692fa357e1849c7b9a70841cbe70d5bb69a78`. Der Vergleich umfasst die 22 Berichte,
18 Protokolle und 174 Quellen. Die zusätzliche P0-Prüfung bleibt
ausgenommen. Zuerst #3006/#1442, dann #3007/#1443 mit `--expect`.
Argumente vor beiden ZIP-Pfaden je Zeile, jeweils getrennt durch Leerzeichen.

```text
f37aed6bc53913fe7100cc0869e352e302e53b6a 5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73
64cd6eefc3847c3d96bcda732c37d0db136f45ec 78a96fe7ba4edc5f2908aedf3a4604f1ad2c786110e41f0b335129613b82c16c 256ec42e4d358db4c5e7ee6a87befb66596ba690b268efa5d7d87ff9ac78aabb
```

Der ursprüngliche P0-Bericht von #3006 ist negativ und bleibt es.
Der eingebettete Bericht von #3007 trägt SHA-256
`30f12250d0d24816540b1932c1830d5269a736553758c4c9a5f2165702e26cac` und besteht 48 Entscheidungen
mit 470 Gegenproben. Kopplung des Berichts an beide Bauwege,
strenge Auswertung, Bau der nativen Anwendung und Erhalt der
Originale separat prüfen. Es gibt keine Übertragung auf andere
Firmwarebilder oder Geräte.

## Strenger Vergleich am Original

[Der unabhängige Lauf](reloc_strict.py) verwendet die unveränderten
Archive und den Checkout von 64cd6eef. Die Prüfer für #3007 sind
dieselben, die zuvor auf dem Archiv #3006 die unabhängige Rechnung
bestanden haben. Die SHA-256 der Ausgabedatei beträgt
`514ce9ff2f060f3976c4362d73e7e78fdef64ce402e837ba976384fe3c7d3231`.
Der eingebettete Bericht hat seinen eigenen Eingabewert von vor
dem Packen des ZIP. Nach Prüfung beider Werte stimmt jedes weitere
Feld mit dem unabhängigen Lauf überein. Alle 28 erwähnten
Bilddateien werden gegen ihre eigene Prüfsumme geprüft.

Beim Abgleich der beiden strengen Auswertungen von #3006 und #3007
unterscheiden sich zusätzlich zu Revision und ZIP genau acht Werte.
Je Board sind dies die Prüfsummen von Listing und Linker-Map. Im
Listing ändert sich nur das temporäre Bauverzeichnis. In der Map
ändert sich auch der temporäre Dateiname vor den LTO-Partitionen.
Nach Ersetzung dieser beiden Namensbestandteile stimmt jedes Byte
überein. Vergleichswert über die Gesamtdaten
`7456349a1b22603a52e56686509005e0e1d483e17395f6e5513c0a5161c2b3b9`.

Mit Python 3.12 und aktiven Assertions. Für die aktuelle Prüfung
reichen das [gesicherte Original](https://github.com/Nibbels/Repetier-Firmware/blob/e79b66ee4483fa6b14a9860da6cffc5121c2d849/coordination/tasks/Task0032-auto.md#dauerhafte-eingaben-für-den-schichtstand),
die Werkzeuge und der Checkout. Das ursprüngliche #3006-Paar
ist nur für den zusätzlichen historischen Vergleich erforderlich.

```sh
REV=64cd6eefc3847c3d96bcda732c37d0db136f45ec
SHA=78a96fe7ba4edc5f2908aedf3a4604f1ad2c786110e41f0b335129613b82c16c
python3 -B "$FW/tools/task0034/global-a73-evidence.py" "$ZIP" "$SHA" "$REV" \
  --linked --require-p0-proof > "$OUT/strict.json"
python3 -B "$A/reloc_strict.py" "$ZIP" "$OUT/strict.json"
python3 -B "$FW/tools/task0034/review-lto-stores.py" "$ZIP" "$SHA" "$AVR_BIN"
```

Der letzte Aufruf reproduziert alle vier Ladebilder und prüft
4.780, 4.906, 4.906 und 4.794 Speicherzugriffe. SHA-256 der vier
Ausgabezeilen mit LF
`ab5ba7b7f0f04a80962c1ce57b43676e594dee45bb3f36248bcc1cd0f08cfb75`.
