# RF2000-X44 Solo · Reproduzierbarkeit des CMake-Ziels

[reloc_cmake.py](reloc_cmake.py) verwendet die Vergleichslogik von
[solo_cmake_repeat.py](../../solo_cmake_repeat.py). Die beiden externen
Archivprüfsummen, Commit, sauberer Quellbaum und Paarbericht sind
Voraussetzungen. Das Datum stammt aus Git. Das native CI-ELF liefert
die Vergleichssumme nach Entfernen der Debug-Informationen. Geprüft
werden auch Werkzeug- und Bootloaderdateien. Es gilt jeweils eine
feste Größe für Flash und statisches SRAM.

## Kontrolllauf auf 40a98a21

[Arduino #3004](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575346)
scheiterte nach dem Bau beim Bewegungsreplay für RF2000.
[Native #1440](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53163575423)
war grün. Dieser Lauf belegt die Reproduktion des nativen X44-Bildes
vor den Änderungen an der Schichtbestätigung.

* 247.894 Flashbytes und 5.594 statische SRAM-Bytes. Direkter Aufruf
  und CMake 3.31.6 erzeugen das native HEX aus #1440 mit SHA-256
  `3b1cbbee65f05033e04fcbb8a880546a677d8f55b8e368e4501ecaf9853c11ff`.
  Die vollständigen lokalen ELF-Dateien stimmen untereinander überein.
  Gegenüber CI stimmt das von Debug-Daten befreite ELF mit
  `225b0333f50cc3e04503682e3ef9e266e7ed774e259bbcbedd2230721e3f5d7d`.
* 51 Übersetzungsaufrufe, 220 Abhängigkeiten, fünf Bibliotheken und
  Startobjekte zusammen, 74 Eingaben. Ein weiterer Bau lässt Zeit und
  Inhalt der geprüften Ausgaben unverändert. Ohne Board, mit zwei
  Boards, ohne Werkzeugpfad und ohne Bootloader scheitert die
  Konfiguration jeweils aus dem vorgesehenen Grund.

Mit aktiven Assertions, Linux und der AVR-Installation aus dem
[ersten Vergleich](../../solo_cmake_repeat.md) ab diesem Verzeichnis.

```sh
python3 -B reloc_cmake.py "$CHECKOUT" "$AVR_BIN" "$BOOT_HEX" "$CMAKE" \
  40a98a217828e93f432119ed5cdaab15132be397 \
  05594bf661c809a6363dec737b05e9ec413be64c78ff79203fee709ff2920cee \
  667df5032581229778ecfe813cbf85c7c1dfb5241646e8c7fc4bfee4844c6baf \
  3004.zip 1440.zip
```

Der Befund ersetzt weder die Paarprüfung für geänderte Programme
noch eine Ausführung der Drucktests. `releaseProof=False`.

## Schichtstand f37aed6b

Wiederholung mit den [Eingaben für #3006 und #1442](reloc_native_pair.md)
in gleicher Reihenfolge. CMake 3.31.6, vier ungültige Konfigurationen
verworfen. Je 51 Aufrufe, 220 Abhängigkeiten, fünf Bibliotheken und
Startobjekte zusammen, 74 Eingaben. Zweiter Bau unverändert.
CLI und CMake reproduzieren das X44-Anwendungs-HEX aus #1442 sowie
das von Debug-Informationen befreite Programm.

| Vergleich | SHA-256 |
|---|---|
| Anwendungs-HEX | `29edb6ecd394d81ed64cf595401eda3211c029630eba67da44236d56fe3102ae` |
| ELF ohne Debug-Informationen | `263bb6b48219508e154ac4139bfdc88a6a7db2c8173e8dd907d28d66d79926ae` |
| Vollständiges ELF der beiden lokalen Bauten | `cec653da2d91abd10499464478297a790ba15307ed2533d7e2d57055e54217fa` |

## X44 auf 64cd6eef

[Arduino #3007 und Native #1443](reloc_pair.md#f37aed6b-und-64cd6eef)
mit den dort angegebenen Eingaben unter CMake 3.31.6 wiederholt.
Alle vier Konfigurationsgegenproben bestanden. Je 51 Befehle,
220 Abhängigkeiten, fünf Bibliotheks- und Startobjekte und 74
Eingaben stimmen überein. Nach erneutem Bau keine Änderung.
Die vollständigen lokalen ELF aus CLI und CMake haben beide
SHA-256 `6bca64644aaddc8e206b65d8de726345e90da913db526a21a038a1446c91a9b9`.
Das ELF mit Debug-Informationen in CI hat eine eigene Prüfsumme.
Das Anwendungs-HEX und das von Debug-Informationen befreite Programm
sind in allen drei Fällen bytegleich und haben die beiden oben für
#1442 genannten Prüfsummen.
