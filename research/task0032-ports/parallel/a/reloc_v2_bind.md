# RF2000-X44 Solo, Bindung der kurzen V2-Fahrten an Originalarchive

[reloc_v2_bind.py](reloc_v2_bind.py) ordnet die [drei V2-Spuren](reloc_v2.md)
für 275 ms, 500 ms und 275 ms mit ASCII-M400 den beiden Programmen
eines geprüften Paars zu. Die vier Pilotdateien und ihre Prüfsummen
bleiben unverändert. Die vierzehn separaten Empfänger-Quelltests gehören
nicht zur Übertragung der drei AVR-Spuren.

## Wann die vorhandenen Spuren ausreichen

Die [gemeinsame Prüfung](refresh_bind.md) bindet Commit, ZIPs, Berichte,
Werkzeuge, Bootloader und Eingabemodell. Sie erzeugt HEX, Symbole und
Maschinenlisting erneut aus der jeweiligen ELF und prüft die tatsächlichen
Gates. Das V2-Modell umfasst zusätzlich den ursprünglichen Sender,
die Pause vor N238 und die beiden Verzweigungen. Die V2-Prüfung bindet
die Quellen per SHA-256, vergleicht die sechs zusätzlichen Schreibstellen
für Ausgabe und Empfangsmodus und kontrolliert die Zuordnung der Planer-,
FIFO- und Queue-Beobachter. Sie wiederholt die Auswertung der drei
Pilotspuren mit allen Gegenproben und prüft die vier Ergebniszeilen.

Eine Zuordnung ohne neuen AVR-Lauf verlangt gleiches HEX, gleiche
Symbolausgabe und Gleichheit sämtlicher neun Felder des interpretierten
Bilds einschließlich aller Flashbytes, des Datums, des anfänglichen
SRAM und der Befehle mit Operanden. Bei abweichendem Programm und
intakten Beobachtern ist eine neue Aufnahme nötig. Sind beide offiziellen
Modellmaschinen untereinander identisch, genügt auch dafür eine Aufnahme.

`V2 SOURCE` nennt zuerst das zu prüfende Bild, danach die Quelle der
Spuren. `pilot` übernimmt alle drei Originalspuren. `arduino` oder
`native` verwendet eine frische Aufnahme auf genau diesem Bild. Bei
einer solchen Aufnahme laufen der gemeinsame Vorlauf und beide
Verzweigungen mit der unveränderten Senderklasse. Das offizielle
Programm kommt direkt aus dem geprüften ZIP. Bei der Aufzeichnung wird
die tatsächliche ELF-ID gespeichert. Der Vergleich erwartet gegenüber
dem Piloten ausschließlich die einmalige Ersetzung dieser ID in seiner
Vergleichsvorlage. Zeiten, Befehle, Antworten und alle übrigen Rohbytes
müssen exakt übereinstimmen. Andere Ergebnisse benötigen eigene Prüfung.

## Wiederholung

Es gelten die [Voraussetzungen des Piloten](reloc_v2.md#wiederholung).
Die CPython-Umgebung benötigt zusätzlich NumPy für die importierten
Prüfmodule. `TRACES` enthält die drei unveränderten Pilotdateien.
`FRESH` ist ein separater vorhandener Arbeitsordner. Die Archivprüfsummen
und die vollständige Commit-ID stammen aus dem unabhängigen Bezug der
beiden Originalarchive.

```sh
A="$PORTS/parallel/a"
export PYTHONPATH="$A:$C:$PORTS"
set -- "$BASE" "$Z/2992.zip" "$Z/1436.zip" "$DUMP" "$Z/3000.zip" "$PILOT" "$TRACES" \
  --pair "$COMMIT" "$SHA_A" "$SHA_N" "$ARDUINO" "$NATIVE" --fresh "$FRESH"
python3 -B "$A/reloc_v2_bind.py" "$@" --inspect
```

Nur für eine noch fehlende Quelle mit Ausgabe `V2 SOURCE native native`
folgt diese Aufnahme. Bei `V2 SOURCE arduino arduino` lautet das Argument
`--capture arduino`. Die jeweilige Aufnahme legt ihren Unterordner neu
an und schreibt dort drei Spuren und `capture.json`. Das Laufprotokoll
belegt die Ausführung. Das Manifest bindet die gespeicherten Dateien
an Modell, Gates und Programm.

```sh
pypy3 -B "$A/reloc_v2_bind.py" "$@" --capture native
```

Bei vollständiger Identität mit dem Piloten genügt direkt der folgende
Endvergleich. Nur dieser Aufruf kann `V2 MATCH` melden.

```sh
python3 -B "$A/reloc_v2_bind.py" "$@"
```

Ohne `--pair` prüft das Programm nur den Piloten. Als Gegenprobe weisen
CPython und PyPy das alte Paar #3000/#1436 bereits an den abweichenden
Gate-Adressen zurück. Alle Aussagen beziehen sich auf die drei festen
Eingaben im Modell. Es gab keine Hardwareversuche.

## Vergleich auf f37aed6b

Arduino #3006 stimmt im interpretierten Bild mit dem Piloten überein.
Die drei mit #1442 erneut ausgeführten Verläufe stimmen bis auf die
jeweils geprüfte Bildkennung byteweise überein. Endzeiten 153.830.920
und 157.063.985 für 275 und 500 ms, 153.838.890 für die Kontrolle
mit ASCII-M400. SHA-256 des abschließenden Vergleichs mit LF
`510a9e299458c184aeb11d3988868a577bee2755f92c9223eee75f7e6d918437`.
[Die beiden zusätzlichen Pausen](reloc_short.md) verwenden denselben
Prüfweg. Übertragung auf die [unveränderten Programme](reloc_pair.md)
in #3007 und #1443.
