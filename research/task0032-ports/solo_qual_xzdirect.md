# Solo X44 · Achsenvektoren für Direktfahrt, Referenzfahrt und Pause

Der [Prüfer](solo_qual_xzdirect.py) ordnet auf Arduino #2997 und
Native #1433 weitere **36 Schreibstellen und 52 Lesestellen** zu.
Nach den [E/A-Adressen](solo_qual_xzports.md) und diesem Schritt
verbleiben 193 Schreibstellen und 1.448 Lesestellen.

| Gruppe | Schreiben | Lesen |
|---|---:|---:|
| Direktfahrt und Vorbereitung | 12 | 20 |
| Referenzfahrt | 4 | 8 |
| Pausenvektor und Umrechnung | 20 | 24 |

## Direktfahrt

Der Vergleich bei `0x23f9c` lässt nur die Indizes 0 bis 2 zum
erneuten Laden des Achsenbytes bei Y+38 durch. Der Prüfer verfolgt
den Wert bis zum vierfachen Abstand für zwei Tabellen und den lokalen
Vektor bei Y+1. Alle drei Aufrufer von `0x36534` stellen an dieser
Stelle 16 Bytes in ihren 35, 24 oder 52 Byte großen Rahmen bereit.

Der erste Durchlauf liest jeweils vier Bytes, bis ein Abbruchwert
oder die Endadresse erreicht ist. Für die vollständige Verarbeitung
läuft der zweite Durchgang viermal. Die Schleife erhöht den Zähler
r14:r15 von null bis vier. Neben dem Eingabezeiger laufen drei an
Y+17, Y+21 und Y+25 gespeicherte Zeiger in Viererschritten mit.
Die Ziele sind Y+1 bis Y+16 im 33-Byte-Rahmen sowie die Bytes 4 bis
19 von `PrintLine::direct`. Der dritte Zeiger liest die 16 Bytes
von `axisMMPerSteps_`.

## Referenzfahrt und Pause

Die [Referenzfahrt](solo_qual_motion.md) liefert Index 0 oder 1
für zwei Konstantentabellen. Drei Weitergaben über `0x20370`
behalten diesen Wert. Die vier anderen Aufrufer von `0x202da`
übergeben 2. Alle drei Vierergruppen passen damit in das lokale
12-Byte-Fenster.

Die Pausenroutine wählt, prüft und veröffentlicht vier Werte. Drei
Schleifen benutzen dafür den lokalen Bereich Y+1 bis Y+16 im
83-Byte-Rahmen, die Tabelle ab `0x0489` und die Bytes 7 bis 22 im
ELF-Objekt `pause`. Die Schleifen dürfen einzelne Achsen überspringen.
Der Zähler und die Zeiger erreichen dann dieselbe Fortschaltung wie
nach einem verarbeiteten Wert.

Für die Umrechnung bei `0x27952` belegt der Prüfer alle drei Übergaben.
Die Pause liefert die Indizes 0 bis 3 und Y+32. Die zweite Routine
überträgt nacheinander die ersten drei Werte von `pause` und verwendet
Y+1, Y+5 und Y+9 im 12-Byte-Rahmen. Die dritte übergibt Index 3 und
Y+1 im 4-Byte-Rahmen. Beide möglichen Ergebnispfade schreiben vier
Bytes an die unverändert weitergegebene Adresse.

## Wiederholung und Geltung

`python3 -IB solo_qual_xzdirect.py 2997.zip 1433.zip`

Elf Gegenproben verändern Zähler, Achsen- und Rahmenabstände, die
Schrittweite und eine ELF-Objektgrenze. Die Prüfung bindet die
ausgewerteten Schleifen an die konkreten Befehlsfolgen und prüft
zusätzliche Einstiege auf Erreichbarkeit der erfassten Befehle.

Die bestehenden Bedingungen für Rahmen, Register und Interrupts
gelten weiter. Fremde indirekte Zugriffe dürfen die gesicherten
Indizes und Zeiger nicht verfälschen. Die Prüfung betrifft nur die
Adressgrenzen. Die abschließende Abnahme bleibt offen.
`releaseProof=False`.
