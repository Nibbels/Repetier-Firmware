# Vorbereiteter früher COMPB auf 1f6acee1

**Der modellierte Verlust bleibt reproduzierbar.** Auch ohne
E-Dienst und ohne TX liegen im [vorbereiteten Ausschnitt](early_b.md)
bei offenem Z, heißem Hotend und einem frühen B von 333 Takten
zwischen Abschluss und UDR0-Lesung von Index 18 bis zu **1.341**
CPU-Takte. Im Modell verdrängt der nächste Start Index 20. Das ist
das erste F-Byte von N59, Index 13 innerhalb von N59 bzw. Byte 14
bei Zählung ab eins. Der dort gewählte Drahtbeginn ist im
[Fünferfenster mit Pause möglich](https://github.com/Nibbels/Repetier-Firmware/blob/99c20d43864b85e7d33d6aef2722f396207b653e/research/task0032-ports/parallel/c/early_b_host.md).
Die künstliche Verschiebung innerhalb von N59 dient nur der
Grenzkontrolle. DOR auf Index 21, Verlustbit 8, genau 20 Bytes
im Softwarering. Die Erneuerung beider Heizfreigaben und der
Überwachung findet trotzdem statt. Im Kontrolllauf mit ausgeglichenem
Z beträgt das größte Lesealter 354.

Der [Prüfer](early_current.py) führt alle 16 offenen Fälle, davon
zehn mit Verlust, und vier ausgeglichene Fälle auf #3000, #3002 und
#1438 neu aus. Zeitnull ist der CALL bei 0x9ed4. Die relativen
Takte und exakten Startbedingungen stehen in der [Ereignistabelle](early_b.md).
Bei früherer Wiederannahme nach OUT verfehlt die Lesung den vierten
Start um 27, bei späterer um 29 Takte. Je ein zusätzlicher Takt
über diese Grenzen hinaus rettet das Byte im Modell. Bei Gleichstand
werden beide Ordnungen geprüft. Die strengere Altersgrenze bleibt
dann verletzt.

Verglichen werden unter anderem die initialen Daten, SRAM-Adressen
und Größen, abgerufene Befehle, PC und Takt an 373.540 Grenzen pro
Bild, UDR0-Lesungen, Verluste, ADC-Lesungen und Timer0-Quittungen.
Von 3.637 erreichten Adressen sind 643 um 102 Bytes versetzt.
Die geänderte Bewegungsroutine selbst ist in diesem **leeren**
Ausschnitt unerreichter Code. Ihr Betreten würde den Vergleich
abbrechen. Die alten Inhalte ab Einschalten, Timerstarts,
Z-Buchungen und Eingangszustände folgen aus diesem Test nicht.
Der [Positionswiderspruch](early_b.md#ausschluss-im-bisherigen-n58-präfix)
betrifft den ursprünglichen V1-Vorlauf auf c48c392c. Die neue
Druckvorgeschichte ist von A getrennt zu prüfen.

## Nachprüfung

Ab `research/task0032-ports` auf der Forschungsbasis da1be986.
Python 3.12 mit aktiven Assertions, Checkout SOURCE von 1f6acee1,
[Archivbindungen](current.py) und #3000 aus [first_e](first_e.py).
Der spätere Z-Kettentest von Arduino #3002 schlug fehl.

```sh
python3 -B -m parallel.d.early_current "$SOURCE" 3000.zip 3002.zip 1438.zip
```

SHA-256 der sortierten Ergebniszeile mit LF
`37483f917ad3c490723bdda3dc25ca760dd42067fb86b8df948b4ddb40db7140`.
