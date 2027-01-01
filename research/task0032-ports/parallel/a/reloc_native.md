# RF2000-X44 · Nachprüfung des nativen Programms

[reloc_native.py](reloc_native.py) verbindet den [Vergleich der Ladebilder](reloc_coreless.md),
die [Heizpfade](native_heater.md), den nativen Start und die
Speichergrenzen. Die beiden historischen Einzelaufrufe bleiben erhalten.
Für den Schichtstand werden die Originalarchive und die dazugehörige
positive P0-Prüfung benötigt. Die Pilotwerte unten sind Vergleichswerte.

## Bindung der P0-Prüfung

Für ein bereits geprüftes Paar liefert der eingebettete A73-Bericht die
Referenz. Liegt die strenge Prüfung erst nach Archivierung vor, verlangt
`--strict` deren vollständigen Bericht mit **dem SHA-256 des tatsächlichen
Arduino-ZIP** sowie den separat geprüften Ordner `task0034`. Der SHA-256
des Berichts und die Prüfsumme der 45 Python-Werkzeuge werden unabhängig
von den beiden ZIP-Prüfsummen vorgegeben. Für die Werkzeuge wird wie bei
[reloc_coreless](reloc_coreless.py) über die sortierte Folge aus Dateiname,
Nullbyte und binärem SHA-256 der Datei gehasht.

Der frühere Bericht bleibt unverändert. Der Prüfer vergleicht die
gemeinsamen Felder aller vier Boards. Bei einem früheren negativen
Befund ersetzt nur die im neuen Bericht geprüfte Registerzuordnung die
alte Diagnose. Die Bepreisung der EEPROM-Zugriffe und die neu ermittelten
Grenzen müssen aus der vollständigen strengen Prüfung stammen. Auch die
ursprüngliche Werkzeugbindung des getesteten Firmwarestands bleibt bei
`--strict` bestehen. Der Prüfer wiederholt alle vier gemeinsamen und
44 boardspezifischen P0-Entscheidungen. Die negativen Tests weist der
festgelegte Bericht nach, 417 beim historischen Paar, 470 beim neuen.
Ein eingebetteter Bericht ohne bestätigte Freigabe und ohne gesonderten
strengen Nachweis reicht nicht. Die Ausgabe trennt `archivedP0` und
`strictReplay`. Sie ändert keinen CI-Status.

## Native Wiederholung

Die Referenz-ELF-Prüfsumme dient ausschließlich zur Auswahl des für den
jeweiligen Stand geprüften Adresssatzes. Maschinencode, Sprungziele,
Symbole, Interruptgraphen, Registerschreibstellen, Heizung, Abschaltung
und Fortschrittsprüfung stammen aus dem nativen Archiv. Die drei
benötigten Sketchtexte werden weiterhin gegen beide Bauwege geprüft.
Die sechs [Heizgegenproben](native_heater.py) und acht
[Layoutgegenproben](native_layout.py) bleiben erhalten. Bei der
Gegenprobe mit 1 684 Vordergrundbytes wächst der vermeintliche Rest
um 50 auf 770 bzw. 762 Bytes. Beide Werte werden abgewiesen.

Die Startprüfung verfolgt das einmalige Kopieren und Löschen der
getrennten SRAM-Abschnitte, die Speicherung der Resetursache und den
Konstruktor bis zum Aufruf von main. Nur beim historischen Paar darf
der geprüfte Trampolinplatz für dasselbe Konstruktorziel abweichen. Die
native Vordergrundrechnung prüft alle sechs geschützten Aufrufstellen
und zählt die erreichbaren Kontexte ohne Homing-Ausschlüsse neu.
Die IRQ-Tiefe ergibt sich aus dem selbstgesperrten Timer1 und dem
größten darunter zugelassenen Vektor. Anfangszustand, gültige Objekte,
AVR-ABI und Registerzuständigkeiten bleiben vorausgesetzt.

| Größe | #3000 und #1436 | Lokaler Pilot 9c95d83b |
|---|---:|---:|
| Initialisierte SRAM-Bytes | 680 | 688 |
| Statisch belegt | 5 594 | 5 602 |
| Vordergrundkontexte der Stackrechnung | 8 743 | 8 788 |
| Vordergrund und IRQ in Bytes | 1 734 + 144 | 1 734 + 144 |
| Freie Bytes vor dem modellierten Stack | 720 | 712 |
| Abstand vor 0x20000 und bis 0x3e000 | 256 / 5 956 | 256 / 5 560 |

Der Pilotabgleich verwendet die schon gemessenen Vordergrund- und
IRQ-Werte. Die 18 PROGMEM-Abschnitte enthalten 19 689 Bytes bis
einschließlich 0x5090. Der Stack reicht gemäß dieser Rechnung bis
einschließlich 0x1aaa. Die vier Layoutmutationen am Pilotbild wurden
abgewiesen. Das offizielle Paar muss seine eigenen Grenzen bestätigen.

## Aufruf aus parallel/a

CPython ab 3.11 in einem frischen Prozess mit aktiven Assertions,
NetworkX 3.4.2 und den geprüften Werkzeugen wie bei den Gegenlinks.
Die externe Wiederholung braucht zwei getrennte Werkzeugstände.
`TREE` bezeichnet den unveränderten Checkout des getesteten Commits,
`REVIEWED_TASK0034` den Ordner der unabhängig qualifizierten P0-Werkzeuge.

```sh
python3 -B reloc_native.py "$C48" 3000.zip 1436.zip "$AVR_BIN"
python3 -B reloc_native.py "$TREE" "$ARDUINO" "$NATIVE" "$AVR_BIN" \
  --pair "$REV" "$SHA_A" "$SHA_N" "$SHA_TOOLS" "$SHA_REPORT" \
  --strict "$STRICT_JSON" "$REVIEWED_TASK0034"
```

Für den positiven eingebetteten Bericht entfallen `--strict` und
seine zwei Argumente. Dann stammen die geprüften Werkzeuge aus
`TREE/tools/task0034`. `--counterlinks` führt nach der Prüfung
der Referenz zusätzlich alle vier Gegenlinks aus.

`--reset "$BASE357" 2992.zip 1436.zip 3000.zip` startet die
[Reset- und Markerprüfung](reloc_reset.md) im eigenen Prozess mit
denselben Paarpins. Mit zusätzlichem `--histories` folgen die drei
WDRF-Verläufe auf beiden Bildern. Für lange Läufe kann der vollständige
Resetprüfer separat mit PyPy aufgerufen werden. Ohne diese Optionen
beschränkt sich die Startprüfung auf die Analyse des Maschinencodes.
Keine Gerätefreigabe. `releaseProof=False`.
