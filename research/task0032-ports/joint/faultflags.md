# Solo X44 · Die Sperre der vierzig Queue-Einträge

[Die Zusatzprüfung](faultflags.py) verfolgt Bit 7 im Flagbyte aller
40 Einträge des Arduino-Bildes #2995. Unter den bisherigen Bedingungen
für Objektbesitz, Indexgrenzen, Stack und Register bleibt das Bit null.
Das erlaubt im [Fahrfall der zwölf Sonderpaare](faults.md) eine
weitere Vereinfachung. Dort genügt bei `0xec26` weiterhin, dass der
alte Timer1 zur Übernahme gelangt und QueueTask null ist. Für diesen
Fall entfällt auch die Untergrenze von 450 bzw. 440 für COMPA.

## Warum das Bit gelöscht bleibt

Die geprüfte Startsequenz löscht den Bereich mit den Flagbytes
`0x0c64 + 65 × i` für i von 0 bis 39. Folgende Schreibzugriffe können
die Bytes erreichen. Eine spätere Unterbrechung kann auch zwischen
Laden und Schreiben liegen. Jeder geladene frühere Wert hat ebenfalls
ein gelöschtes oberstes Bit.

| Schreiber | Neuer Wert |
|---|---|
| `0xb926` | Früherer Wert ODER 8 bei Publikation einer Aufgabe |
| `0x171c0` | Früherer Wert UND 127 nach Vorbereitung des Profils |
| `0x226ce` | 0 oder 16 gemäß Fahrmodus |
| `0x22ecc` | 1 für den Aufwärmeintrag |
| `0x234d6` | 32 für eine Wiederholung |
| `0x2d002` | Früherer Wert ODER 64 bei der zweiten Ausführung |

Der mechanische Rückzug darf Bit 7 im separaten Direkteintrag bei
`0x0817` setzen. Der geprüfte Timer1 bildet Y aus dem Leseindex und
der Schrittweite 65. Er liest bei `0x31420` das Byte Y+1. Das
anschließende SBRS kann den Sprung bei `0x31424` daher nicht
überspringen. Im [bereits erneut gerechneten Graphen](../solo_tx_slots.md)
von `faults.py` erreicht die Variante `unblocked` alle sieben Auswahlen
vor RETI. Der einzige verbliebene A/T-Punkt der zwölf Fälle gehört
genau zu einem früheren RETI an dieser Stelle.

## Ein hinreichender Fahrfall

Bei bereits abgearbeiteten Aufwärmeinträgen genügt zum Beispiel eine
ebene Bewegung mit ausgeglichener Z-Korrektur und ohne Queue-Aufgabe.
Maßgeblich sind die tatsächlichen Werte an den erreichten Tests im
alten Timer1. Die Zusatzprüfung verfolgt dazu drei Entscheidungen.

* Gleiche 32-Bit-Werte für Ziel und ausgeführte Korrektur ab `0xec4c`
  ergeben die Differenz null. Dann führt jeder Weg von `0xec26` zur
  Belegungsprüfung `0xebec`. Hier gelten die bisherigen Bedingungen
  zur belegten Queue und zur Übernahme. Für `0xe7f6` und `0xe802`
  bleibt der Gleichheitstest ab `0x30f86` maßgeblich.
* Ein gelöschtes Z-Bit 6 beim Lesen von Y+3 bei `0x2d246` schließt
  beide Z-Wiederholungen aus. Der E-Aufschub bleibt erreichbar.
* Ist Bit 0 von Y+1 bei `0x31454` gelöscht, entfällt der
  Aufwärmzweig. Das gilt auch bei einem späteren TX in der Rückgabe.

Der Inhalt einer G-Code-Zeile allein belegt diese Zustände nicht.

## Prüfung und Grenzen

```sh
python3 -B joint/faultflags.py /pfad/2995.zip
```

Der Zusatzlauf prüft die direkten Schreiber, die [Interruptziele](../solo_irq_objects.md),
die [Y-Zugriffe auf Geometriedaten](../solo_qual_offset.md) sowie die
X/Z-Ziele für statische Objekte, Queue, Registerablagen und Achsen.
Er berechnet zusätzlich die jüngeren 1.641 [X/Z-Zuordnungen](../solo_auto.md)
vollständig neu und vergleicht ihre gemeinsame Prüfsumme. Sieben
Gegenproben verändern Erzeuger oder Leser des Flagbytes. Die bereits
getrennt zugeordneten lokalen Rahmen, Anzeige-, TWI-, Port-, Direkt-
und übrigen [Y-Objekte](../solo_qual_y.md) müssen ihre Grenzen
einhalten. Der Zusatzlauf übernimmt diese Bedingungen.

Die Vereinfachung betrifft nur die zwölf genannten Paare im Fahrfall.
Der normale Lauf behält den gesperrten Eintrag als Gegenprobe bei.
Insbesondere bleiben Warten auf die Z-Korrektur und Queue-Aufgaben
in der breiten Rechnung erhalten. `releaseProof=False`.
