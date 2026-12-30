# X44 · Welche Aussagen der direkten Sperren für alle vier Bilder gelten

**Die bedingten Rechnungen an `0xe802` mit `0x1168a` und `0x27812`
lassen sich von Arduino #2995 auf Native #1431, Arduino #3000 und
Native #1436 übertragen.** Das betrifft den [Timer1-Rückweg](wait_activereturn.md),
die [Heizprüfungen](wait_activelease.md), die
[Einstellungsfehler](wait_activesettings.md) und die
[Aufrufer der gemeinsamen Abschaltung](wait_activedirect.md).
Alle jeweiligen Voraussetzungen bleiben bestehen. Die Aussage endet
mit der ersten abgebauten Empfangslücke.

Insbesondere erfordert die Anwendung auf die V2-Fahrt die dort
angegebene Befehlsausgabe, Queue, Bedien- und Scanbedingungen. Für
jede Anwendung müssen die betreffenden Zustände, Uhren und
Eingabeabstände im Zielbild gelten. Eine abweichende M115-Antwort
kann das Verhalten der Gegenstelle ändern. Der Bildvergleich liefert
keine gemeinsame Vorgeschichte, keinen erneuten Fahrversuch und keine
Hardwarefreigabe.

## Was sich im Flash ändert

Der [Prüfer](wait_activeimages.py) verwendet die
[Bindung von Archiv, Commit, ELF und HEX](wait_grant_pair.py).
#2995 und #1431 stammen von `1b16d032`, #3000 und #1436 von
`c48c392c`. Gegenüber #2995 ändern sich folgende Anzahlen von Bytes.

| Bild | Sprungtrampoline | Konstruktorzeiger | Sprungtabellen | M115-Datum |
|---|---:|---:|---:|---:|
| Native #1431 | 421 | 1 | 108 | 0 |
| Arduino #3000 | 0 | 0 | 0 | 1 |
| Native #1436 | 421 | 1 | 108 | 1 |

Bei den beiden jüngeren Bildern steht an `0x1191` in
`Com::tFirmware` eine 8 anstelle der 7 im Datum. Der Vergleich nutzt
zum Abgrenzen des Datums eine Kopie. Alle Befehls- und Graphprüfungen
lesen die Originalbytes.

Der Prüfer löst jeden der 269 Einträge in 13 Tabellen nach Position
auf und vergleicht Ziel **und** Zwischensprung. 75 Einträge verwenden
je einen zusätzlichen JMP. Auch der Konstruktor erreicht in allen
Bildern `0x3b2ec` über einen JMP. Der
[Vordergrundgraph](../solo_native_stack.py) stimmt nach Auflösung
der Trampoline einschließlich aller 4.678 Aufrufstellen überein.
Für die Voraussetzungen an Besitz und gültige Objekte gilt weiterhin
die normale Register- und Stackverwendung. Die Werte einzelner
Trampolinzeiger während einer früheren Ausgabe können sich unterscheiden.

## Welche Befehle und Daten die Rechnung benutzt

* Ohne Trampoline bleiben 89.867 Vordergrundadressen. Die Interruptgraphen
  stimmen mit Rückkehrkontext an 8.670 Befehlsadressen überein.
  Zusammen mit den Vektorsprüngen sind es nach Abzug der Überlappungen
  97.427 Adressen. Befehlslänge, Opcode, Operanden und Flash-Bytes
  stimmen dort einzeln überein.
* Die [Adressen der zehn IRQ-Flashlesungen](../solo_auto_transfer.py)
  liegen sämtlich ab `0x1220` und vor `0x5092`. Das schließt die
  Datumsziffer sowie alle abweichenden Tabellen- und Trampolinbytes
  aus. Auch kein Befehlswort überdeckt die Firmwarekennung.
* Ab `0x27810` enthalten die 934 erreichbaren Vordergrundadressen
  einschließlich aller Helfer bis zur Rückkehr kein LPM oder ELPM.
  Bei den Einstellungen umfasst die Prüfung 409 Adressen ab
  `0x1168a`, einschließlich `discardScans` und des kurzen Ausgangs
  bis zu den ersten acht PUSH im Aufruf bei `0x10836`. Das reicht
  über die benötigten Auswahlen hinaus. Spätere Diagnoseausgaben
  sind ausgenommen. Die davor untersuchten Aufruferbedingungen
  verwenden die Graphen und ihre geprüften Zustandsannahmen.
  Sonstige frühere Flash-Lesewerte bleiben offen.
* Symboladressen, Größen, die 680 Initialwerte von `.data` und die
  Löschschleife für 4.909 Byte `.bss` sind gleich. Das betrifft
  SRAM `0x0200` bis einschließlich `0x17d4`. Die fünf Bytes ab
  `0x17d5` in `.noinit`, EEPROM, Resetursache und aktueller RAM
  ergeben sich daraus nicht.
* Alle 200 Sketch-Dateien in den Arduino-Archiven stimmen überein.
  Die Prüfsummen der 196 im jeweiligen Native-Bericht verzeichneten
  Projektabhängigkeiten passen zu den zugehörigen Quelltexten nach
  Abzug der Arduino-Zeilendirektive.

## Nachprüfung

Nach den genannten Einzelnachweisen ab `research/task0032-ports`
mit aktiven Assertions und denselben Python-Abhängigkeiten.

```sh
python3 -B -m unittest joint.wait_activeimages_test joint.wait_grant_pair_test
python3 -B joint/wait_activeimages.py "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" | sha256sum
```

Die [Tests](wait_activeimages_test.py) prüfen auch die Vertauschung
gleich teurer Tabellensummen zwischen Einträgen, die RAM-Grenzen und
das genaue Datum. Der Archivlauf weist zusätzlich 23 Änderungen
unterhalb der Archivbindung zurück, darunter je einen eingefügten
Flash-Lesebefehl in beiden Sperren. SHA-256 der sortierten JSON-Zeile
einschließlich LF
`c4977bf3ccf02a8b5fae932810edb9eecfd642d56024cd6dfd68e9a78ebdf51a`.
